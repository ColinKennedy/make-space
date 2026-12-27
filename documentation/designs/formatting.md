# Formatting

`src/formatter.rs` looks at each pair of neighboring statements and fixes the gap
between them. It edits whole blank lines only, so code cannot change meaning.

- **Docstrings:** the gap below one is never touched.
- **Comments:** those directly on top of a statement move with it. Deeper-indented
  ones stay with the block above. A detached comment's own blank line counts.
- **Black / ruff compatibility:** 2 blank lines are added next to top-level
  definitions, extra blank lines are only removed from indented code, and
  one-line definitions (e.g. `@overload` stubs) may stay together.
- **Indented selections** are parsed within a fake `if True:`, for editors.
- **Invalid syntax** skips the file. tree-sitter very rarely rejects valid code.

`tests/fixtures/` is for people to read. Write each `after.py` by hand instead of
copying the tool's output. `tests/permutations.rs` covers the combinations.
