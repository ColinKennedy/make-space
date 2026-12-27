//! The `make-space` command.

use std::env;
use std::fs;
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::sync::Arc;

use anyhow::{bail, Context, Result};
use clap::{Args, Parser, Subcommand};
use rayon::prelude::*;

use make_space::config::{Overrides, Resolver};
use make_space::files::{self, SourceFile};
use make_space::formatter::{self, Diagnostic, Formatted};
use make_space::rules::Selector;

const STDIN: &str = "-";

const EXIT_ISSUES_FOUND: u8 = 1;
const EXIT_ERROR: u8 = 2;

/// Add blank lines around Python control flow.
#[derive(Parser)]
#[command(version)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Report issues without changing any files.
    Check(Arguments),
    /// Fix the issues in the files.
    Fix(Arguments),
}

#[derive(Args)]
struct Arguments {
    /// Files or folders. Use "-" to read stdin; `fix -` prints the result.
    #[arg(required = true)]
    paths: Vec<PathBuf>,
    /// Rules to enable, instead of the configured ones. e.g. MS1,MS304
    #[arg(long, value_delimiter = ',')]
    select: Option<Vec<String>>,
    /// Rules to disable, on top of the configured ones.
    #[arg(long, value_delimiter = ',')]
    ignore: Vec<String>,
    /// Use this pyproject.toml instead of searching for the closest one.
    #[arg(long, conflicts_with = "isolated")]
    config: Option<PathBuf>,
    /// Ignore every pyproject.toml.
    #[arg(long)]
    isolated: bool,
    /// Where stdin's text comes from, to find its configuration.
    #[arg(long)]
    stdin_filename: Option<PathBuf>,
}

fn main() -> ExitCode {
    let result = match Cli::parse().command {
        Command::Check(arguments) => run(&arguments, false),
        Command::Fix(arguments) => run(&arguments, true),
    };

    match result {
        Ok(code) => ExitCode::from(code),
        Err(error) => {
            eprintln!("error: {error:#}");

            ExitCode::from(EXIT_ERROR)
        }
    }
}

fn run(arguments: &Arguments, fix: bool) -> Result<u8> {
    let resolver = Arc::new(make_resolver(arguments)?);
    let reads_stdin = arguments.paths.iter().any(|path| path == Path::new(STDIN));

    if !reads_stdin {
        return run_files(&arguments.paths, &resolver, fix);
    }

    if arguments.paths.len() > 1 {
        bail!("\"{STDIN}\" cannot be combined with other paths");
    }

    run_stdin(arguments.stdin_filename.as_deref(), &resolver, fix)
}

fn make_resolver(arguments: &Arguments) -> Result<Resolver> {
    let overrides = Overrides {
        select: arguments
            .select
            .as_deref()
            .map(Selector::parse_all)
            .transpose()?,
        ignore: Selector::parse_all(&arguments.ignore)?,
    };
    let directory = env::current_dir()?;

    if arguments.isolated {
        Resolver::isolated(&directory, overrides)
    } else if let Some(path) = &arguments.config {
        Resolver::explicit(path, &directory, overrides)
    } else {
        Resolver::searching(&directory, overrides)
    }
}

fn run_stdin(filename: Option<&Path>, resolver: &Resolver, fix: bool) -> Result<u8> {
    let label = filename.unwrap_or(Path::new("<stdin>"));
    let path = SourceFile::new(filename.unwrap_or(Path::new("stdin.py")))?.absolute;
    let rules = resolver.for_path(&path)?.rules_for(&path);

    let mut source = String::new();
    io::stdin()
        .read_to_string(&mut source)
        .context("could not read stdin")?;
    let formatted =
        formatter::format(&source, &rules).with_context(|| label.display().to_string())?;

    if fix {
        io::stdout().write_all(formatted.text.as_bytes())?;

        return Ok(0);
    }

    print_diagnostics(label, &formatted.diagnostics);

    Ok(summarize_check(formatted.diagnostics.len()))
}

/// Process every file, even if some of them cannot be read or parsed.
fn run_files(paths: &[PathBuf], resolver: &Arc<Resolver>, fix: bool) -> Result<u8> {
    let mut issues = 0;
    let mut fixed_files = 0;
    let mut skipped = 0;

    let sources = files::discover(paths, resolver)?;
    let results: Vec<_> = sources
        .par_iter()
        .map(|source| format_file(source, resolver))
        .collect();

    for (source, result) in sources.iter().zip(results) {
        let path = &source.display;
        let formatted = match result {
            Ok(Some(formatted)) => formatted,
            Ok(None) => continue,
            Err(error) => {
                eprintln!("skipped {}: {error:#}", path.display());
                skipped += 1;

                continue;
            }
        };

        issues += formatted.diagnostics.len();

        if fix {
            fs::write(path, &formatted.text)
                .with_context(|| format!("could not write \"{}\"", path.display()))?;
            println!("fixed {}", path.display());
            fixed_files += 1;
        } else {
            print_diagnostics(path, &formatted.diagnostics);
        }
    }

    let code = if !fix {
        summarize_check(issues)
    } else {
        println!("Fixed {issues} issue(s) in {fixed_files} file(s).");

        0
    };

    if skipped > 0 {
        eprintln!("{skipped} file(s) were skipped.");

        return Ok(EXIT_ERROR);
    }

    Ok(code)
}

/// Returns `None` if there is nothing to fix.
fn format_file(source: &SourceFile, resolver: &Resolver) -> Result<Option<Formatted>> {
    let path = &source.absolute;
    let rules = resolver.for_path(path)?.rules_for(path);
    let formatted = formatter::format(&fs::read_to_string(path)?, &rules)?;

    Ok((!formatted.diagnostics.is_empty()).then_some(formatted))
}

fn print_diagnostics(path: &Path, diagnostics: &[Diagnostic]) {
    for diagnostic in diagnostics {
        println!(
            "{}:{}:{}: {} {}",
            path.display(),
            diagnostic.line,
            diagnostic.column,
            diagnostic.rule.code(),
            diagnostic.message,
        );
    }
}

fn summarize_check(issues: usize) -> u8 {
    if issues == 0 {
        println!("All good! No issues were found.");

        return 0;
    }

    println!("Found {issues} issue(s). Run `make-space fix` to fix them.");

    EXIT_ISSUES_FOUND
}
