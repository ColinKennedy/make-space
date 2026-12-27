//! Read `[tool.make-space]` from `pyproject.toml`, the way ruff does.
//!
//! Each file uses the closest `pyproject.toml` above it that has a
//! `[tool.make-space]` table. Tables in parent folders only have an effect if
//! they are named by `extend`, which lets a monorepo's packages share settings.

use std::collections::{BTreeMap, HashMap};
use std::fs;
use std::path::{self, Component, Path, PathBuf};
use std::sync::{Arc, Mutex, PoisonError};

use anyhow::{bail, Context, Result};
use globset::{GlobBuilder, GlobSet, GlobSetBuilder};
use serde::Deserialize;

use crate::rules::{RuleSet, Selector};

const FILE_NAME: &str = "pyproject.toml";

const DEFAULT_INCLUDE: [&str; 1] = ["*.py"];

/// The same folders that ruff skips.
const DEFAULT_EXCLUDE: [&str; 23] = [
    ".bzr",
    ".direnv",
    ".eggs",
    ".git",
    ".git-rewrite",
    ".hg",
    ".mypy_cache",
    ".nox",
    ".pants.d",
    ".pyenv",
    ".pytest_cache",
    ".ruff_cache",
    ".svn",
    ".tox",
    ".venv",
    "__pypackages__",
    "_build",
    "buck-out",
    "build",
    "dist",
    "node_modules",
    "site-packages",
    "venv",
];

#[derive(Deserialize)]
struct PyProject {
    tool: Option<Tool>,
}

#[derive(Deserialize)]
struct Tool {
    #[serde(rename = "make-space")]
    make_space: Option<Options>,
}

/// `[tool.make-space]`, exactly as the user wrote it.
#[derive(Default, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "kebab-case")]
struct Options {
    extend: Option<PathBuf>,
    select: Option<Vec<String>>,
    #[serde(default)]
    extend_select: Vec<String>,
    ignore: Option<Vec<String>>,
    per_file_ignores: Option<BTreeMap<String, Vec<String>>>,
    #[serde(default)]
    extend_per_file_ignores: BTreeMap<String, Vec<String>>,
    include: Option<Vec<String>>,
    exclude: Option<Vec<String>>,
    #[serde(default)]
    extend_exclude: Vec<String>,
    respect_gitignore: Option<bool>,
    force_exclude: Option<bool>,
}

/// Glob patterns and the folder that they are relative to.
#[derive(Clone, Debug)]
struct Patterns {
    root: PathBuf,
    globs: GlobSet,
}

impl Patterns {
    fn compile<T: AsRef<str>>(root: &Path, patterns: impl IntoIterator<Item = T>) -> Result<Self> {
        let mut builder = GlobSetBuilder::new();

        for pattern in patterns {
            // Keep `*` within one folder. Only `**` goes into subfolders
            let glob = GlobBuilder::new(pattern.as_ref())
                .literal_separator(true)
                .build()?;
            builder.add(glob);
        }

        Ok(Self {
            root: root.to_owned(),
            globs: builder.build()?,
        })
    }

    /// Like ruff, a pattern may match the name or the path from the root.
    fn matches(&self, path: &Path) -> bool {
        let by_path = path
            .strip_prefix(&self.root)
            .is_ok_and(|relative| self.globs.is_match(relative));

        by_path
            || path
                .file_name()
                .is_some_and(|name| self.globs.is_match(name))
    }

    /// Check `path` and each of its parents, up to the root.
    fn matches_any_parent(&self, path: &Path) -> bool {
        if !path.starts_with(&self.root) {
            return self.matches(path);
        }

        path.ancestors()
            .take_while(|ancestor| *ancestor != self.root)
            .any(|ancestor| self.matches(ancestor))
    }
}

type FileIgnores = Vec<(Patterns, Vec<Selector>)>;

fn compile_file_ignores(
    root: &Path,
    ignores: &BTreeMap<String, Vec<String>>,
) -> Result<FileIgnores> {
    ignores
        .iter()
        .map(|(pattern, codes)| {
            Ok((
                Patterns::compile(root, [pattern])?,
                Selector::parse_all(codes)?,
            ))
        })
        .collect()
}

