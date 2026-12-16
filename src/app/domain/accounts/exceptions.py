class UserTokenError(RuntimeError):
    """A token problem with a message that's safe to show. Never contains the token."""


class UserTokenDisabledError(UserTokenError):
    """The user-token features are switched off in app.toml."""

    def __init__(self) -> None:
        super().__init__("Discord user-token operations are disabled on this server.")
