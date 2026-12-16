from typing import Any


class DiscordError(Exception):
    """Base class for anything that went wrong talking to Discord."""

    @property
    def user_message(self) -> str:
        """A message that's safe and useful to show on the page."""
        return str(self)


class DiscordUnavailableError(DiscordError):
    """Discord couldn't be reached, or took too long to answer."""

    def __init__(self) -> None:
        super().__init__("Discord isn't responding right now. Try again in a moment.")


def _collect_messages(node: Any) -> list[str]:
    messages: list[str] = []
    if isinstance(node, dict):
        if isinstance(errs := node.get("_errors"), list):
            messages.extend(
                msg for item in errs if isinstance(item, dict) and isinstance(msg := item.get("message"), str)
            )
        for key, value in node.items():
            if key != "_errors":
                messages.extend(_collect_messages(value))
    elif isinstance(node, list):
        for item in node:
            messages.extend(_collect_messages(item))
    return messages


class DiscordHTTPError(DiscordError):
    """Discord answered with an error status.

    Parameters
    ----------
    status : int
        The HTTP status.
    code : int
        Discord's JSON error code, or 0 if there wasn't one.
    message : str
        Discord's error message.
    errors : dict, optional
        Discord's per-field ``errors`` object, when present.
    """

    def __init__(self, status: int, code: int, message: str, errors: dict[str, Any] | None = None) -> None:
        super().__init__(f"{status} {message}")
        self.status = status
        self.code = code
        self.message = message
        self.errors = errors

    def field_errors(self) -> dict[str, str]:
        """Map each rejected top-level Discord field to its human-readable error message."""
        if not self.errors:
            return {}
        out: dict[str, str] = {}
        for key, value in self.errors.items():
            if key == "_errors":
                continue
            messages = _collect_messages(value)
            if messages:
                out[key] = "; ".join(messages)
        return out

    @property
    def user_message(self) -> str:
        """Discord's message, with nameplate cooldowns explained."""
        if "NAMEPLATE_RATE_LIMIT" in self.message or "changing your nameplate too fast" in self.message:
            return (
                "Discord is temporarily rate-limiting nameplate changes. "
                "Wait a few minutes, then apply the profile again."
            )
        return self.message


class RateLimitedError(DiscordHTTPError):
    """Discord wants us to wait longer than is reasonable inside a request.

    Parameters
    ----------
    retry_after : float
        Seconds until the request may be retried.
    """

    def __init__(self, retry_after: float) -> None:
        super().__init__(429, 0, "Rate limited")
        self.retry_after = retry_after

    @property
    def user_message(self) -> str:
        """How long to wait, rounded up to whole seconds."""
        seconds = max(1, round(self.retry_after + 0.5))
        return f"Discord is rate-limiting this account. Try again in {seconds} seconds."
