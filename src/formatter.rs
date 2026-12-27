//! Find where blank lines belong in Python source code and put them there.
//!
//! Only whole blank lines are ever added or removed, and only between two
//! statements, so the code's meaning cannot change.

use std::ops::Range;

use anyhow::{bail, Context, Result};
use tree_sitter::{Node, Parser};

use crate::rules::{Rule, RuleSet, Statement};

const BYTE_ORDER_MARK: char = '\u{feff}';

/// Gives already-indented code something to be nested in, so that it parses.
const INDENTED_CODE_PARENT: &str = "if True:\n";

/// Comments that turn formatting off, paired with what turns it on again.
const SWITCHES: [(&str, &str); 2] = [
    ("# fmt: off", "# fmt: on"),
    ("# make-space: off", "# make-space: on"),
];

/// One place whose blank lines are wrong.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Diagnostic {
    pub rule: Rule,
    /// The 1-based line of the statement below the gap.
    pub line: usize,
    /// The 1-based column of the statement below the gap.
    pub column: usize,
    pub message: String,
}

/// The fixed source code and what was wrong with the original.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Formatted {
    pub text: String,
    pub diagnostics: Vec<Diagnostic>,
}

/// Replace `found` blank lines, which end just above line `line`, with `wanted`.
struct Edit {
    line: usize,
    found: usize,
    wanted: usize,
}

/// The gap between two neighboring statements.
struct Gap {
    /// The 0-based line that blank lines go directly above. It's either the
    /// lower statement or the first of the comments attached to it.
    line: usize,
    /// How many blank lines are there right now.
    blanks: usize,
}

/// Fix the blank lines of `source`.
///
/// Code whose first line is indented is okay, e.g. a selection from an editor.
///
/// Fails if `source` is not valid Python.
pub fn format(source: &str, rules: &RuleSet) -> Result<Formatted> {
    let code = source.strip_prefix(BYTE_ORDER_MARK).unwrap_or(source);
    let indented = is_indented(code);
    let parsed_text = if indented {
        format!("{INDENTED_CODE_PARENT}{code}")
    } else {
        code.to_owned()
    };
    let line_offset = usize::from(indented);

    let mut parser = Parser::new();
    parser
        .set_language(&tree_sitter_python::LANGUAGE.into())
        .context("the bundled Python grammar could not be loaded")?;
    let tree = parser
        .parse(&parsed_text, None)
        .context("the Python parser stopped early")?;
    let root = tree.root_node();

    if root.has_error() {
        match first_error_line(root) {
            Some(line) => bail!(
                "invalid Python syntax near line {}",
                (line + 1).saturating_sub(line_offset).max(1)
            ),
            None => bail!("invalid Python syntax"),
        }
    }

    let lines: Vec<&str> = parsed_text.split_inclusive('\n').collect();
    let mut edits = Vec::new();
    let mut diagnostics = Vec::new();

    let disabled = disabled_lines(root, &parsed_text);

    for body in statement_bodies(root) {
        let statements = statements(body);

        for (index, pair) in statements.windows(2).enumerate() {
            let [above, below] = [pair[0], pair[1]];

            if index == 0 && is_docstring(body, above) {
                continue;
            }

            let Some((edit, mut diagnostic)) = check_pair(body, above, below, &lines, rules) else {
                continue;
            };

            if disabled.iter().any(|range| range.contains(&edit.line)) {
                continue;
            }

            diagnostic.line -= line_offset;
            edits.push(edit);
            diagnostics.push(diagnostic);
        }
    }

    edits.sort_by_key(|edit| edit.line);
    diagnostics.sort_by_key(|diagnostic| (diagnostic.line, diagnostic.column));

    let fixed = apply(&lines, &edits);
    let prefix = &source[..source.len() - code.len()];
    let fixed_code = &fixed[parsed_text.len() - code.len()..];

    Ok(Formatted {
        text: format!("{prefix}{fixed_code}"),
        diagnostics,
    })
}

/// Check if the first line of real code starts with whitespace.
fn is_indented(code: &str) -> bool {
    code.lines()
        .find(|line| !is_blank(line) && !line.trim_start().starts_with('#'))
        .is_some_and(|line| line.starts_with([' ', '\t']))
}

fn is_blank(line: &str) -> bool {
    line.trim_matches([' ', '\t', '\r', '\n']).is_empty()
}

