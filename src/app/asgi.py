lazy from litestar import Litestar

from app.server.core import create_app


def __getattr__(name: str) -> Litestar:
    # Built on first access so importing this module doesn't need app.toml.
    if name == "app":
        return create_app()
    raise AttributeError(name)
