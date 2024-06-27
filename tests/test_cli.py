"""All tests for the :mod:`make_space` terminal command."""

import unittest

from make_space._core import cli


class CliPaths(unittest.TestCase):
    """Make sure path discovery works as expected."""

    def test_directories(self) -> None:
        """Find Python files recursively whenever a directory on-disk is given."""
        raise RuntimeError()

    def test_invalid_paths(self) -> None:
        """Fail if a path on-disk is found but it is not a Python source code file."""
        raise RuntimeError()

    def test_missing_paths(self) -> None:
        """Fail if a path does not point to a path or directory on-disk."""
        raise RuntimeError()

    def test_no_paths(self) -> None:
        """Fail if the user doesn't provide any paths or stdin."""
        raise RuntimeError()

    def test_relative_paths(self) -> None:
        """Make sure relative and absolute paths on-disk both work."""
        raise RuntimeError()


class Stdin(unittest.TestCase):
    """Make sure the ``--stdin`` flag works as expected."""

    def test_empty(self) -> None:
        """Do nothing if no text is given to ``--stdin``."""
        raise RuntimeError()

    def test_check_fail(self) -> None:
        """Fail ``make_space check`` if stdin is given text that needs newlines."""
        raise RuntimeError()

    def test_check_invalid(self) -> None:
        """Fail ``make_space check`` if stdin is given text that cannot be parsed."""
        raise RuntimeError()

    def test_check_success(self) -> None:
        """Make sure valid text passes ``make_space check --stdin``."""
        raise RuntimeError()

    def test_fix_fail(self) -> None:
        """Fail ``make_space fix`` if stdin is given text that needs newlines."""
        raise RuntimeError()

    def test_fix_invalid(self) -> None:
        """Fail ``make_space fix`` if stdin is given text that cannot be parsed."""
        raise RuntimeError()

    def test_fix_success(self) -> None:
        """Make sure valid text passes ``make_space fix --stdin``."""
        raise RuntimeError()
