// This file is a port of sqlfluff 4.4.0 code:
// src/sqlfluff/rules/capitalisation/CP05.py (Rule_CP05).
// Source: https://github.com/sqlfluff/sqlfluff, tag 4.4.0,
// commit 0348222a3bcdb0226563f7349c5a39beb0641955.
// Copyright (c) 2018-2026 Alan Cruickshank. MIT License: see
// crates/LICENSE-sqlfluffrs.md. See THIRD_PARTY.md.

//! CP05 (capitalisation of datatypes) over the rule interface of
//! `sqll_lint`.
//!
//! `Rule_CP05` is a subclass of `Rule_CP01`. It has its own `_eval`, which
//! calls only `_handle_segment` of CP01
//! ([`crate::capitalisation::handle_segment`]): for each raw child of a
//! data type, and for a data type identifier that is not in a data type.
//! Thus the exclusions of CP01 have no effect.

use sqll_lint::{CrawlBehaviour, LintError, LintPhase, LintResult, Rule, RuleConfig, RuleContext};
use sqll_tree::SegmentType;

use crate::capitalisation::{handle_segment, settings, Targets};

const TARGET_TYPES: [SegmentType; 4] = [
    SegmentType::DATA_TYPE_IDENTIFIER,
    SegmentType::PRIMITIVE_TYPE,
    SegmentType::DATETIME_TYPE_IDENTIFIER,
    SegmentType::DATA_TYPE,
];
/// The types of which the rule examines the children.
const PARENT_TYPES: [SegmentType; 3] = [
    SegmentType::PRIMITIVE_TYPE,
    SegmentType::DATETIME_TYPE_IDENTIFIER,
    SegmentType::DATA_TYPE,
];
// We don't want to edit symbols, quoted things or identifiers if they
// appear.
const SKIP_CHILD_TYPES: [SegmentType; 3] = [
    SegmentType::SYMBOL,
    SegmentType::IDENTIFIER,
    SegmentType::QUOTED_LITERAL,
];

const TARGETS: Targets = Targets {
    code: "CP05",
    target_types: &TARGET_TYPES,
    exclude_types: &[],
    exclude_parent_types: &[],
    policy_key: "extended_capitalisation_policy",
    description_elem: "Datatypes",
};

/// The rule `CP05` (`capitalisation.types`).
pub struct RuleCP05;

impl Rule for RuleCP05 {
    fn code(&self) -> &'static str {
        "CP05"
    }
    fn name(&self) -> &'static str {
        "capitalisation.types"
    }
    fn description(&self) -> &'static str {
        "Inconsistent capitalisation of datatypes."
    }
    fn groups(&self) -> &'static [&'static str] {
        &["all", "core", "capitalisation"]
    }
    fn aliases(&self) -> &'static [&'static str] {
        &["L063"]
    }
    fn config_keywords(&self) -> &'static [&'static str] {
        &["extended_capitalisation_policy", "ignore_words", "ignore_words_regex"]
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
        let mut results = Vec::new();
        // For some of these segments we want to run the code on
        if node.is_any_type(&PARENT_TYPES) {
            for child in node.children() {
                if child.is_any_type(&SKIP_CHILD_TYPES) || !child.is_type(SegmentType::RAW) {
                    continue;
                }
                results.extend(handle_segment(context, child, &TARGETS)?);
            }
        }

        // Don't process it if it's likely to have been processed by the
        // parent.
        if node.is_type(SegmentType::DATA_TYPE_IDENTIFIER)
            && !node.parent().is_some_and(|p| p.is_any_type(&PARENT_TYPES))
        {
            results.extend(handle_segment(context, node, &TARGETS)?);
        }
        Ok(results)
    }
}
