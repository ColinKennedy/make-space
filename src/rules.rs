//! The rules that users can turn on and off, and how selectors resolve to them.

use std::collections::BTreeSet;

use anyhow::{bail, Result};

/// The Python statements that this tool cares about.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum Statement {
    For,
    If,
    Match,
    Try,
    While,
    With,
    Def,
    Class,
    Break,
    Continue,
    Raise,
    Return,
    Yield,
}

impl Statement {
    /// The Python keyword, for messages.
    pub fn keyword(self) -> &'static str {
        match self {
            Self::For => "for",
            Self::If => "if",
            Self::Match => "match",
            Self::Try => "try",
            Self::While => "while",
            Self::With => "with",
            Self::Def => "def",
            Self::Class => "class",
            Self::Break => "break",
            Self::Continue => "continue",
            Self::Raise => "raise",
            Self::Return => "return",
            Self::Yield => "yield",
        }
    }
}

/// One thing to check, which users refer to by its code.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum Rule {
    /// A blank line is needed above the statement.
    Before(Statement),
    /// A blank line is needed below the (block or definition) statement.
    After(Statement),
    /// Indented code has 2+ blank lines next to control flow.
    TooManyBlankLines,
}

const CODES: [(Rule, &str); 20] = [
    (Rule::Before(Statement::For), "MS101"),
    (Rule::Before(Statement::If), "MS102"),
    (Rule::Before(Statement::Match), "MS103"),
    (Rule::Before(Statement::Try), "MS104"),
    (Rule::Before(Statement::While), "MS105"),
    (Rule::Before(Statement::With), "MS106"),
    (Rule::After(Statement::For), "MS201"),
    (Rule::After(Statement::If), "MS202"),
    (Rule::After(Statement::Match), "MS203"),
    (Rule::After(Statement::Try), "MS204"),
    (Rule::After(Statement::While), "MS205"),
    (Rule::After(Statement::With), "MS206"),
    (Rule::After(Statement::Def), "MS207"),
    (Rule::After(Statement::Class), "MS208"),
    (Rule::Before(Statement::Break), "MS301"),
    (Rule::Before(Statement::Continue), "MS302"),
    (Rule::Before(Statement::Raise), "MS303"),
    (Rule::Before(Statement::Return), "MS304"),
    (Rule::Before(Statement::Yield), "MS305"),
    (Rule::TooManyBlankLines, "MS401"),
];

const EVERYTHING: &str = "ALL";

impl Rule {
    /// The code that users write in configuration, e.g. `"MS304"`.
    pub fn code(self) -> &'static str {
        CODES
            .iter()
            .find(|(rule, _)| *rule == self)
            .map(|(_, code)| *code)
            .expect("every constructed rule is listed in CODES")
    }
}

/// `"ALL"`, a full code such as `"MS304"`, or a prefix such as `"MS3"`.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Selector(String);

impl Selector {
    pub fn parse(text: &str) -> Result<Self> {
        let known = text == EVERYTHING
            || (!text.is_empty() && CODES.iter().any(|(_, code)| code.starts_with(text)));

        if !known {
            bail!(
                "unknown rule selector \"{text}\". Use \"{EVERYTHING}\", a code such as \
                 \"MS304\", or a prefix such as \"MS3\""
            );
        }

        Ok(Self(text.to_owned()))
    }

    pub fn parse_all(texts: &[String]) -> Result<Vec<Self>> {
        texts.iter().map(|text| Self::parse(text)).collect()
    }

    /// How precisely this selector names `code`, or `None` if it doesn't match.
    fn specificity(&self, code: &str) -> Option<usize> {
        if self.0 == EVERYTHING {
            return Some(0);
        }

        code.starts_with(&self.0).then_some(self.0.len())
    }
}

/// The enabled rules.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuleSet(BTreeSet<Rule>);

impl RuleSet {
    /// Like ruff, the more specific selector wins and `ignore` wins ties.
    ///
    /// e.g. selecting `MS304` while ignoring `MS3` keeps `MS304` enabled.
    pub fn resolve(select: &[Selector], ignore: &[Selector]) -> Self {
        let strongest = |selectors: &[Selector], code: &str| {
            selectors
                .iter()
                .filter_map(|selector| selector.specificity(code))
                .max()
        };

        Self(
            CODES
                .iter()
                .filter(|(_, code)| strongest(select, code) > strongest(ignore, code))
                .map(|(rule, _)| *rule)
                .collect(),
        )
    }

    /// Remove every rule matching `ignore`, no matter how it was selected.
    pub fn without(mut self, ignore: &[Selector]) -> Self {
        self.0.retain(|rule| {
            !ignore
                .iter()
                .any(|selector| selector.specificity(rule.code()).is_some())
        });

        self
    }

    pub fn contains(&self, rule: Rule) -> bool {
        self.0.contains(&rule)
    }
}

impl Default for RuleSet {
    /// Everything is on.
    fn default() -> Self {
        Self(CODES.iter().map(|(rule, _)| *rule).collect())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn resolve(select: &[&str], ignore: &[&str]) -> Vec<&'static str> {
        let parse = |texts: &[&str]| -> Vec<Selector> {
            texts
                .iter()
                .map(|text| Selector::parse(text).unwrap())
                .collect()
        };

        RuleSet::resolve(&parse(select), &parse(ignore))
            .0
            .iter()
            .map(|rule| rule.code())
            .collect()
    }

    #[test]
    fn codes_are_unique() {
        let codes: BTreeSet<_> = CODES.iter().map(|(_, code)| code).collect();
        let rules: BTreeSet<_> = CODES.iter().map(|(rule, _)| rule).collect();

        assert_eq!((codes.len(), rules.len()), (CODES.len(), CODES.len()));
    }

    #[test]
    fn specific_selectors_win() {
        assert_eq!(resolve(&["MS304"], &["MS3"]), ["MS304"]);
        assert_eq!(resolve(&["MS4"], &["MS401"]), [""; 0]);
        assert_eq!(resolve(&["MS304"], &["MS304"]), [""; 0]);
        assert_eq!(resolve(&["ALL"], &["MS1", "MS2", "MS3"]), ["MS401"]);
    }

    #[test]
    fn unknown_selectors_fail() {
        assert!(Selector::parse("MS999").is_err());
        assert!(Selector::parse("").is_err());
    }
}
