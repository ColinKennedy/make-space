"""All tests for the :mod:`make_space` terminal command."""

from unittest import mock
import atexit
import contextlib
import functools
import io
import os
import shlex
import tempfile
import textwrap
import unittest

from make_space._core import cli, exception


class CliPaths(unittest.TestCase):
    """Make sure path discovery works as expected."""

    def test_directories(self) -> None:
        """Find Python files recursively whenever a directory on-disk is given."""
        raise RuntimeError()

    def test_invalid_paths(self) -> None:
        """Fail if a path on-disk is found but it is not a Python source code file."""
        _, path = tempfile.mkstemp(suffix="_test_invalid_paths")
        atexit.register(functools.partial(os.remove, path))

        with open(path, "w", encoding="ascii") as handler:
            handler.write('asdfasdfasfdsldfajsd : alksj 23423ljajsdfa')

        with self.assertRaises(exception.UserInputError):
            _main(f'fix "{path}"')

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
    """Make sure the ``-`` flag works as expected."""

    def test_empty(self) -> None:
        """Do nothing if no text is given to ``-``."""
        with mock.patch("sys.stdin") as patch:
            patch.return_value = ""

            cli.main("check -")

    def test_check_fail(self) -> None:
        """Fail ``make_space check`` if stdin is given text that needs newlines."""
        with mock.patch("sys.stdin") as patch:
            patch.return_value = textwrap.dedent(
                """\
                if True:
                    thing.blah()
                    return False
                """
            )

            found = _check("check -")
            expected = textwrap.dedent(
                """\
                if True:
                    thing.blah()

                    return False
                """
            )

            self.assertEqual(expected, found)

    def test_check_invalid(self) -> None:
        """Fail ``make_space check`` if stdin is given text that cannot be parsed."""
        with mock.patch("sys.stdin") as patch:
            patch.return_value = textwrap.dedent(
                """\
                I :LKjasdf sdf am not asdf;la Python code!
                """
            )

            with self.assertRaises(exception.InvalidText):
                _check("check -")

    def test_check_success(self) -> None:
        """Make sure valid text passes ``make_space check --stdin``."""
        with mock.patch("sys.stdin") as patch:
            patch.return_value = textwrap.dedent(
                """\
                if True:
                    thing.blah()

                    return False
                """
            )

            found = _check("check -")
            expected = textwrap.dedent(
                """\
                if True:
                    thing.blah()

                    return False
                """
            )

            self.assertEqual(expected, found)

    def test_fix_fail(self) -> None:
        """Fail ``make_space fix`` if stdin is given text that needs newlines."""
        with mock.patch("sys.stdin") as patch:
            patch.return_value = textwrap.dedent(
                """\
                if True:
                    thing.blah()
                    return False"""
            )

            found = _check("fix -")
            expected = textwrap.dedent(
                """\
                if True:
                    thing.blah()

                    return False"""
            )

            self.assertEqual(expected, found)

    def test_fix_invalid(self) -> None:
        """Fail ``make_space fix`` if stdin is given text that cannot be parsed."""
        raise RuntimeError()

    def test_fix_success(self) -> None:
        """Make sure valid text passes ``make_space fix --stdin``."""
        raise RuntimeError()


def _check(command: str) -> str:
    """Run ``make_space check`` and capture its stdout output.

    Args:
        command: The raw user command. e.g. ``"fix -"``.

    Returns:
        The raw CLI output.

    """
    buffer = io.StringIO()

    with contextlib.redirect_stdout(buffer):
        cli.main(shlex.split(command))

    return buffer.getvalue()


def _main(command: str) -> None:
    """Split ``text`` into arguments that :mod:`mod_space` can use.

    Args:
        command: The raw user command. e.g. ``"fix -"``.

    """
    cli.main(shlex.split(command))
