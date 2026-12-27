//! Run the real `make-space` command on temporary folders.

use std::fs;
use std::io::Write;
use std::path::Path;
use std::process::{Command, Stdio};

use tempfile::TempDir;

const BAD: &str = "a = 1\nif a:\n    pass\n";
const GOOD: &str = "a = 1\n\nif a:\n    pass\n";
const INVALID: &str = "this is : not ( python\n";

struct Output {
    code: i32,
    stdout: String,
    stderr: String,
}

fn project(files: &[(&str, &str)]) -> TempDir {
    let directory = tempfile::tempdir().unwrap();

    for (name, text) in files {
        let path = directory.path().join(name);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, text).unwrap();
    }

    directory
}

fn run_with_stdin(directory: &Path, arguments: &[&str], stdin: &[u8]) -> Output {
    let mut process = Command::new(env!("CARGO_BIN_EXE_make-space"))
        .args(arguments)
        .current_dir(directory)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    // The command may exit without reading stdin, which is fine
    let _ = process.stdin.take().unwrap().write_all(stdin);
    let output = process.wait_with_output().unwrap();

    Output {
        code: output.status.code().unwrap(),
        stdout: String::from_utf8(output.stdout).unwrap().replace('\\', "/"),
        stderr: String::from_utf8(output.stderr).unwrap().replace('\\', "/"),
    }
}

fn run(directory: &Path, arguments: &[&str]) -> Output {
    run_with_stdin(directory, arguments, b"")
}

/// The files that `check` reports, relative to the working directory.
fn reported(directory: &Path, arguments: &[&str]) -> Vec<String> {
    let output = run(directory, &[&["check"], arguments].concat());
    assert_eq!(output.stderr, "");

    output
        .stdout
        .lines()
        .filter_map(|line| line.split_once(".py:"))
        .map(|(path, _)| format!("{}.py", path.trim_start_matches("./")))
        .collect()
}

#[test]
fn check_reports_without_writing() {
    let root = project(&[("a.py", BAD), ("b.py", GOOD)]);
    let output = run(root.path(), &["check", "."]);

    assert_eq!(output.code, 1);
    assert_eq!(
        output.stdout,
        "./a.py:2:1: MS102 expected 1 blank line before `if`\n\
         Found 1 issue(s). Run `make-space fix` to fix them.\n"
    );
    assert_eq!(fs::read_to_string(root.path().join("a.py")).unwrap(), BAD);
}

#[test]
fn fix_writes() {
    let root = project(&[("a.py", BAD), ("b.py", GOOD), ("c.txt", BAD)]);
    let output = run(root.path(), &["fix", "."]);

    assert_eq!(output.code, 0);
    assert_eq!(fs::read_to_string(root.path().join("a.py")).unwrap(), GOOD);
    assert_eq!(fs::read_to_string(root.path().join("c.txt")).unwrap(), BAD);
    assert_eq!(run(root.path(), &["check", "."]).code, 0);
}

#[test]
fn unreadable_files_do_not_stop_the_others() {
    let root = project(&[("a.py", INVALID), ("b.py", BAD)]);
    fs::write(root.path().join("latin.py"), b"a = '\xe9'\n").unwrap();
    let output = run(root.path(), &["fix", "."]);

    assert_eq!(output.code, 2);
    assert!(output.stderr.contains("invalid Python syntax near line 1"));
    assert!(output.stderr.contains("2 file(s) were skipped."));
    assert_eq!(fs::read_to_string(root.path().join("b.py")).unwrap(), GOOD);
    assert_eq!(
        fs::read_to_string(root.path().join("a.py")).unwrap(),
        INVALID
    );
}

#[test]
fn missing_paths_fail_before_any_change() {
    let root = project(&[("a.py", BAD)]);
    let output = run(root.path(), &["fix", "a.py", "nope.py", "gone"]);

    assert_eq!(output.code, 2);
    assert!(output.stderr.contains("\"nope.py\", \"gone\""));
    assert_eq!(fs::read_to_string(root.path().join("a.py")).unwrap(), BAD);
}

