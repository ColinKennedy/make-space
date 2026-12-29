"""Tell tach-signatures whether a breaking change has a large enough version bump.

tach-signatures reads versions from ``pyproject.toml``, but ours is in
``Cargo.toml``. It runs this as its ``--version-hook``, with a JSON request on
stdin, and reads a JSON answer from stdout.

Example:
    ``tach-signatures git --base master --mode enforce --bump minor
    --version-hook python --hook-arg scripts/check_release_policy.py``

"""

import json
import pathlib
import subprocess
import sys
import tomllib

_MANIFEST = "Cargo.toml"
# How many leading numbers of a version each kind of bump compares
_PARTS = {"major": 1, "minor": 2}


def _read_version(commit: str | None) -> str:
    """Get the package version at ``commit``, or in the working tree if there is none.

    Args:
        commit: A Git commit hash, e.g. ``"6e6b4b4"``.

    Returns:
        The version, e.g. ``"0.1.2"``.

    """
    if commit is None:
        text = pathlib.Path(_MANIFEST).read_text(encoding="utf-8")
    else:
        text = subprocess.check_output(
            ("git", "show", f"{commit}:{_MANIFEST}"), encoding="utf-8"
        )

    return str(tomllib.loads(text)["package"]["version"])


def _is_bumped(base: str, head: str, bump: str) -> bool:
    """Check that ``head`` is a new enough release line compared to ``base``.

    Args:
        base: The old version, e.g. ``"0.1.2"``.
        head: The new version, e.g. ``"0.2.0"``.
        bump: ``"major"`` or ``"minor"``. ``"0.1.2"`` to ``"0.1.3"`` is neither.

    Returns:
        If the change is large enough.

    """

    def _get_line(version: str) -> tuple[int, ...]:
        numbers = version.split("-")[0].split(".")

        return tuple(int(number) for number in numbers[: _PARTS[bump]])

    return _get_line(head) > _get_line(base)


def _create_answer(base: str | None, head: str | None, bump: str) -> dict[str, str]:
    """Decide if the version at ``head`` allows breaking changes to ``base``.

    Args:
        base: The Git commit before the change.
        head: The Git commit of the change, or nothing for the working tree.
        bump: The smallest allowed bump, ``"major"`` or ``"minor"``.

    Returns:
        The answer that tach-signatures expects from a version hook.

    """
    old = _read_version(base)
    new = _read_version(head)
    status = "satisfied" if _is_bumped(old, new, bump) else "insufficient"

    return {
        "status": status,
        "message": f"A breaking change needs a {bump} bump: {old} -> {new}",
        "base_version": old,
        "head_version": new,
    }


def main() -> int:
    """Answer the request on stdin with a release decision on stdout.

    Returns:
        The exit code. The decision is in the output, so this is always 0.

    """
    request = json.load(sys.stdin)
    answer = _create_answer(
        request["base"]["commit"],
        request["head"]["commit"],
        str(request["suggested_bump"]),
    )
    print(json.dumps(answer))

    return 0


if __name__ == "__main__":
    sys.exit(main())
