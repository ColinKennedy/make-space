# Formatting

`src/formatter.rs` looks at each pair of neighboring statements and fixes the gap
between them. It only adds whole blank lines, so code cannot change meaning.

The point is to make space, not to care how much there is. That's why there is no
rule against too many blank lines.

- **Docstrings:** the gap below one is never touched.
- **Comments:** those directly on top of a statement move with it. Deeper-indented
  ones stay with the block above. A detached comment's own blank line counts.
- **Other formatters** must never undo our changes, which
  `scripts/check_formatters.py` checks. That's why 2 blank lines are added next
  to top-level definitions, and one-line definitions (e.g. `@overload` stubs) may
  stay together.
- **Indented selections** are parsed within a fake `if True:`, for editors.
- **Invalid syntax** skips the file. tree-sitter very rarely rejects valid code.

`tests/fixtures/` is for people to read. Write each `after.py` by hand instead of
copying the tool's output. `tests/permutations.rs` covers the combinations.
