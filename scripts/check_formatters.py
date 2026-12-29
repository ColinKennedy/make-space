"""Make sure that make-space never has a tug-of-war with another formatter.

Both tools run on a copy of real code and must end up agreeing on the result. If
a formatter undid any blank line, users of both would get changes forever.

Example:
    ``python scripts/check_formatters.py target/release/make-space black``
"""

import argparse
import ast
import pathlib
import subprocess
import sys
import sysconfig
import tempfile
import types
import typing
import warnings

_FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "tests" / "fixtures"
_THIRD_PARTY_FOLDER = "site-packages"

_Texts: typing.TypeAlias = types.MappingProxyType[str, bytes]


class _Formatter(typing.NamedTuple):
    """Another tool that formats Python.

    Attributes:
        arguments: What to run with ``python -m``. The folder is added to the end.
        every: Use one in this many standard library files. Higher is faster.

    """

    arguments: tuple[str, ...]
    every: int


def _get_formatters() -> types.MappingProxyType[str, _Formatter]:
    """Get every formatter to compare against, by the name given on the command line."""
    return types.MappingProxyType(
        {
            "autopep8": _Formatter(
                ("autopep8", "--in-place", "--recursive", "-a", "-a", "--jobs=0"), 10
            ),
            "black": _Formatter(("black", "--quiet"), 4),
            "isort": _Formatter(("isort", "--quiet"), 2),
            "isort-black": _Formatter(("isort", "--quiet", "--profile=black"), 2),
            "ruff": _Formatter(("ruff", "format", "--isolated", "--quiet"), 1),
            "yapf-facebook": _Formatter(
                ("yapf", "-i", "-r", "-p", "--style=facebook"), 20
            ),
            "yapf-google": _Formatter(("yapf", "-i", "-r", "-p", "--style=google"), 20),
            "yapf-pep8": _Formatter(("yapf", "-i", "-r", "-p", "--style=pep8"), 20),
        }
    )


def _create_parser() -> argparse.ArgumentParser:
    """Describe the command-line options of this script."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", type=pathlib.Path, help="The make-space executable.")
    parser.add_argument("formatter", choices=tuple(_get_formatters()))

    return parser


def _parse_arguments(text: tuple[str, ...]) -> tuple[pathlib.Path, str]:
    """Find the command to test and the name of the formatter to test it with.

    Args:
        text: Raw user input, e.g. ``("target/release/make-space", "black")``.

    Returns:
        The absolute path of the command, and a key of ``_get_formatters()``.

    """
    namespace = _create_parser().parse_args(text)

    return namespace.command.resolve(), namespace.formatter


def _is_valid(source: bytes) -> bool:
    """Check that this Python can parse ``source``, since some formatters stop if not."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")

        try:
            ast.parse(source.decode("utf-8"))
        except (RecursionError, SyntaxError, UnicodeDecodeError, ValueError):
            return False

    return True


def _find_library_files() -> tuple[pathlib.Path, ...]:
    """Get the sorted Python files of the standard library, without installed packages."""
    return tuple(
        path
        for path in sorted(pathlib.Path(sysconfig.get_path("stdlib")).rglob("*.py"))
        if _THIRD_PARTY_FOLDER not in path.parts
    )


def _copy_valid(origins: tuple[pathlib.Path, ...], destination: pathlib.Path) -> None:
    """Copy each of ``origins`` that this Python can parse into ``destination``.

    Args:
        origins: The files to copy. Files with the same name don't overwrite each
            other, because each copy is prefixed with its index and folder name.
        destination: The folder to add the copies to.

    """
    for index, origin in enumerate(origins):
        source = origin.read_bytes()

        if _is_valid(source):
            name = f"{index}_{origin.parent.name}_{origin.name}"
            (destination / name).write_bytes(source)


def _copy_corpus(destination: pathlib.Path, every: int) -> None:
    """Copy our fixtures and some of the standard library into ``destination``."""
    library = _find_library_files()
    origins = (*sorted(_FIXTURES.rglob("*.py")), *library[::every])
    _copy_valid(origins, destination)


def _read(folder: pathlib.Path) -> _Texts:
    """Get the current text of each file directly within ``folder``."""
    return types.MappingProxyType(
        {path.name: path.read_bytes() for path in folder.glob("*.py")}
    )


def _get_changed(before: _Texts, after: _Texts) -> frozenset[str]:
    """Get the names of the files whose text is different."""
    return frozenset(name for name, text in before.items() if after[name] != text)


def _run(command: tuple[str, ...], folder: pathlib.Path) -> _Texts:
    """Run ``command`` on ``folder`` and get the resulting text of its files.

    The exit code is ignored because each tool has another meaning for it, and
    skipping a file that a tool can't handle is okay. e.g. yapf shows a traceback
    for the few files that crash it, and still formats all of the others.
    """
    subprocess.run((*command, str(folder)), check=False, stdout=subprocess.DEVNULL)

    return _read(folder)


def _find_conflicts(
    make_space: tuple[str, ...], formatter: tuple[str, ...], folder: pathlib.Path
) -> frozenset[str]:
    """Run both tools in turns and find the files that they don't agree on.

    Args:
        make_space: The command that adds blank lines.
        formatter: The command of the other formatter.
        folder: The files to change.

    Raises:
        RuntimeError: If either tool did nothing, which would make this pointless.

    Returns:
        The names of the files which keep changing.

    """
    original = _read(folder)
    formatted = _run(formatter, folder)
    # Some formatters disagree with themselves, which isn't ours to fix
    unstable = _get_changed(formatted, _run(formatter, folder))
    spaced = _run(make_space, folder)

    if not _get_changed(original, formatted):
        raise RuntimeError(f"{formatter} changed nothing. Is it installed?")

    if not _get_changed(formatted, spaced):
        raise RuntimeError(f"{make_space} changed nothing.")

    # The formatter may still adapt to the new lines once, but not remove them
    settled = _run(formatter, folder)
    undone = _get_changed(settled, _run(make_space, folder))
    changed_again = _get_changed(settled, _run(formatter, folder))

    return (undone | changed_again) - unstable


def main(text: tuple[str, ...]) -> int:
    """Report every file that make-space and the formatter don't agree on.

    Args:
        text: Raw user input, e.g. ``("target/release/make-space", "black")``.

    Returns:
        The exit code. It's 0 if everything is okay.

    """
    command, name = _parse_arguments(text)
    formatter = _get_formatters()[name]

    with tempfile.TemporaryDirectory() as directory:
        folder = pathlib.Path(directory)
        _copy_corpus(folder, formatter.every)
        count = len(_read(folder))
        conflicts = _find_conflicts(
            (str(command), "fix", "--isolated"),
            (sys.executable, "-m", *formatter.arguments),
            folder,
        )

    if conflicts:
        print(f"make-space and {name} do not agree on:", file=sys.stderr)
        print("\n".join(sorted(conflicts)), file=sys.stderr)

        return 1

    print(f"make-space and {name} agree on all {count} files.")

    return 0


if __name__ == "__main__":
    sys.exit(main(tuple(sys.argv[1:])))
