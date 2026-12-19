// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/aliasing/AL02.py (Rule_AL02).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! AL02 (implicit or explicit aliasing of a column) over the rule
//! interface of `sqll_lint`.
//!
//! `Rule_AL02` is a subclass of `Rule_AL01`: after its own check, it calls
//! the `_eval` of AL01 ([`crate::al01::eval`]) with its own
//! `_target_parent_types`. The crawl is that of AL01.

use sqll_lint::{CrawlBehaviour, LintError, LintResult, Rule, RuleContext};
use sqll_tree::SegmentType;

use crate::al01::{eval, CRAWL_TYPES};

const TARGET_PARENT_TYPES: [SegmentType; 1] = [SegmentType::SELECT_CLAUSE_ELEMENT];

/// The rule `AL02` (`aliasing.column`).
pub struct RuleAL02;

impl Rule for RuleAL02 {
    fn code(&self) -> &'static str {
        "AL02"
    }
    fn name(&self) -> &'static str {
        "aliasing.column"
    }
    fn description(&self) -> &'static str {
        "Implicit/explicit aliasing of columns."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "core", "aliasing"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L012"]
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
        // T-SQL has a second form of a column alias: `select alias = value`,
        // not `select value as alias`. The rule does not examine it.
        let alias_operator = context.segment.child(&[SegmentType::ALIAS_OPERATOR]);
        if alias_operator.is_some_and(|op| op.raw() == "=") {
            return Ok(Vec::new());
        }
        eval(context, &TARGET_PARENT_TYPES)
    }
}
