// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/capitalisation/CP02.py (Rule_CP02).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! CP02 (capitalisation of unquoted identifiers) over the rule interface of
//! `sqll_lint`.
//!
//! `Rule_CP02` is a subclass of `Rule_CP01`: after its own checks, it calls
//! the `_eval` of CP01 ([`crate::capitalisation::eval`]). It does not set
//! `_exclude_types` and `_exclude_parent_types`, so it has those of CP01.

use sqll_config::Value;
use sqll_lint::{CrawlBehaviour, LintError, LintPhase, LintResult, Rule, RuleConfig, RuleContext};
use sqll_tree::SegmentType;

use crate::capitalisation::{eval, settings, Targets};
use crate::identifiers::identifiers_policy_applicable;

const TARGET_TYPES: [SegmentType; 2] = [
    SegmentType::NAKED_IDENTIFIER,
    SegmentType::PROPERTIES_NAKED_IDENTIFIER,
];
// The values of `Rule_CP01`.
const EXCLUDE_TYPES: [SegmentType; 1] = [SegmentType::LITERAL];
const EXCLUDE_PARENT_TYPES: [SegmentType; 3] = [
    SegmentType::DATA_TYPE,
    SegmentType::DATETIME_TYPE_IDENTIFIER,
    SegmentType::PRIMITIVE_TYPE,
];

const TARGETS: Targets = Targets {
    code: "CP02",
    target_types: &TARGET_TYPES,
    exclude_types: &EXCLUDE_TYPES,
    exclude_parent_types: &EXCLUDE_PARENT_TYPES,
    policy_key: "extended_capitalisation_policy",
    description_elem: "Unquoted identifiers",
};

/// The dialects with the case-sensitive property `enableChangeDataFeed`.
const CHANGE_DATA_FEED_DIALECTS: [&str; 2] = ["databricks", "sparksql"];

/// The rule `CP02` (`capitalisation.identifiers`).
pub struct RuleCP02;

impl Rule for RuleCP02 {
    fn code(&self) -> &'static str {
        "CP02"
    }
    fn name(&self) -> &'static str {
        "capitalisation.identifiers"
    }
    fn description(&self) -> &'static str {
        "Inconsistent capitalisation of unquoted identifiers."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "core", "capitalisation"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L014"]
    }
    fn config_keywords(&self) -> &'static [&'static str] {
        &[
            "extended_capitalisation_policy",
            "unquoted_identifiers_policy",
            "ignore_words",
            "ignore_words_regex",
        ]
    }
    fn lint_phase(&self) -> LintPhase {
        LintPhase::Post
    }
    fn is_fix_compatible(&self) -> bool {
        true
    }
    fn crawl_behaviour(&self) -> CrawlBehaviour {
        CrawlBehaviour::seeker(&TARGET_TYPES)
    }
    fn check_config(&self, config: &RuleConfig) -> Result<(), LintError> {
        settings(config, TARGETS.policy_key).map(|_| ())
    }
    fn eval(&self, context: &mut RuleContext<'_, '_>) -> Result<Vec<LintResult>, LintError> {
        let node = context.segment;
        // Return nothing if identifier is case-sensitive property to enable
        // Change Data Feed
        // https://docs.delta.io/2.0.0/delta-change-data-feed.html#enable-change-data-feed
        if node.raw() == "enableChangeDataFeed"
            && node
                .parent()
                .is_some_and(|p| p.ty() == SegmentType::PROPERTY_NAME_IDENTIFIER)
            && CHANGE_DATA_FEED_DIALECTS
                .iter()
                .any(|name| name.parse() == Ok(context.dialect))
        {
            return Ok(Vec::new());
        }

        // Skip templated segments (e.g., placeholder parameters like
        // :accountId) to avoid incorrect qualification suggestions
        if sqll_lint::linter::is_templated(node.tree(), node.id()) {
            return Ok(Vec::new());
        }

        let policy = context
            .config
            .get("unquoted_identifiers_policy")
            .and_then(Value::as_str)
            .unwrap_or_default();
        if identifiers_policy_applicable(policy, node) {
            eval(context, &TARGETS)
        } else {
            Ok(Vec::new())
        }
    }
}