#[test]
fn stdin() {
    let root = project(&[]);
    let pipe = |command, text: &str| run_with_stdin(root.path(), &[command, "-"], text.as_bytes());

    let fixed = pipe("fix", BAD);
    assert_eq!((fixed.code, fixed.stdout.as_str()), (0, GOOD));

    let windows = pipe("fix", &BAD.replace('\n', "\r\n"));
    assert_eq!(windows.stdout, GOOD.replace('\n', "\r\n"));

    let empty = pipe("fix", "");
    assert_eq!((empty.code, empty.stdout.as_str()), (0, ""));

    let invalid = pipe("fix", INVALID);
    assert_eq!((invalid.code, invalid.stdout.as_str()), (2, ""));

    assert_eq!(pipe("check", GOOD).code, 0);
    let checked = pipe("check", BAD);
    assert_eq!(checked.code, 1);
    assert!(checked.stdout.starts_with("<stdin>:2:1: MS102"));
}

#[test]
fn stdin_filename_finds_configuration() {
    let root = project(&[(
        "package/pyproject.toml",
        "[tool.make-space]\nignore = [\"ALL\"]\n",
    )]);
    let arguments = ["fix", "-", "--stdin-filename", "package/new.py"];
    let output = run_with_stdin(root.path(), &arguments, BAD.as_bytes());

    assert_eq!(output.stdout, BAD);
}

#[test]
fn command_line_beats_configuration() {
    let root = project(&[
        ("a.py", BAD),
        ("pyproject.toml", "[tool.make-space]\nselect = [\"MS3\"]\n"),
        ("other.toml", "[tool.make-space]\nselect = [\"MS1\"]\n"),
    ]);
    let count = |arguments: &[&str]| reported(root.path(), arguments).len();

    assert_eq!(count(&["."]), 0);
    assert_eq!(count(&[".", "--isolated"]), 1);
    assert_eq!(count(&[".", "--config", "other.toml"]), 1);
    assert_eq!(count(&[".", "--select", "MS2,MS102"]), 1);
    assert_eq!(count(&[".", "--select", "MS1", "--ignore", "MS102"]), 0);
    assert_eq!(count(&[".", "--isolated", "--ignore", "MS1"]), 0);
}

#[test]
fn bad_configuration_is_explained() {
    for (text, expected) in [
        ("[tool.make-space]\nselct = []\n", "selct"),
        ("[tool.make-space]\nselect = [\"E501\"]\n", "E501"),
        ("[tool.make-space]\nextend = \"no.toml\"\n", "no.toml"),
        (
            "[tool.make-space]\nextend = \"pyproject.toml\"\n",
            "extends itself",
        ),
        ("not toml", "pyproject.toml"),
    ] {
        let root = project(&[("a.py", BAD), ("pyproject.toml", text)]);
        let output = run(root.path(), &["fix", "."]);

        assert_eq!(output.code, 2, "{text}");
        assert!(output.stderr.contains(expected), "{}", output.stderr);
        assert_eq!(fs::read_to_string(root.path().join("a.py")).unwrap(), BAD);
    }
}

#[test]
fn excluded_and_ignored_files() {
    let root = project(&[
        (".git/HEAD", ""),
        (".gitignore", "ignored/\n"),
        ("ignored/a.py", BAD),
        (".venv/lib/a.py", BAD),
        ("build/a.py", BAD),
        ("generated/a.py", BAD),
        ("src/a_pb2.py", BAD),
        (".hidden/a.py", BAD),
        ("src/a.py", BAD),
        ("tests/deep/a.py", BAD),
        (
            "pyproject.toml",
            "[tool.make-space]\n\
             extend-exclude = [\"generated\", \"*_pb2.py\"]\n\
             per-file-ignores = { \"tests/**\" = [\"MS1\"] }\n",
        ),
    ]);

    assert_eq!(reported(root.path(), &["."]), [".hidden/a.py", "src/a.py"]);
    // Naming something explicitly beats excluding it
    assert_eq!(
        reported(root.path(), &["generated/a.py"]),
        ["generated/a.py"]
    );
    assert_eq!(reported(root.path(), &["build"]), ["build/a.py"]);
}

