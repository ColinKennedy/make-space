"""All private, internal exceptions used by the :mod:`make_space` CLI."""

class BaseError(BaseException):
    """The class that all errors in this module must inherit from."""

    error_code = 0


class UserInputError(BaseError):
    """When the user writes incorrect input to the CLI."""

    error_code = 10


class InvalidText(BaseError):
    """When a path / blob of text is found but it cannot be parsed as Python code."""

    error_code = 20
