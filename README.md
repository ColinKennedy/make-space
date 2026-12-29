# make-space

Add blank lines around Python control flow. A fast command, written in Rust.

```python
# Before                          # After
def merge(sequences):             def merge(sequences):
    result = []                       result = []
    for item in sequences:
        if not item:                  for item in sequences:
            continue                      if not item:
        result.append(item)                   continue
    return result
                                          result.append(item)

                                      return result
```

It only ever adds blank lines. It never removes them, no matter how many there
are, and never touches code. CI makes sure that it never fights with `autopep8`,
`black`, `isort`, `ruff format`, or `yapf`.

For more examples, compare any `before.py` to its `after.py` in
[tests/fixtures](https://github.com/ColinKennedy/make-space/tree/master/tests/fixtures).

## Installation

Install the `make-space` executable from PyPI with `pip install make-space`.
To build it from a checkout with Rust, run `cargo install --locked --path .`.
Both install the same command.

## Usage

```sh
make-space check .      # Report issues
make-space fix .        # Fix them
make-space fix -        # Read stdin, write stdout. Indented selections work, too
```

| Exit code | Meaning |
| --- | --- |
| 0 | Nothing is wrong, or everything was fixed |
| 1 | `check` found issues |
| 2 | A file was skipped (e.g. invalid syntax), or bad arguments / configuration |

## Rules

Everything is on by default.

| Code | Blank line... |
| --- | --- |
| `MS101` - `MS106` | before `for`, `if`, `match`, `try`, `while`, `with` |
| `MS201` - `MS206` | after `for`, `if`, `match`, `try`, `while`, `with` |
| `MS207`, `MS208` | after `def`, `class` (except one-liners) |
| `MS301` - `MS305` | before `break`, `continue`, `raise`, `return`, `yield` |

Turn it off for some code with `# fmt: off` / `# fmt: on`, or
`# make-space: off` / `# make-space: on`.

## Configuration

Settings work like ruff's. All of them are optional:

```toml
[tool.make-space]
select = ["ALL"]             # Codes or prefixes, e.g. "MS3"
extend-select = []
ignore = ["MS305"]           # The most specific selector wins; ties are ignored
extend-exclude = ["*_pb2.py", "vendor"]  # Added to the default excludes
exclude = [".venv", "build"] # Replaces the default excludes
include = ["*.py"]
respect-gitignore = true
force-exclude = false        # Exclude even explicitly passed paths, e.g. by pre-commit

[tool.make-space.per-file-ignores]
"tests/**" = ["MS1"]
```

In file patterns, `*` stays within one folder and `**` goes into subfolders:

| Pattern | Matches |
| --- | --- |
| `*_pb2.py`, `vendor` | That name, in any folder |
| `src/*.py` | Files directly within `src` |
| `src/**/*.py` | Files anywhere below `src` |

Excluding a folder excludes everything in it, so `src/*` in `exclude` skips the
subfolders of `src`, too.

`--select`, `--ignore`, `--config`, and `--isolated` override the file.

### Monorepos

Each file uses the closest `pyproject.toml` that has a `[tool.make-space]` table.
Packages without one use their parent folder's. To build on another file instead
of replacing it, name it:

```toml
[tool.make-space]
extend = "../../pyproject.toml"
extend-exclude = ["generated"]
```

`extend-*` settings add to the inherited ones and other settings replace them.
Globs are relative to the file that they're written in.

## Development

```sh
cargo test
cargo clippy --all-targets -- -D warnings
cargo fmt --check

# Make sure that real code keeps its meaning
cargo build --release
python scripts/check_corpus.py target/release/make-space

# Make sure that another formatter (or yapf-google, etc.) doesn't undo anything
uv run --only-group formatters python scripts/check_formatters.py target/release/make-space black

# Check the Python in scripts/
uv sync --only-group dev
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy --strict .
uv run --no-sync deadcode .
uv run --no-sync privata .
uv run --no-sync wanna-split .
cargo run --release -- check .
uv run --no-sync tach-signatures git --base origin/master --mode enforce --bump minor \
  --version-hook python --hook-arg scripts/check_release_policy.py
```

To add a test, make a `tests/fixtures/<name>/` folder with a `before.py`, an
`after.py`, and optionally a `pyproject.toml`.
