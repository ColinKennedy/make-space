def outer():
    @functools.wraps(outer)
    def inner():
        pass

    class Local:
        value = 1

    value = Local()
    def last():
        pass

    return last


class Overloads:
    @typing.overload
    def get(self, value: int) -> int: ...
    @typing.overload
    def get(self, value: str) -> str: ...
    def get(self, value):
        return value

    alias = get
    class Error(Exception): pass
    class OtherError(Exception): pass
