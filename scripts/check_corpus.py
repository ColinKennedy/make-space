"""Format a copy of real Python code and make sure that its meaning is unchanged.

Run this after changing the formatter. The fixtures show what formatting should
look like and this finds the code that nobody thought to write a fixture for.

Example:
    ``python scripts/check_corpus.py target/release/make-space``
"""

import argparse
import ast
import concurrent.futures
import pathlib
import subprocess
import sys
import sysconfig
import tempfile
import typing
import warnings

_ENCODING = "utf-8"
_THIRD_PARTY_FOLDER = "site-packages"

# How many files to give to a process at once
_CHUNK_SIZE = 32

_EXIT_ISSUES_FOUND = 1
_EXIT_SKIPPED = 2


class _Source(typing.NamedTuple):
    """A valid Python file and its original text.

    Attributes:
        copy: The temporary file that gets formatted.
        origin: Where the text came from, to report to the user.
        text: The text from before formatting.

    """

    copy: pathlib.Path
    origin: pathlib.Path
    text: str


def _create_parser() -> argparse.ArgumentParser:
    """Describe the command-line options of this script."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", type=pathlib.Path, help="The make-space executable.")
    parser.add_argument(
        "--corpus",
        type=pathlib.Path,
        default=pathlib.Path(sysconfig.get_path("stdlib")),
        help="A folder of Python code. It is only read. Default: the standard library.",
    )

    return parser


def _parse_arguments(text: tuple[str, ...]) -> tuple[pathlib.Path, pathlib.Path]:
    """Find the command to test and the folder of Python code to test it on.

    Args:
        text: Raw user input, e.g. ``("target/release/make-space",)``.

    Returns:
        The absolute path of the command, and the folder.

    """
    namespace = _create_parser().parse_args(text)

    return namespace.command.resolve(), namespace.corpus


def _dump(text: str) -> str:
    """Describe the meaning of ``text``, without its line numbers.

    ``ast.parse`` raises ``SyntaxError`` if ``text`` is not valid Python, and may
    raise ``ValueError`` if ``text`` has null bytes.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")

        return ast.dump(ast.parse(text))


def _read(path: pathlib.Path) -> str | None:
    """Get the text of ``path``, or nothing if this Python can't parse it.

    The standard library has files that are broken on purpose, for its tests.
    """
    try:
        text = path.read_bytes().decode(_ENCODING)
        _dump(text)
    except (RecursionError, SyntaxError, UnicodeDecodeError, ValueError):
        return None

    return text


def _copy_corpus(
    corpus: pathlib.Path,
    destination: pathlib.Path,
    executor: concurrent.futures.Executor,
) -> tuple[_Source, ...]:
    """Copy each valid Python file below ``corpus`` directly into ``destination``."""

    def _copy(index: int, origin: pathlib.Path, text: str) -> _Source:
        copy = destination / f"{index}_{origin.name}"
        copy.write_bytes(text.encode(_ENCODING))

        return _Source(copy=copy, origin=origin, text=text)

    origins = tuple(
        path
        for path in sorted(corpus.rglob("*.py"))
        if _THIRD_PARTY_FOLDER not in path.parts
    )
    texts = executor.map(_read, origins, chunksize=_CHUNK_SIZE)

    return tuple(
        _copy(index, origin, text)
        for index, (origin, text) in enumerate(zip(origins, texts, strict=True))
        if text is not None
    )


def _run(command: pathlib.Path, mode: str, folder: pathlib.Path) -> int:
    """Run ``make-space check`` or ``make-space fix`` and get its exit code."""
    process = subprocess.run(
        (str(command), mode, "--isolated", str(folder)),
        check=False,
        stdout=subprocess.DEVNULL,
    )

    return process.returncode


def _is_same_code(source: _Source) -> bool:
    """Check that formatting kept the meaning and every line of code."""

    def _get_code_lines(text: str) -> tuple[str, ...]:
        return tuple(line for line in text.splitlines() if line.strip())

    text = source.copy.read_bytes().decode(_ENCODING)

    if text == source.text:
        return True

    if _get_code_lines(text) != _get_code_lines(source.text):
        return False

    try:
        return _dump(text) == _dump(source.text)
    except SyntaxError:
        return False


def main(text: tuple[str, ...]) -> int:
    """Format the corpus and report every file whose code was changed.

    Args:
        text: Raw user input, e.g. ``("target/release/make-space",)``.

    Returns:
        The exit code. It's 0 if everything is okay.

    """
    command, corpus = _parse_arguments(text)

    with (
        tempfile.TemporaryDirectory() as name,
        concurrent.futures.ProcessPoolExecutor() as executor,
    ):
        folder = pathlib.Path(name)
        sources = _copy_corpus(corpus, folder, executor)

        if not sources:
            print(f'No Python files were found in "{corpus}".', file=sys.stderr)

            return 1

        # Skipped files are okay. The parser rejects some rare but valid code
        if _run(command, "fix", folder) not in {0, _EXIT_SKIPPED}:
            print("make-space crashed.", file=sys.stderr)

            return 1

        results = executor.map(_is_same_code, sources, chunksize=_CHUNK_SIZE)
        broken = tuple(
            source.origin
            for source, is_same in zip(sources, results, strict=True)
            if not is_same
        )
        is_stable = _run(command, "check", folder) in {0, _EXIT_SKIPPED}

    for path in broken:
        print(f"Formatting changed the code of: {path}", file=sys.stderr)

    if not is_stable:
        print("Formatting twice gives a different result.", file=sys.stderr)

    if broken or not is_stable:
        return _EXIT_ISSUES_FOUND

    print(f"All {len(sources)} files kept their meaning.")

    return 0


if __name__ == "__main__":
    sys.exit(main(tuple(sys.argv[1:])))
