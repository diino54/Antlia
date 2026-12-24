"""Errors whose text is shown to the user."""


class ToolError(Exception):
    pass


class AuthError(ToolError):
    """The API key was rejected; retrying makes no sense."""
