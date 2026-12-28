# make-space

Whenever writing a new feature, look at `documentation/` first.

The CLI and `[tool.make-space]` are the only public API. There is no Python API.
Run `cargo test`, `cargo clippy --all-targets -- -D warnings`, and `cargo fmt`
before calling work done.

After changing the formatter, run `scripts/check_corpus.py` and
`scripts/check_formatters.py`. After changing `scripts/`, run the Python tools listed in `README.md`.
