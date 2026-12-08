//! The strict option and the default (lenient) mode (R1 T2 and T3;
//! docs/decisions/r1-release.md, items 1, 3, and 4).
//!
//! The flag `--strict` of `parse`, `lint`, `fix`, `rules`, and `dialects`,
//! or the environment variable `SQLL_STRICT=1`, gives the strict mode. The
//! strict mode is the fail-closed behavior: a rule, a setting, an option,
//! or an input that sqll does not support yet gives "unsupported: <item>"
//! and exit code 2.
//!
//! `SQLL_STRICT` not set, empty, or `0` gives the default mode. Each other
//! value gives exit code 2 (fail closed on an unknown value).
//!
//! The default mode changes only these points:
//!
//! 1. The rule selection of `lint`, `fix`, and `rules`: sqll checks each
//!    selected rule that it has. It does not check a selected rule that it
//!    does not have, or that it cannot run with its config. It names each
//!    such rule on stderr ([`not_checked_lines`]) and in the json and yaml
//!    records (the key `rules_not_checked`), and continues.
//! 2. A setting or an option that changes only the speed or the verbosity
//!    (`core:processes`, `core:verbose`, `-v`): a warning on stderr
//!    ([`speed_or_verbosity`]), and sqll continues.
//!
//! Each other fail-closed point is an error with exit code 2 in the two
//! modes. `results/R1/fail-closed.json` lists each point with its behavior
//! in each mode. The harness (test runs, benchmarks, corpus runs, and the
//! case runners) sets `SQLL_STRICT=1` for each run of sqll (`isolated_env`
//! of `harness/sqll_harness/adapters/base.py`), so that a rule that is not
//! checked is never a pass of the harness.

use std::ffi::OsString;

use sqll_lint::NotChecked;

use crate::{unsupported, Error};

/// The name of the environment variable.
pub const ENV: &str = "SQLL_STRICT";

/// The help line of the option, for the help text of each command.
pub const HELP: &str = "  --strict                 Fail closed: stop with exit code 2 on each rule
                           or setting that sqll does not support yet (also
                           SQLL_STRICT=1). The default: sqll names each
                           selected rule that it cannot check on stderr and
                           does not check it, and a speed or verbosity
                           setting gives a warning.
";

/// The mode of a command.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    /// No `--strict` and no `SQLL_STRICT=1`.
    Default,
    /// `--strict` or `SQLL_STRICT=1`.
    Strict,
}

/// The mode of a command: `flag` is true if the command line has
/// `--strict`. The value of `SQLL_STRICT` is always checked.
pub fn mode(flag: bool) -> Result<Mode, Error> {
    mode_of(flag, std::env::var_os(ENV))
}

/// The mode for the flag and a value of `SQLL_STRICT`.
pub fn mode_of(flag: bool, value: Option<OsString>) -> Result<Mode, Error> {
    let env = match value.as_ref().map(|v| v.to_str()) {
        None | Some(Some("")) | Some(Some("0")) => false,
        Some(Some("1")) => true,
        Some(Some(other)) => return Err(bad_value(other)),
        Some(None) => return Err(bad_value(&value.unwrap().to_string_lossy())),
    };
    Ok(if flag || env {
        Mode::Strict
    } else {
        Mode::Default
    })
}

fn bad_value(value: &str) -> Error {
    Error::new(format!("{ENV} must be 1 or 0, not '{value}'."))
}

/// The stderr lines of the default mode for the selected rules that sqll
/// does not check (docs/decisions/r1-release.md, item 3): one line for the
/// rules that sqll does not have, and one line for each rule that sqll
/// cannot run with its config. `selected` is the count of the rules that
/// the config selects.
pub fn not_checked_lines(selected: usize, not_checked: &[NotChecked]) -> Vec<String> {
    let mut lines = Vec::new();
    let missing: Vec<&str> = not_checked
        .iter()
        .filter(|n| n.reason.is_none())
        .map(|n| n.code)
        .collect();
    if !missing.is_empty() {
        lines.push(format!(
            "sqll: not checked: {} of {selected} selected rules (sqll does not have them yet): \
             {}. Use --strict to stop instead.",
            missing.len(),
            missing.join(", ")
        ));
    }
    for n in not_checked {
        if let Some(why) = &n.reason {
            lines.push(format!("sqll: not checked: {} ({why}).", n.code));
        }
    }
    lines
}

