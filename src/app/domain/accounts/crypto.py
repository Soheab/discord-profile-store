import os
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_SIZE = 32
NONCE_SIZE = 12


class CredentialDecryptionError(RuntimeError):
    """Decryption failed: wrong key, tampered ciphertext, or another key version."""


@dataclass(frozen=True, slots=True)
class EncryptedCredential:
    """A token as it's stored: ciphertext, its nonce, and which key made it."""

    ciphertext: bytes
    nonce: bytes
    key_version: int


class CredentialCrypto:
    """AES-256-GCM for Discord tokens at rest.

    Parameters
    ----------
    key : bytes
        The 32-byte key from app.toml.
    key_version : int
        Stored next to every ciphertext, so a rotated key fails loudly
        instead of producing garbage.

    Every ciphertext is bound to its owner's user id as associated data,
    so a token copied onto another user's row won't decrypt.
    """

    def __init__(self, key: bytes, key_version: int) -> None:
        if len(key) != KEY_SIZE:
            raise ValueError("CredentialCrypto requires a 32-byte AES-256 key")
        self._aesgcm = AESGCM(key)
        self._key_version = key_version

    @property
    def key_version(self) -> int:
        """The version of the configured key."""
        return self._key_version

    def encrypt(self, plaintext: str, user_id: int) -> EncryptedCredential:
        """Encrypt a token for ``user_id`` with a fresh random nonce."""
        nonce = os.urandom(NONCE_SIZE)
        ciphertext = self._aesgcm.encrypt(nonce, plaintext.encode(), _associated_data(user_id))
        return EncryptedCredential(ciphertext=ciphertext, nonce=nonce, key_version=self._key_version)

    def decrypt(self, ciphertext: bytes, nonce: bytes, key_version: int, user_id: int) -> str:
        """Decrypt a token stored for ``user_id``.

        Raises
        ------
        CredentialDecryptionError
            If the key version differs, the ciphertext was tampered with,
            or it belongs to another user.
        """
        if key_version != self._key_version:
            raise CredentialDecryptionError(
                f"Credential was encrypted with key version {key_version}, "
                f"but the configured key is version {self._key_version}."
            )
        try:
            return self._aesgcm.decrypt(nonce, ciphertext, _associated_data(user_id)).decode()
        except (InvalidTag, ValueError) as exc:
            raise CredentialDecryptionError("Stored credential could not be decrypted.") from exc


def _associated_data(user_id: int) -> bytes:
    return f"discord-credential:user:{user_id}".encode()