/// Rule choices from the command line, which beat any `pyproject.toml`.
#[derive(Clone, Debug, Default)]
pub struct Overrides {
    /// Replaces the configured `select`, `extend-select`, and `ignore`.
    pub select: Option<Vec<Selector>>,
    /// Adds to the configured `ignore`.
    pub ignore: Vec<Selector>,
}

/// Ready-to-use configuration for the files below some folder.
#[derive(Clone, Debug)]
pub struct Settings {
    select: Vec<Selector>,
    ignore: Vec<Selector>,
    per_file_ignores: FileIgnores,
    include: Patterns,
    exclude: Vec<Patterns>,
    pub respect_gitignore: bool,
    /// Apply `exclude` even to files that were passed explicitly.
    pub force_exclude: bool,
}

impl Settings {
    /// Use the defaults, as if there were no `pyproject.toml`.
    pub fn defaults(root: &Path) -> Result<Self> {
        Ok(Self {
            select: vec![Selector::parse("ALL")?],
            ignore: Vec::new(),
            per_file_ignores: Vec::new(),
            include: Patterns::compile(root, DEFAULT_INCLUDE)?,
            exclude: vec![Patterns::compile(root, DEFAULT_EXCLUDE)?],
            respect_gitignore: true,
            force_exclude: false,
        })
    }

    /// Read `path`, whose globs are relative to `root`.
    ///
    /// Returns `None` if it has no `[tool.make-space]` table.
    pub fn from_pyproject(path: &Path, root: &Path) -> Result<Option<Self>> {
        Self::load(path, root, &mut Vec::new())
    }

    /// Do [`Self::from_pyproject`]. `visited` are the files that led to `path`.
    fn load(path: &Path, root: &Path, visited: &mut Vec<PathBuf>) -> Result<Option<Self>> {
        let describe = || format!("could not load \"{}\"", path.display());
        let identity = fs::canonicalize(path).with_context(describe)?;

        if visited.contains(&identity) {
            bail!("\"{}\" extends itself", path.display());
        }

        visited.push(identity);

        let text = fs::read_to_string(path).with_context(describe)?;
        let project: PyProject = toml::from_str(&text).with_context(describe)?;
        let Some(options) = project.tool.and_then(|tool| tool.make_space) else {
            return Ok(None);
        };

        let base = match &options.extend {
            Some(parent) => Self::load_parent(path, parent, visited).with_context(describe)?,
            None => Self::defaults(root)?,
        };

        base.updated(options, root).with_context(describe).map(Some)
    }

    /// Load the `parent` which the file at `path` names in its `extend`.
    fn load_parent(path: &Path, parent: &Path, visited: &mut Vec<PathBuf>) -> Result<Self> {
        let directory = path::absolute(path)?;
        let directory = directory.parent().unwrap_or(&directory);
        let parent = normalize(&directory.join(parent));
        let parent_root = parent.parent().unwrap_or(&parent);

        Self::load(&parent, parent_root, visited)?
            .with_context(|| format!("\"{}\" has no [tool.make-space] table", parent.display()))
    }

    /// Replace what `options` sets, except `extend-*`, which adds on instead.
    fn updated(mut self, options: Options, root: &Path) -> Result<Self> {
        if let Some(select) = &options.select {
            self.select = Selector::parse_all(select)?;
        }

        self.select
            .extend(Selector::parse_all(&options.extend_select)?);

        if let Some(ignore) = &options.ignore {
            self.ignore = Selector::parse_all(ignore)?;
        }

        if let Some(ignores) = &options.per_file_ignores {
            self.per_file_ignores = compile_file_ignores(root, ignores)?;
        }

        self.per_file_ignores.extend(compile_file_ignores(
            root,
            &options.extend_per_file_ignores,
        )?);

        if let Some(include) = &options.include {
            self.include = Patterns::compile(root, include)?;
        }

        if let Some(exclude) = &options.exclude {
            self.exclude = vec![Patterns::compile(root, exclude)?];
        }

        self.exclude
            .push(Patterns::compile(root, &options.extend_exclude)?);
        self.respect_gitignore = options.respect_gitignore.unwrap_or(self.respect_gitignore);
        self.force_exclude = options.force_exclude.unwrap_or(self.force_exclude);

        Ok(self)
    }

