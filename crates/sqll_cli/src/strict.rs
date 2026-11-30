//! The strict option (R1 T2; docs/decisions/r1-release.md, item 1).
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
//! In this version, the default mode is also fail closed: the output of
//! each command is the same in the two modes. The harness (test runs,
//! benchmarks, corpus runs, and the case runners) sets `SQLL_STRICT=1` for
//! each run of sqll (`isolated_env` of
//! `harness/sqll_harness/adapters/base.py`), so that its results do not
//! change when the default mode becomes lenient.

use std::ffi::OsString;

use crate::Error;

/// The name of the environment variable.
pub const ENV: &str = "SQLL_STRICT";

/// The help line of the option, for the help text of each command.
pub const HELP: &str = "  --strict                 Fail closed: stop with exit code 2 on each rule,
                           file, or setting that sqll does not support yet
                           (also SQLL_STRICT=1). In this version, the
                           default is also fail closed.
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
