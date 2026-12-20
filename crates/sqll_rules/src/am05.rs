// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/ambiguous/AM05.py (Rule_AM05).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! AM05 (a join with no join type) over the rule interface of `sqll_lint`.

use sqll_lint::{CrawlBehaviour, Fix, LintError, LintResult, Rule, RuleConfig, RuleContext};
use sqll_tree::{NodeRef, SegmentType, Variant};

const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::JOIN_CLAUSE];
const KEY: &str = "fully_qualify_join_types";

/// The sqlfluff `segment.type == "keyword"`: the type of the class, not an
/// instance type. Only `KeywordSegment` has the class type `keyword`.
fn is_keyword_class(segment: NodeRef<'_>) -> bool {
    let data = segment.kind().data();
    data.variant == Variant::Raw && data.class == "KeywordSegment"
}

/// sqlfluff reads a keyword of the join clause by its index. With no such
/// keyword it raises an exception; sqll fails closed.
fn no_keyword(index: usize) -> LintError {
    LintError::Unsupported(format!(
        "rule AM05: a join clause with no keyword {index} (sqlfluff raises an exception)"
    ))
}

/// The rule `AM05` (`ambiguous.join`).
pub struct RuleAM05;

impl Rule for RuleAM05 {
    fn code(&self) -> &'static str {
        "AM05"
    }
    fn name(&self) -> &'static str {
        "ambiguous.join"
    }
    fn description(&self) -> &'static str {
        "Join clauses should be fully qualified."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "ambiguous"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L051"]
    }
    fn config_keywords(&self) -> &'static [&'static str] {
        &[KEY]
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    fn check_config(&self, config: &RuleConfig) -> Result<(), LintError> {
        config.get_str(KEY).map(|_| ())
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        let join_types = context.config.get_str(KEY)?.unwrap_or_default();
        let outer = matches!(join_types.as_str(), "outer" | "both");
        let inner = matches!(join_types.as_str(), "inner" | "both");
        if !outer && !inner {
            return Ok(Vec::new());
        }

        let segment = context.segment;
        let mut keywords = segment.children().filter(|s| is_keyword_class(*s));
        // The anchor of a result is the first child of the join clause
        // (`context.segment.segments[0]`). A clause with a keyword has it.
        let (Some(anchor), Some(first)) = (segment.children().next(), keywords.next()) else {
            return Err(no_keyword(0));
        };
        let anchor = anchor.id();
        let first_upper = first.raw().to_uppercase();

        // Identify LEFT/RIGHT/OUTER JOIN and if the next keyword is JOIN.
        if outer && matches!(first_upper.as_str(), "RIGHT" | "LEFT" | "FULL") {
            let second = keywords.next().ok_or_else(|| no_keyword(1))?;
            if second.raw().to_uppercase() == "JOIN" {
                // Define basic-level OUTER capitalization based on JOIN
                let outer_kw = if second.raw() == "JOIN" {
                    " OUTER"
                } else {
                    " outer"
                };
                // Insert OUTER after LEFT/RIGHT/FULL
                return Ok(vec![LintResult::new(anchor).with_fix(Fix::CreateAfter {
                    anchor,
                    text: outer_kw.to_string(),
                })]);
            }
        }

        // Identify lone JOIN by looking at first child segment.
        if inner && first_upper == "JOIN" {
            // Define basic-level INNER capitalization based on JOIN
            let inner_kw = if first.raw() == "JOIN" {
                "INNER "
            } else {
                "inner "
            };
            // Replace lone JOIN with INNER JOIN.
            return Ok(vec![LintResult::new(anchor).with_fix(Fix::CreateBefore {
                anchor,
                text: inner_kw.to_string(),
            })]);
        }

        Ok(Vec::new())
    }
}
