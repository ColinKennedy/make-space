//! Combine every kind of statement, gap, and surrounding block, and make sure
//! that formatting is always safe, stable, and correct.

use make_space::formatter::{self, Formatted};
use make_space::rules::RuleSet;
use rayon::prelude::*;

/// Statements that need no blank lines of their own.
const PLAIN: [&str; 7] = [
    "value = 1",
    "call(\n    1,\n\n    2,\n)",
    "text = \"\"\"\nif a:\n\n\n    return\n\"\"\"",
    "value = 1 \\\n    + 2",
    "one = 1; two = 2",
    "@overload\ndef inner(): ...",
    "class Inner: pass",
];

/// Statements that need a blank line below.
const DEFINITION: [&str; 3] = [
    "def inner():\n    pass",
    "@decorate\nasync def inner():\n    pass",
    "class Inner:\n    pass",
];

/// Statements that need a blank line above.
const FLOW: [&str; 7] = [
    "return",
    "return (\n    1\n)",
    "raise ValueError()",
    "yield",
    "yield from thing",
    "break",
    "continue",
];

/// Statements that need a blank line above and below.
const BLOCK: [&str; 10] = [
    "for a in b:\n    pass",
    "for a in b:\n    pass\nelse:\n    pass",
    "async for a in b:\n    pass",
    "if a:\n    pass\nelif b:\n    pass\nelse:\n    pass",
    "if a: pass",
    "while a:\n    pass",
    "with a:\n    pass",
    "try:\n    pass\nexcept A:\n    pass\nfinally:\n    pass",
    "match a:\n    case 1:\n        pass",
    "if a:\n    if b:\n        pass\n        # nested comment",
];

/// Whatever is in between two statements, and whether it has a blank line.
const GAPS: [(&str, bool); 7] = [
    ("", false),
    ("\n", true),
    ("\n\n\n", true),
    ("  \n", true),
    ("# comment\n", false),
    ("\n\n# comment\n# comment\n", true),
    ("# comment\n\n\n", true),
];

/// Code that a pair of statements goes into, and how deep it's indented there.
const CONTAINERS: [(&str, usize); 9] = [
    ("@", 0),
    ("def outer():\n@", 1),
    ("class Outer:\n    async def outer(self):\n@", 2),
    ("if x:\n    pass\nelif y:\n@else:\n    pass\n", 1),
    ("for x in y:\n    pass\nelse:\n@", 1),
    ("try:\n    pass\nexcept A:\n@finally:\n    pass\n", 1),
    ("match x:\n    case 1:\n@    case 2:\n        pass\n", 2),
    ("with x:\n@# trailing comment\n", 1),
    // Only a selection of some bigger file
    ("@", 2),
];

fn indent(text: &str, depth: usize) -> String {
    text.split_inclusive('\n')
        .map(|line| {
            if line.trim().is_empty() {
                line.to_owned()
            } else {
                format!("{}{line}", "    ".repeat(depth))
            }
        })
        .collect()
}

fn format(source: &str) -> Formatted {
    formatter::format(source, &RuleSet::default())
        .unwrap_or_else(|error| panic!("{error:#}\n---\n{source}"))
}

/// Check that `after` is `before` with nothing but empty lines added to it.
fn only_adds_space(before: &str, after: &str) -> bool {
    let mut remaining = before.split_inclusive('\n').peekable();

    for line in after.split_inclusive('\n') {
        if remaining.next_if_eq(&line).is_none() && !matches!(line, "\n" | "\r\n") {
            return false;
        }
    }

    remaining.next().is_none()
}

/// Check the properties that must hold for any input.
fn check_invariants(source: &str) -> Formatted {
    let formatted = format(source);

    assert!(
        only_adds_space(source, &formatted.text),
        "only blank lines may be added\n---\n{source}"
    );
    assert_eq!(
        source != formatted.text,
        !formatted.diagnostics.is_empty(),
        "diagnostics must agree with the changes\n---\n{source}"
    );

    let again = format(&formatted.text);
    assert_eq!(again.text, formatted.text, "unstable\n---\n{source}");
    assert_eq!(again.diagnostics, [], "unstable\n---\n{source}");

    formatted
}

/// Check every pair of statements within one container.
///
/// Returns how many permutations there were.
fn check_container(container: &str, depth: usize) -> usize {
    let all = || {
        PLAIN
            .iter()
            .chain(&DEFINITION)
            .chain(&FLOW)
            .chain(&BLOCK)
            .copied()
    };
    let mut count = 0;

    for above in all() {
        for below in all() {
            let needs_blank = BLOCK.contains(&above)
                || DEFINITION.contains(&above)
                || BLOCK.contains(&below)
                || FLOW.contains(&below);

            for (gap, has_blank) in GAPS {
                let expected = needs_blank && !has_blank;
                let body = indent(&format!("{above}\n{gap}{below}\n"), depth);

                for newline in ["\n", "\r\n"] {
                    let source = container.replace('@', &body).replace('\n', newline);
                    let formatted = check_invariants(&source);

                    assert_eq!(
                        formatted.diagnostics.len(),
                        usize::from(expected),
                        "wrong number of issues\n---\n{source}"
                    );

                    let newlines = formatted.text.matches('\n').count();
                    let windows = formatted.text.matches("\r\n").count();
                    assert_eq!(windows, if newline == "\n" { 0 } else { newlines });

                    count += 1;
                }
            }
        }
    }

    count
}

#[test]
fn pairs() {
    let count: usize = CONTAINERS
        .par_iter()
        .map(|(container, depth)| check_container(container, *depth))
        .sum();

    assert!(count > 60_000, "only {count} permutations ran");
}

#[test]
fn deep_nesting() {
    let mut source = String::new();

    for depth in 0..60 {
        source.push_str(&indent("value = 1\nif value:\n", depth));
    }

    source.push_str(&indent("value = 1\nreturn value\n", 60));

    assert_eq!(check_invariants(&source).diagnostics.len(), 61);
}

#[test]
fn many_statements() {
    // Slow if the work per statement depends on the number of statements
    let source = "value = 1\nif value:\n    pass\n".repeat(20_000);

    assert_eq!(check_invariants(&source).diagnostics.len(), 39_999);
}