fn children(node: Node<'_>) -> Vec<Node<'_>> {
    let mut cursor = node.walk();

    node.children(&mut cursor).collect()
}

fn first_error_line(root: Node<'_>) -> Option<usize> {
    let mut stack = vec![root];

    while let Some(node) = stack.pop() {
        if node.is_error() || node.is_missing() {
            return Some(node.start_position().row);
        }

        stack.extend(children(node).into_iter().rev().filter(Node::has_error));
    }

    None
}

/// Find every node that directly holds a sequence of statements.
fn statement_bodies(root: Node<'_>) -> Vec<Node<'_>> {
    let mut bodies = Vec::new();
    let mut stack = vec![root];

    while let Some(node) = stack.pop() {
        if matches!(node.kind(), "module" | "block") {
            bodies.push(node);
        }

        stack.extend(children(node));
    }

    bodies
}

/// The statements directly within `body`, without its comments.
fn statements(body: Node<'_>) -> Vec<Node<'_>> {
    children(body)
        .into_iter()
        .filter(|node| node.is_named() && !node.is_extra())
        .collect()
}

/// Compare the blank lines between two neighbors to what `rules` ask for.
fn check_pair(
    body: Node<'_>,
    above: Node<'_>,
    below: Node<'_>,
    lines: &[&str],
    rules: &RuleSet,
) -> Option<(Edit, Diagnostic)> {
    let before = control_flow(below).map(Rule::Before);
    let after = control_flow(above)
        .filter(|statement| is_block(*statement))
        .or_else(|| multiline_definition(above))
        .map(Rule::After);

    if before.is_none() && after.is_none() {
        return None;
    }

    let gap = find_gap(above, below, lines)?;
    let is_module = body.kind() == "module";

    let (rule, wanted) = if gap.blanks == 0 {
        let rule = [before, after]
            .into_iter()
            .flatten()
            .find(|rule| rules.contains(*rule))?;
        // PEP 8 wants two blank lines around top-level functions and classes
        let next_to_definition = is_definition(above) || is_definition(below);

        (
            rule,
            if is_module && next_to_definition {
                2
            } else {
                1
            },
        )
    } else if gap.blanks > 1 && !is_module && rules.contains(Rule::TooManyBlankLines) {
        (Rule::TooManyBlankLines, 1)
    } else {
        return None;
    };

    let start = below.start_position();
    let diagnostic = Diagnostic {
        rule,
        line: start.row + 1,
        column: start.column + 1,
        message: describe(rule, wanted, gap.blanks),
    };
    let edit = Edit {
        line: gap.line,
        found: gap.blanks,
        wanted,
    };

    Some((edit, diagnostic))
}

fn describe(rule: Rule, wanted: usize, found: usize) -> String {
    let plural = if wanted == 1 { "" } else { "s" };

    match rule {
        Rule::Before(statement) => format!(
            "expected {wanted} blank line{plural} before `{}`",
            statement.keyword()
        ),
        Rule::After(statement) => format!(
            "expected {wanted} blank line{plural} after `{}` block",
            statement.keyword()
        ),
        Rule::TooManyBlankLines => format!("too many blank lines ({found})"),
    }
}

/// Classify `node`, if it's a statement that may need a blank line.
fn control_flow(node: Node<'_>) -> Option<Statement> {
    Some(match node.kind() {
        "for_statement" => Statement::For,
        "if_statement" => Statement::If,
        "match_statement" => Statement::Match,
        "try_statement" => Statement::Try,
        "while_statement" => Statement::While,
        "with_statement" => Statement::With,
        "break_statement" => Statement::Break,
        "continue_statement" => Statement::Continue,
        "raise_statement" => Statement::Raise,
        "return_statement" => Statement::Return,
        // A bare `yield`. Not `x = yield`, which reads as an assignment.
        "expression_statement" if node.child(0)?.kind() == "yield" => Statement::Yield,
        _ => return None,
    })
}

fn is_block(statement: Statement) -> bool {
    matches!(
        statement,
        Statement::For
            | Statement::If
            | Statement::Match
            | Statement::Try
            | Statement::While
            | Statement::With
    )
}

/// Classify `node`, if it's a function or class whose body has its own lines.
///
/// One-liners are often stacked on purpose, e.g. `@overload` functions whose
/// body is `...`. Black leaves those alone, too.
fn multiline_definition(node: Node<'_>) -> Option<Statement> {
    let definition = node.child_by_field_name("definition").unwrap_or(node);
    let statement = match definition.kind() {
        "function_definition" => Statement::Def,
        "class_definition" => Statement::Class,
        _ => return None,
    };
    let body = definition.child_by_field_name("body")?;
    let colon = children(definition)
        .into_iter()
        .rfind(|child| child.kind() == ":")?;

    (body.start_position().row > colon.end_position().row).then_some(statement)
}

fn is_definition(node: Node<'_>) -> bool {
    matches!(
        node.kind(),
        "function_definition" | "class_definition" | "decorated_definition"
    )
}

/// Check if `first`, the first statement of `body`, documents what owns `body`.
fn is_docstring(body: Node<'_>, first: Node<'_>) -> bool {
    let can_have_docstring = match body.parent() {
        None => true,
        Some(owner) => is_definition(owner),
    };

    can_have_docstring
        && first.kind() == "expression_statement"
        && first
            .child(0)
            .is_some_and(|child| matches!(child.kind(), "string" | "concatenated_string"))
}

/// Find where blank lines go between two statements.
///
/// Comments directly on top of `below` belong to it, so blank lines go above
/// them. Deeper-indented comments still belong to the body of `above`, if any.
///
/// Returns `None` if both statements share a line, e.g. `a = 1; return a`.
fn find_gap(above: Node<'_>, below: Node<'_>, lines: &[&str]) -> Option<Gap> {
    let start = below.start_position();
    let first = last_line(above) + 1;

    if start.row < first {
        return None;
    }

    let has_body = is_definition(above) || control_flow(above).is_some_and(is_block);
    let is_attached_comment = |line: &str| {
        let text = line.trim_start_matches([' ', '\t']);

        text.starts_with('#') && (!has_body || line.len() - text.len() <= start.column)
    };
    let comments = lines[first..start.row]
        .iter()
        .rev()
        .take_while(|line| is_attached_comment(line))
        .count();
    let line = start.row - comments;
    let blanks = lines[first..line]
        .iter()
        .rev()
        .take_while(|line| is_blank(line))
        .count();

    Some(Gap { line, blanks })
}

/// Find the 0-based lines after `# fmt: off`, through the next `# fmt: on`.
///
/// `# make-space: off` does the same without affecting black or ruff.
fn disabled_lines(root: Node<'_>, text: &str) -> Vec<Range<usize>> {
    let mut comments = Vec::new();
    let mut stack = vec![root];

    while let Some(node) = stack.pop() {
        if node.kind() == "comment" {
            comments.push(node);
        }

        stack.extend(children(node));
    }

    comments.sort_by_key(Node::start_byte);

    let mut ranges = Vec::new();

    for (off, on) in SWITCHES {
        let mut start = None;

        for comment in &comments {
            let content = text[comment.byte_range()].trim_end();
            let row = comment.start_position().row;

            if content == off {
                start = start.or(Some(row));
            } else if content == on {
                // The gap that holds the "on" comment is still untouched
                ranges.extend(start.take().map(|first| first + 1..row + 1));
            }
        }

        ranges.extend(start.map(|first| first + 1..usize::MAX));
    }

    ranges
}

/// The 0-based line where the code of `node` ends, without trailing comments.
fn last_line(node: Node<'_>) -> usize {
    let mut current = node;

    while let Some(child) = children(current)
        .into_iter()
        .rfind(|child| !child.is_extra() && child.start_byte() < child.end_byte())
    {
        current = child;
    }

    current.end_position().row
}

/// Rebuild the text. `edits` must be sorted by line.
fn apply(lines: &[&str], edits: &[Edit]) -> String {
    let mut output = String::new();
    let mut next = 0;

    for edit in edits {
        let kept_until = edit.line - edit.found;
        output.extend(lines[next..kept_until].iter().copied());

        let newline = if lines[kept_until - 1].ends_with("\r\n") {
            "\r\n"
        } else {
            "\n"
        };
        output.push_str(&newline.repeat(edit.wanted));
        next = edit.line;
    }

    output.extend(lines[next..].iter().copied());

    output
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fix(source: &str) -> String {
        format(source, &RuleSet::default()).unwrap().text
    }

    // These are not fixture files because editors and git like to "repair" them.

    #[test]
    fn keeps_windows_line_endings() {
        assert_eq!(
            fix("a = 1\r\nif a:\r\n    pass\r\n"),
            "a = 1\r\n\r\nif a:\r\n    pass\r\n"
        );
    }

    #[test]
    fn keeps_byte_order_mark() {
        assert_eq!(
            fix("\u{feff}a = 1\nif a:\n    pass\n"),
            "\u{feff}a = 1\n\nif a:\n    pass\n"
        );
    }

    #[test]
    fn keeps_missing_final_newline() {
        assert_eq!(fix("a = 1\nif a: pass"), "a = 1\n\nif a: pass");
    }

    #[test]
    fn accepts_empty_text() {
        assert_eq!(fix(""), "");
        assert_eq!(fix("\n\n"), "\n\n");
    }

    #[test]
    fn reports_the_statement_position() {
        let source = "    a = 1\n    # note\n    return a\n";
        let found = format(source, &RuleSet::default()).unwrap().diagnostics;

        assert_eq!(found.len(), 1);
        assert_eq!(found[0].rule.code(), "MS304");
        assert_eq!((found[0].line, found[0].column), (3, 5));
    }

    #[test]
    fn rejects_invalid_python() {
        let error = format("a = 1\nthis is : not ( python\n", &RuleSet::default()).unwrap_err();

        assert!(error.to_string().starts_with("invalid Python syntax"));
    }
}
