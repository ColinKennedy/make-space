"""All private, internal exceptions used by the :mod:`make_space` CLI."""

class BaseError(BaseException):
    error_code = 0


class UserInputError(BaseError):
    error_code = 10