#[test]
fn one_star_is_shallow_and_two_are_nested() {
    let files = ["a.py", "src/a.py", "src/b/a.py", "src/b/c/a.py"];

    for (pattern, matched) in [
        ("*.py", &files[..]),
        ("a.py", &files[..]),
        ("src/*.py", &files[1..2]),
        ("src/*/a.py", &files[2..3]),
        ("src/**/*.py", &files[1..]),
        ("src/**", &files[1..]),
        ("**/b/*.py", &files[2..3]),
        ("**/b/**", &files[2..]),
    ] {
        let unmatched: Vec<_> = files
            .into_iter()
            .filter(|file| !matched.contains(file))
            .collect();

        for (option, expected) in [
            (format!("include = [\"{pattern}\"]"), matched),
            (format!("exclude = [\"{pattern}\"]"), &unmatched[..]),
            (
                format!("per-file-ignores = {{ \"{pattern}\" = [\"ALL\"] }}"),
                &unmatched[..],
            ),
        ] {
            let configuration = format!("[tool.make-space]\n{option}\n");
            let mut project_files = files.map(|file| (file, BAD)).to_vec();
            project_files.push(("pyproject.toml", &configuration));
            let root = project(&project_files);

            assert_eq!(reported(root.path(), &["."]), expected, "{option}");
        }
    }
}

#[test]
fn excluding_a_folder_excludes_everything_in_it() {
    let root = project(&[
        ("src/a.py", BAD),
        ("src/b/c/a.py", BAD),
        (
            "pyproject.toml",
            "[tool.make-space]\nexclude = [\"src/*\"]\n",
        ),
    ]);

    assert_eq!(reported(root.path(), &["."]), [""; 0]);
}

#[test]
fn force_exclude() {
    let root = project(&[
        ("generated/a.py", BAD),
        ("src/a.py", BAD),
        (
            "pyproject.toml",
            "[tool.make-space]\nextend-exclude = [\"generated\"]\nforce-exclude = true\n",
        ),
    ]);

    assert_eq!(
        reported(root.path(), &["generated/a.py", "generated", "src/a.py"]),
        ["src/a.py"]
    );
}

#[test]
fn overlapping_paths_are_reported_once() {
    let root = project(&[("package/a.py", BAD)]);
    let paths = [".", "package", "package/a.py", "./package/../package/a.py"];

    assert_eq!(reported(root.path(), &paths), ["package/a.py"]);
}

fn monorepo() -> TempDir {
    project(&[
        (
            "pyproject.toml",
            "[tool.make-space]\nignore = [\"MS1\"]\nextend-exclude = [\"legacy\"]\n",
        ),
        // Has a pyproject.toml, but nothing about make-space
        (
            "inherits/pyproject.toml",
            "[project]\nname = \"inherits\"\n",
        ),
        ("inherits/a.py", BAD),
        // Replaces the root's configuration
        ("replaces/pyproject.toml", "[tool.make-space]\n"),
        ("replaces/a.py", BAD),
        ("replaces/legacy/a.py", BAD),
        // Builds on the root's configuration
        (
            "extends/pyproject.toml",
            "[tool.make-space]\nextend = \"../pyproject.toml\"\n\
             extend-select = [\"MS102\"]\nextend-exclude = [\"src/skipped\"]\n",
        ),
        ("extends/src/a.py", BAD),
        ("extends/src/b.py", "a = 1\nfor b in a:\n    pass\n"),
        ("extends/src/skipped/a.py", BAD),
        ("extends/legacy/a.py", BAD),
        // Un-excludes a folder that is excluded by default
        ("builds/pyproject.toml", "[tool.make-space]\nexclude = []\n"),
        ("builds/build/a.py", BAD),
    ])
}

#[test]
fn monorepo_from_the_root() {
    let root = monorepo();

    assert_eq!(
        reported(root.path(), &["."]),
        [
            "builds/build/a.py",
            "extends/src/a.py",
            "replaces/a.py",
            "replaces/legacy/a.py",
        ]
    );
}

#[test]
fn monorepo_from_each_package() {
    let root = monorepo();
    let from = |package: &str, path: &str| reported(&root.path().join(package), &[path]);

    assert_eq!(from("inherits", "."), [""; 0]);
    assert_eq!(from("replaces", "."), ["a.py", "legacy/a.py"]);
    assert_eq!(from("extends", "."), ["src/a.py"]);
    assert_eq!(from("extends/src", "."), ["a.py"]);
    assert_eq!(from("extends", "../builds"), ["../builds/build/a.py"]);
}
