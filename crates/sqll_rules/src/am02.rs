// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/ambiguous/AM02.py (Rule_AM02).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! AM02 (`UNION` with no `DISTINCT` or `ALL`) over the rule interface of
//! `sqll_lint`.

use std::str::FromStr;

use sqll_lint::{CrawlBehaviour, Fix, LintError, LintResult, Rule, RuleContext};
use sqll_tree::SegmentType;

use crate::capitalisation::python_isupper;

const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::SET_OPERATOR];

/// The dialects that have `UNION DISTINCT` (the sqlfluff dialect names).
/// The rule examines only these dialects.
const DIALECTS: [&str; 10] = [
    "ansi",
    "bigquery",
    "clickhouse",
    "databricks",
    "db2",
    "hive",
    "mysql",
    "redshift",
    "snowflake",
    "trino",
];

/// True if `dialect` is the dialect with one of these sqlfluff names
/// (`context.dialect.name in names`).
fn is_one_of<D: FromStr + PartialEq>(dialect: &D, names: &[&str]) -> bool {
    names
        .iter()
        .any(|name| name.parse().is_ok_and(|d: D| d == *dialect))
}

/// The rule `AM02` (`ambiguous.union`).
pub struct RuleAM02;

impl Rule for RuleAM02 {
    fn code(&self) -> &'static str {
        "AM02"
    }
    fn name(&self) -> &'static str {
        "ambiguous.union"
    }
    fn description(&self) -> &'static str {
        "'UNION [DISTINCT|ALL]' is preferred over just 'UNION'."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "core", "ambiguous"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L033"]
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        if !is_one_of(&context.dialect, &DIALECTS) {
            return Ok(Vec::new());
        }
        let segment = context.segment;
        let raw_upper = segment.raw().to_uppercase();
        if !raw_upper.contains("UNION")
            || raw_upper.contains("ALL")
            || raw_upper.contains("DISTINCT")
        {
            return Ok(Vec::new());
        }
        // Insert DISTINCT after the existing UNION keyword rather than
        // replacing it: the case of UNION is the job of CP01. Match the case
        // of the new keyword to the existing one so an all-caps UNION still
        // gets an all-caps DISTINCT.
        //
        // sqlfluff reads `segments[0]`, which raises an exception for a
        // segment with no children; a `set_operator` of the parser has a
        // child, thus sqll gives no result there.
        let Some(union_keyword) = segment.children().next() else {
            return Ok(Vec::new());
        };
        let distinct_kw = if python_isupper(union_keyword.raw()) {
            " DISTINCT"
        } else {
            " distinct"
        };
        Ok(vec![LintResult::new(segment.id()).with_fix(
            Fix::CreateAfter {
                anchor: union_keyword.id(),
                text: distinct_kw.to_string(),
            },
        )])
    }
}