    fn overridden(mut self, overrides: &Overrides) -> Self {
        if let Some(select) = &overrides.select {
            self.select.clone_from(select);
            self.ignore.clear();
        }

        self.ignore.extend(overrides.ignore.iter().cloned());

        self
    }

    /// The rules that apply to the file at the absolute `path`.
    pub fn rules_for(&self, path: &Path) -> RuleSet {
        self.per_file_ignores
            .iter()
            .filter(|(patterns, _)| patterns.matches(path))
            .fold(
                RuleSet::resolve(&self.select, &self.ignore),
                |rules, (_, ignore)| rules.without(ignore),
            )
    }

    pub fn is_included(&self, path: &Path) -> bool {
        self.include.matches(path)
    }

    /// Check the absolute `path`, but not the folders that it's in.
    pub fn is_excluded(&self, path: &Path) -> bool {
        self.exclude.iter().any(|patterns| patterns.matches(path))
    }

    /// Check the absolute `path` and the folders that it's in.
    pub fn is_within_excluded(&self, path: &Path) -> bool {
        self.exclude
            .iter()
            .any(|patterns| patterns.matches_any_parent(path))
    }
}

/// Remove `.` and `..` from the absolute `path`, so that prefixes compare equal.
pub fn normalize(path: &Path) -> PathBuf {
    let mut output = PathBuf::new();

    for component in path.components() {
        match component {
            Component::CurDir => {}
            Component::ParentDir => {
                output.pop();
            }
            other => output.push(other),
        }
    }

    output
}

/// Finds the settings for any path, reading each `pyproject.toml` only once.
///
/// All paths given to it must be absolute and [normalized](normalize).
pub struct Resolver {
    overrides: Overrides,
    /// Used when no `pyproject.toml` applies.
    fallback: Arc<Settings>,
    search: bool,
    cache: Mutex<HashMap<PathBuf, Arc<Settings>>>,
}

impl Resolver {
    /// Look for the closest `pyproject.toml` of each file.
    pub fn searching(working_directory: &Path, overrides: Overrides) -> Result<Self> {
        let fallback = Settings::defaults(working_directory)?;

        Ok(Self::new(fallback, overrides, true))
    }

    /// Ignore every `pyproject.toml`.
    pub fn isolated(working_directory: &Path, overrides: Overrides) -> Result<Self> {
        let fallback = Settings::defaults(working_directory)?;

        Ok(Self::new(fallback, overrides, false))
    }

    /// Use the file at `path` for everything. Its globs are relative to
    /// `working_directory`, which is also what ruff does.
    pub fn explicit(path: &Path, working_directory: &Path, overrides: Overrides) -> Result<Self> {
        let settings = Settings::from_pyproject(path, working_directory)?
            .with_context(|| format!("\"{}\" has no [tool.make-space] table", path.display()))?;

        Ok(Self::new(settings, overrides, false))
    }

    fn new(fallback: Settings, overrides: Overrides, search: bool) -> Self {
        Self {
            fallback: Arc::new(fallback.overridden(&overrides)),
            overrides,
            search,
            cache: Mutex::default(),
        }
    }

    /// Get the settings for whatever is directly within `directory`.
    pub fn for_directory(&self, directory: &Path) -> Result<Arc<Settings>> {
        if !self.search {
            return Ok(Arc::clone(&self.fallback));
        }

        let cached = self
            .cache
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .get(directory)
            .cloned();

        if let Some(settings) = cached {
            return Ok(settings);
        }

        let candidate = directory.join(FILE_NAME);
        let own = if candidate.is_file() {
            Settings::from_pyproject(&candidate, directory)?
        } else {
            None
        };
        let settings = match (own, directory.parent()) {
            (Some(settings), _) => Arc::new(settings.overridden(&self.overrides)),
            (None, Some(parent)) => self.for_directory(parent)?,
            (None, None) => Arc::clone(&self.fallback),
        };
        self.cache
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .insert(directory.to_owned(), Arc::clone(&settings));

        Ok(settings)
    }

    /// Get the settings that decide what happens to the file or folder `path`.
    pub fn for_path(&self, path: &Path) -> Result<Arc<Settings>> {
        self.for_directory(path.parent().unwrap_or(path))
    }
}
