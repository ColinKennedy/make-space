"""The main terminal parser + runner."""

import argparse
import logging
import os
import sys
import typing

from . import exception
from .. import formatter


_LOGGER = logging.getLogger(__name__)


class _Arguments(typing.NamedTuple):
    """All parsed user arguments from the terminal.

    Attributes:
        paths: All Python source files to check / fix.
        stdin: If ``True``, ``paths`` is ignored.

    """

    paths: list[str]
    stdin: bool


def _is_python_source_code(path: str) -> bool:
    """Check if ``path`` is a relative or absolute Python source code file.

    Args:
        path: Some relative or absolute path. e.g. ``"./foo/bar.py"``.

    Returns:
        If ``path`` is text, not bytes, return ``True``.

    """
    return path.lower().startswith(".py")


def _add_paths_argument(parser: argparse.ArgumentParser) -> None:
    """Let the user provide paths on-disk to Python files / directories.

    Args:
        parser: Some container for parsing user arguments.

    """
    parser.add_argument(
        "paths",
        nargs="+",
        help='All of the files or folders to check / fix. Use "-" to read from stdin.',
    )


def _add_verbose_argument(parser: argparse.ArgumentParser) -> None:
    """Add an argument that adds more logging values.

    Args:
        parser: Some container for parsing user arguments.

    """
    parser.add_argument(
        "--verbose",
        action="count",
        default=0,
        help="Add for more logging. Repeat for more verbose logging.",
    )


def _check(arguments: _Arguments) -> None:
    """Make sure the paths / text in ``arguments`` has correct newlines.

    Args:
        arguments: Parsed user terminal settings.

    """
    arguments = _validate_arguments(arguments)

    bads: set[str] = set()

    for path in arguments.paths:
        _LOGGER.debug('Reading "%s" path.', path)

        with open(path, "r", encoding="utf-8") as handler:
            text = handler.read()

        formatted = formatter.make_space(text)

        if text != formatted:
            bads.add(path)

    count = len(bads)

    if not count:
        print("All good! No issues were found.")

        return

    print(f"{count} files with edits were found.")

    for path in sorted(bads):
        print(path)

    print()
    print("Please fix the files above!")


def _fix(arguments: _Arguments) -> None:
    """Format the paths / text in ``arguments`` with correct newlines.

    Args:
        arguments: Parsed user terminal settings.

    """
    arguments = _validate_arguments(arguments)

    if arguments.stdin:
        _fix_stdin()

        return

    count = 0
    skipped = 0

    for path in arguments.paths:
        _LOGGER.debug('Reading "%s" path.', path)

        with open(path, "r", encoding="utf-8") as handler:
            text = handler.read()

        try:
            formatted = formatter.make_space(text)
        except RuntimeError:
            skipped += 1
            print(f'Skipped. Path "{path}" could not be parsed.')

            continue

        if text != formatted:
            print(f"Fixing {path}")

            with open(path, "w", encoding="utf-8") as handler:
                handler.write(formatted)

        count += 1

    if skipped or count:
        print()

    if skipped:
        print(f"{skipped} files were skipped.")

    if count:
        print(f"{count} files were successfully fixed!")
    elif not skipped:
        print("All good! No issues were found.")


def _fix_stdin() -> None:
    """Read from a text stream and print back to stdout with the formatted lines."""
    text = sys.stdin()

    print(formatter.make_space(text))



def _set_main_log_level(count: int) -> None:
    """Show more logging messages if needed.

    By default this CLI shows "warnings or higher". ``count == 0`` will keep it
    at "warnings or higher". Higher ``count`` values means more logs.

    Args:
        count: A 0-or-higher value.

    """
    increment = logging.INFO - logging.DEBUG
    value = max(logging.NOTSET + 1, count * increment)
    main_logger = logging.getLogger("make_space")
    level = main_logger.level
    main_logger.setLevel(level - value)


def _validate_arguments(arguments: _Arguments) -> _Arguments:
    """Make sure ``paths`` exist on-disk and expand and directories recursively.

    Args:
        arguments: Parsed user terminal settings.

    Raises:
        .UserInputError: If any file or directory in ``arguments.paths`` does not exist.

    Returns:
        The expanded paths.

    """
    if arguments.paths == ["-"]:
        _LOGGER.info("stdin mode is now enabled.")

        return _Arguments(paths=[], stdin=True)

    missing: set[str] = set()
    output: list[str] = []

    for path in arguments.paths:
        if os.path.isfile(path):
            output.append(path)
        elif os.path.isdir(path):
            for root, _, names in os.walk(path):
                for name in names:
                    if _is_python_source_code(name):
                        output.append(os.path.join(root, name))
        else:
            missing.add(path)

    if not missing:
        return _Arguments(paths=output, stdin=False)

    raise exception.UserInputError(f'Paths {sorted(missing)} were not found on disk.')


def _parse_arguments(text: list[str]) -> argparse.Namespace:
    """Parse the user's arguments and subparser.

    Args:
        text: Raw user input from the terminal. e.g. ``["check ./path/to/file.py"]``.

    Returns:
        The parsed values.

    """
    parser = argparse.ArgumentParser("Check / Fix if your file(s) need whitespace")
    subparsers = parser.add_subparsers(dest="commands")
    subparsers.required = True

    description = "Check for issues but don't change any files."
    checker = subparsers.add_parser("check", description=description, help=description)
    _add_paths_argument(checker)
    _add_verbose_argument(checker)
    checker.set_defaults(execute=_check)

    description = "Fix any issues in the files."
    fixer = subparsers.add_parser("fix", description=description, help=description)
    _add_paths_argument(fixer)
    _add_verbose_argument(fixer)
    fixer.set_defaults(execute=_fix)

    return parser.parse_args(text)


def main(text: list[str]) -> None:
    """Parse the user's arguments and subparser.

    Args:
        text: Raw user input from the terminal. e.g. ``["check ./path/to/file.py"]``.

    """
    namespace = _parse_arguments(text)
    _set_main_log_level(namespace.verbose)
    namespace.execute(_Arguments(paths=namespace.paths, stdin=False))