/// The warning line of the default mode for a setting or an option that
/// changes only the speed or the verbosity.
pub fn warning_line(item: &str, why: &str) -> String {
    format!("sqll: warning: {item}. {why}. Use --strict to stop instead.")
}

/// A setting that changes only the speed or the verbosity
/// (docs/decisions/r1-release.md, item 1): "unsupported" in the strict mode;
/// in the default mode, the warning line for stderr, and sqll continues.
pub fn speed_or_verbosity(mode: Mode, item: &str, why: &str) -> Result<String, Error> {
    match mode {
        Mode::Strict => Err(unsupported(item, why)),
        Mode::Default => Ok(warning_line(item, why)),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_mode_comes_from_the_flag_and_the_variable() {
        let v = |s: &str| Some(OsString::from(s));
        assert_eq!(mode_of(false, None), Ok(Mode::Default));
        assert_eq!(mode_of(false, v("")), Ok(Mode::Default));
        assert_eq!(mode_of(false, v("0")), Ok(Mode::Default));
        assert_eq!(mode_of(false, v("1")), Ok(Mode::Strict));
        assert_eq!(mode_of(true, None), Ok(Mode::Strict));
        assert_eq!(mode_of(true, v("0")), Ok(Mode::Strict));
        for bad in ["yes", "true", "2", " 1", "1 ", "01"] {
            let e = mode_of(false, v(bad)).unwrap_err();
            assert_eq!(
                e.text,
                format!("Error: SQLL_STRICT must be 1 or 0, not '{bad}'.")
            );
            assert!(!e.stdout);
            // The flag does not hide a bad value.
            assert_eq!(mode_of(true, v(bad)), Err(e));
        }
    }

    #[test]
    fn the_lines_name_each_rule_that_is_not_checked() {
        let missing = |code| NotChecked { code, reason: None };
        assert!(not_checked_lines(3, &[]).is_empty());
        assert_eq!(
            not_checked_lines(79, &[missing("AL01"), missing("TQ04")]),
            [
                "sqll: not checked: 2 of 79 selected rules (sqll does not have them yet): \
              AL01, TQ04. Use --strict to stop instead."
            ]
        );
        let config = NotChecked {
            code: "CP01",
            reason: Some("setting ignore_words_regex = ^a: no regex".to_string()),
        };
        assert_eq!(
            not_checked_lines(2, &[config.clone(), missing("LT01")]),
            [
                "sqll: not checked: 1 of 2 selected rules (sqll does not have them yet): \
                 LT01. Use --strict to stop instead.",
                "sqll: not checked: CP01 (setting ignore_words_regex = ^a: no regex).",
            ]
        );
        assert_eq!(
            not_checked_lines(1, &[config]),
            ["sqll: not checked: CP01 (setting ignore_words_regex = ^a: no regex)."]
        );
    }

    #[test]
    fn a_speed_or_verbosity_setting_is_an_error_only_in_the_strict_mode() {
        let (item, why) = ("2 processes", "sqll lints one file at a time (processes 1)");
        assert_eq!(
            speed_or_verbosity(Mode::Strict, item, why),
            Err(unsupported(item, why))
        );
        assert_eq!(
            speed_or_verbosity(Mode::Default, item, why).unwrap(),
            "sqll: warning: 2 processes. sqll lints one file at a time (processes 1). \
             Use --strict to stop instead."
        );
    }

    #[cfg(unix)]
    #[test]
    fn a_value_that_is_not_utf8_is_an_error() {
        use std::os::unix::ffi::OsStringExt;
        let e = mode_of(false, Some(OsString::from_vec(vec![0x31, 0xff]))).unwrap_err();
        assert_eq!(
            e.text,
            "Error: SQLL_STRICT must be 1 or 0, not '1\u{fffd}'."
        );
    }
}
