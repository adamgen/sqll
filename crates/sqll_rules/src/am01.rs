// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/ambiguous/AM01.py (Rule_AM01).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! AM01 (`DISTINCT` in a `SELECT` statement with `GROUP BY`) over the rule
//! interface of `sqll_lint`.
//!
//! sqlfluff reads the child queries with the functional segments
//! (`Segments.children`); sqll reads them with the typed view
//! (`children_of`).

use sqll_lint::{CrawlBehaviour, LintError, LintResult, Rule, RuleContext};
use sqll_tree::SegmentType;

const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::SELECT_STATEMENT];

/// The rule `AM01` (`ambiguous.distinct`).
pub struct RuleAM01;

impl Rule for RuleAM01 {
    fn code(&self) -> &'static str {
        "AM01"
    }
    fn name(&self) -> &'static str {
        "ambiguous.distinct"
    }
    fn description(&self) -> &'static str {
        "Ambiguous use of 'DISTINCT' in a 'SELECT' statement with 'GROUP BY'."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "core", "ambiguous"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L021"]
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        let segment = context.segment;
        // Do we have a group by clause
        if segment.child(&[SegmentType::GROUPBY_CLAUSE]).is_none() {
            return Ok(Vec::new());
        }
        // Do we have the "DISTINCT" keyword in the select clause
        let distinct = segment
            .children_of(&[SegmentType::SELECT_CLAUSE])
            .flat_map(|clause| clause.children_of(&[SegmentType::SELECT_CLAUSE_MODIFIER]))
            .flat_map(|modifier| modifier.children_of(&[SegmentType::KEYWORD]))
            .find(|keyword| keyword.raw().to_uppercase() == "DISTINCT");
        Ok(distinct
            .map(|keyword| LintResult::new(keyword.id()))
            .into_iter()
            .collect())
    }
}
