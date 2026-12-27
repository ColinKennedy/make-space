import typing

if typing.TYPE_CHECKING:
    import os


def first():
    pass


try:
    import json
except ImportError:
    json = None


# About the class
@decorated
class Second:
    def method(self):
        pass

    if True:
        attribute = 8

    def another(self):
        pass


if __name__ == "__main__":
    first()
