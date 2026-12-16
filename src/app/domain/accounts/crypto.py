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

    def encrypt(self, plaintext: str) -> EncryptedCredential:
        """Encrypt a token with a fresh random nonce."""
        nonce = os.urandom(NONCE_SIZE)
        ciphertext = self._aesgcm.encrypt(nonce, plaintext.encode(), None)
        return EncryptedCredential(ciphertext=ciphertext, nonce=nonce, key_version=self._key_version)

    def decrypt(self, ciphertext: bytes, nonce: bytes, key_version: int) -> str:
        """Decrypt a stored token.

        Raises
        ------
        CredentialDecryptionError
            If the key version differs or the ciphertext doesn't authenticate.
        """
        if key_version != self._key_version:
            raise CredentialDecryptionError(
                f"Credential was encrypted with key version {key_version}, "
                f"but the configured key is version {self._key_version}."
            )
        try:
            return self._aesgcm.decrypt(nonce, ciphertext, None).decode()
        except (InvalidTag, ValueError) as exc:
            raise CredentialDecryptionError("Stored credential could not be decrypted.") from exc
