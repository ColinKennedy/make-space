//! Turn the paths a user typed into the Python files to work on.

use std::collections::BTreeMap;
use std::path::{self, Path, PathBuf};
use std::sync::Arc;

use anyhow::{bail, Result};
use ignore::WalkBuilder;

use crate::config::{normalize, Resolver};

/// A Python file to work on.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SourceFile {
    /// The path to show, relative if the user typed a relative path.
    pub display: PathBuf,
    /// The absolute path, which configuration is matched against.
    pub absolute: PathBuf,
}

impl SourceFile {
    pub fn new(display: &Path) -> Result<Self> {
        Ok(Self {
            display: display.to_owned(),
            absolute: normalize(&path::absolute(display)?),
        })
    }
}

/// Expand folders and drop excluded files. Each file is returned once, sorted.
///
/// Paths passed explicitly are kept even if excluded, unless `force-exclude`.
///
/// Fails if any path doesn't exist, listing all of the missing ones.
pub fn discover(paths: &[PathBuf], resolver: &Arc<Resolver>) -> Result<Vec<SourceFile>> {
    let missing: Vec<String> = paths
        .iter()
        .filter(|path| !path.exists())
        .map(|path| format!("\"{}\"", path.display()))
        .collect();

    if !missing.is_empty() {
        bail!("not found on disk: {}", missing.join(", "));
    }

    let mut found = BTreeMap::new();

    for path in paths {
        let source = SourceFile::new(path)?;
        let settings = resolver.for_path(&source.absolute)?;

        if settings.force_exclude && settings.is_within_excluded(&source.absolute) {
            continue;
        }

        let sources = if path.is_dir() {
            walk(&source, resolver)?
        } else {
            vec![source]
        };

        for source in sources {
            found.entry(source.absolute.clone()).or_insert(source);
        }
    }

    Ok(found.into_values().collect())
}

/// Find the Python files below `directory`.
///
/// Every folder is judged by the configuration closest to it, so a package gets
/// the same results from its own folder as from the root of its monorepo.
fn walk(directory: &SourceFile, resolver: &Arc<Resolver>) -> Result<Vec<SourceFile>> {
    let settings = resolver.for_directory(&directory.absolute)?;
    let pruner = Arc::clone(resolver);
    let walker = WalkBuilder::new(&directory.display)
        .standard_filters(settings.respect_gitignore)
        .hidden(false)
        .filter_entry(move |entry| {
            // Broken configuration is kept here so that it's reported below
            entry.depth() == 0 || !is_excluded(entry.path(), &pruner).unwrap_or(false)
        })
        .build();
    let mut found = Vec::new();

    for entry in walker {
        let entry = entry?;

        if !entry.file_type().is_some_and(|kind| kind.is_file()) {
            continue;
        }

        let source = SourceFile::new(entry.path())?;

        if resolver
            .for_path(&source.absolute)?
            .is_included(&source.absolute)
        {
            found.push(source);
        }
    }

    Ok(found)
}

fn is_excluded(path: &Path, resolver: &Resolver) -> Result<bool> {
    let source = SourceFile::new(path)?;

    Ok(resolver
        .for_path(&source.absolute)?
        .is_excluded(&source.absolute))
}
