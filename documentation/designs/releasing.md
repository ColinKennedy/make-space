# Releasing

Every pull request needs a higher `package.version` in `Cargo.toml` than its
base branch, even for documentation changes. Run `cargo build` to update
`Cargo.lock`. CI compares versions in PyPI order, so `0.1.10` follows `0.1.9`.
It rejects existing version tags and local versions. The first release has
no base manifest, so it skips only the comparison.

On merge to `master`, `.github/workflows/release.yml`
runs CI, builds everything, publishes to PyPI, and creates the tag and the GitHub
release. A merge that keeps the version releases nothing.

- `Cargo.toml` is the only place with the version. Maturin reads it from there.
- PyPI goes first and the tag goes last. If anything fails, there is no tag yet, so
  the failed jobs can be run again.
- Pull requests that change packaging build and install everything, too.

## One-time setup

PyPI must trust the workflow before the first release. Add a "pending publisher"
at <https://pypi.org/manage/account/publishing/>:

| Field | Value |
| --- | --- |
| PyPI Project Name | `make-space` |
| Owner | `ColinKennedy` |
| Repository name | `make-space` |
| Workflow name | `release.yml` |
| Environment name | `pypi` |
