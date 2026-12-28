"""A module."""
if True:
    pass


class Thing:
    """A class."""
    for name in "abc":
        print(name)


def tight():
    """A docstring."""
    return 8


def spaced():
    """A docstring."""

    return 8


def multiple_lines():
    """A docstring.

    for text in this:
        return "is not code"
    """
    if True:
        pass

    return 8


def string_in_the_middle():
    value = 8
    """Not a docstring."""

    return value
