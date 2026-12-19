// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/aliasing/AL01.py (Rule_AL01).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! AL01 (implicit or explicit aliasing of a table) over the rule interface
//! of `sqll_lint`.
//!
//! `Rule_AL02` is a subclass of `Rule_AL01`: [`eval`] is the `_eval` of
//! the 2 rules. Each rule gives its `_target_parent_types`.

use std::str::FromStr;

use sqll_config::Value;
use sqll_lint::{CrawlBehaviour, Fix, LintError, LintResult, Rule, RuleContext};
use sqll_tree::SegmentType;

/// The types of the crawl of AL01 and AL02.
pub(crate) const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::ALIAS_EXPRESSION];

const TARGET_PARENT_TYPES: [SegmentType; 2] = [
    SegmentType::FROM_EXPRESSION_ELEMENT,
    SegmentType::MERGE_STATEMENT,
];

/// True if `dialect` is the dialect with this sqlfluff name.
fn is_dialect<D: FromStr + PartialEq>(dialect: D, name: &str) -> bool {
    name.parse().is_ok_and(|d: D| d == dialect)
}

/// `Rule_AL01._eval` for one `alias_expression` of the crawl, with the
/// `_target_parent_types` of the rule.
///
/// An alias with no code child: sqlfluff raises `NotImplementedError`;
/// sqll fails closed (unsupported).
pub(crate) fn eval(
    context: &RuleContext<'_, '_>,
    target_parent_types: &[SegmentType],
) -> Result<Vec<LintResult>, LintError> {
    let segment = context.segment;
    let Some(parent) = segment.parent() else {
        return Ok(Vec::new());
    };
    if !parent.is_any_type(target_parent_types) {
        return Ok(Vec::new());
    }
    let implicit = context.config.get("aliasing").and_then(Value::as_str) == Some("implicit");

    // Search for an AS keyword.
    if let Some(as_keyword) = segment.child(&[SegmentType::ALIAS_OPERATOR]) {
        if !implicit {
            return Ok(Vec::new());
        }
        // Remove the AS keyword and the white space after it.
        let mut result = LintResult::new(as_keyword.id());
        if let Some(whitespace) = segment.child(&[SegmentType::WHITESPACE]) {
            result = result.with_fix(Fix::Delete {
                anchor: whitespace.id(),
            });
        }
        return Ok(vec![result.with_fix(Fix::Delete {
            anchor: as_keyword.id(),
        })]);
    }
    if implicit {
        return Ok(Vec::new());
    }

    // Anchor on the first code child, not on the first code leaf. Some
    // aliases (for example a bare column list `(a, b)`) have their content
    // in a `bracketed` node. An anchor on the bracket in it puts the `AS`
    // into that node, where the `alias_operator` check above cannot see it.
    let Some(identifier) = segment.first_code_child() else {
        return Err(LintError::Unsupported(format!(
            "an alias expression with no code child: {:?} (sqlfluff stops the rule with an \
             exception)",
            segment.raw()
        )));
    };
    // If the sibling before the alias is white space, no more white space
    // is necessary before the AS keyword.
    let has_leading_whitespace = parent
        .children()
        .take_while(|c| *c != segment)
        .last()
        .is_some_and(|c| c.is_type(SegmentType::WHITESPACE));
    let text = if has_leading_whitespace {
        "AS "
    } else {
        " AS "
    };
    Ok(vec![LintResult::new(segment.id()).with_fix(
        Fix::CreateBefore {
            anchor: identifier.id(),
            text: text.to_string(),
        },
    )])
}

/// The rule `AL01` (`aliasing.table`).
pub struct RuleAL01;

impl Rule for RuleAL01 {
    fn code(&self) -> &'static str {
        "AL01"
    }
    fn name(&self) -> &'static str {
        "aliasing.table"
    }
    fn description(&self) -> &'static str {
        "Implicit/explicit aliasing of table."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "aliasing"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L011"]
    }
    fn config_keywords(&self) -> &'static [&'static str] {
        &["aliasing"]
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        // AL01 is disabled for Oracle. AL02 still runs.
        if is_dialect(context.dialect, "oracle") {
            return Ok(Vec::new());
        }
        eval(context, &TARGET_PARENT_TYPES)
    }
}
