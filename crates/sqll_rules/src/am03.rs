// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/ambiguous/AM03.py (Rule_AM03).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! AM03 (an `ORDER BY` clause where only some columns have `ASC` or `DESC`)
//! over the rule interface of `sqll_lint`.

use sqll_lint::{CrawlBehaviour, Fix, LintError, LintResult, Rule, RuleContext};
use sqll_tree::{NodeRef, SegmentType};

const CRAWL_TYPES: [SegmentType; 1] = [SegmentType::ORDERBY_CLAUSE];

/// The segment that ends an ORDER BY column, and the order that the clause
/// gives for it (`OrderByColumnInfo`).
struct OrderByColumnInfo<'t> {
    column_reference: NodeRef<'t>,
    /// `ASC`, `DESC`, or `None`.
    order: Option<String>,
}

/// `Rule_AM03._get_orderby_info`.
///
/// As in sqlfluff, a comma with no column reference before it does not
/// reset the order: `ORDER BY 1 DESC, a` gives the column `a` the order
/// `DESC`.
fn orderby_info(segment: NodeRef<'_>) -> Vec<OrderByColumnInfo<'_>> {
    let mut result = Vec::new();
    let mut column_reference = None;
    let mut ordering_reference = None;
    for child in segment.children() {
        if child.is_type(SegmentType::COLUMN_REFERENCE) {
            column_reference = Some(child);
        } else if child.is_type(SegmentType::KEYWORD) {
            let raw_upper = child.raw().to_uppercase();
            if raw_upper == "ASC" || raw_upper == "DESC" {
                ordering_reference = Some(raw_upper);
            }
        }
        if child.raw() == "," {
            if let Some(column_reference) = column_reference.take() {
                result.push(OrderByColumnInfo {
                    column_reference,
                    order: ordering_reference.take(),
                });
            }
        }
    }
    // Special handling for last column
    if let Some(column_reference) = column_reference {
        result.push(OrderByColumnInfo {
            column_reference,
            order: ordering_reference,
        });
    }
    result
}

/// The rule `AM03` (`ambiguous.order_by`).
pub struct RuleAM03;

impl Rule for RuleAM03 {
    fn code(&self) -> &'static str {
        "AM03"
    }
    fn name(&self) -> &'static str {
        "ambiguous.order_by"
    }
    fn description(&self) -> &'static str {
        "Ambiguous ordering directions for columns in order by clause."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "ambiguous"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L037"]
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&CRAWL_TYPES)
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        let orderby_spec = orderby_info(context.segment);
        // If ALL columns or NO columns explicitly specify ASC/DESC, all is
        // well.
        let explicit = orderby_spec.iter().filter(|o| o.order.is_some()).count();
        if explicit == 0 || explicit == orderby_spec.len() {
            return Ok(Vec::new());
        }
        // There's a mix of explicit and default sort order. Make everything
        // explicit. Since ASC is default in SQL, add in ASC for fix.
        let mut result = LintResult::new(context.segment.id()).with_description(
            "Ambiguous order by clause. Order by clauses should specify order direction for \
             ALL columns or NO columns.",
        );
        for col_info in orderby_spec.iter().filter(|o| o.order.is_none()) {
            result = result.with_fix(Fix::CreateAfter {
                anchor: col_info.column_reference.id(),
                text: " ASC".to_string(),
            });
        }
        Ok(vec![result])
    }
}
