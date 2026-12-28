//! Format each `tests/fixtures/*/before.py` and compare it to `after.py`.
//!
//! A fixture may have its own `pyproject.toml`.

use std::fs;
use std::path::Path;

use make_space::config::Settings;
use make_space::formatter;
use pretty_assertions::StrComparison;

/// Describe what is wrong with the fixture in `directory`, if anything.
fn check(directory: &Path) -> Result<(), String> {
    let read = |name: &str| {
        fs::read_to_string(directory.join(name)).map_err(|error| format!("{name}: {error}"))
    };
    let before = read("before.py")?;
    let after = read("after.py")?;

    let configuration = directory.join("pyproject.toml");
    let settings = if configuration.exists() {
        Settings::from_pyproject(&configuration, directory)
            .map_err(|error| format!("{error:#}"))?
            .ok_or("pyproject.toml has no [tool.make-space] table")?
    } else {
        Settings::defaults(directory).map_err(|error| format!("{error:#}"))?
    };
    let rules = settings.rules_for(&directory.join("before.py"));
    let format = |name: &str, text: &str| {
        formatter::format(text, &rules)
            .map(|formatted| formatted.text)
            .map_err(|error| format!("{name}: {error:#}"))
    };

    let actual = format("before.py", &before)?;

    if actual != after {
        return Err(format!(
            "before.py was not formatted into after.py (left: actual, right: after.py)\n{}",
            StrComparison::new(&actual, &after)
        ));
    }

    let again = format("after.py", &after)?;

    if again != after {
        return Err(format!(
            "after.py is not stable (left: actual, right: after.py)\n{}",
            StrComparison::new(&again, &after)
        ));
    }

    Ok(())
}

#[test]
fn fixtures() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures");
    let mut directories: Vec<_> = fs::read_dir(root)
        .unwrap()
        .map(|entry| entry.unwrap().path())
        .collect();
    directories.sort();
    assert!(!directories.is_empty());

    let failures: Vec<String> = directories
        .iter()
        .filter_map(|directory| {
            let name = directory.file_name().unwrap().to_string_lossy();

            check(directory)
                .err()
                .map(|error| format!("=== {name}\n{error}"))
        })
        .collect();

    assert!(
        failures.is_empty(),
        "{} of {} fixtures failed\n\n{}",
        failures.len(),
        directories.len(),
        failures.join("\n")
    );
}
