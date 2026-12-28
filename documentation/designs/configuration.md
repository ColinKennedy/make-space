# Configuration

Modeled after ruff: rule selectors, the closest `pyproject.toml` wins, nothing is
merged from parent folders unless `extend` names it.

- A package must get the same results from its own folder as from the monorepo's
  root. That's why excludes are judged by the configuration closest to each path.
- Each glob list remembers the folder of the file that declared it.
- `*` stays within one folder and `**` is nested. This is stricter than ruff, where
  `*` also goes into subfolders. Patterns without a slash match names at any depth.
- Explicit paths beat `exclude`, unless `force-exclude`.
- Unknown keys and rule codes are errors, so that typos are noticed.
