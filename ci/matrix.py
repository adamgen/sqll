#!/usr/bin/env python3
"""Print the CI test matrix: one entry for each suite, tool, and shard.

ci/matrix.d/ has one fragment for each track: ci/matrix.d/<track>.json
(PROCESS.md, "Tracks"). Each fragment is a list of {"suite", "tool",
"shards"}. The matrix is all fragments, in the order of their file names.
To add a suite or a tool to CI, add an entry to the fragment of your track.
The report job gives the same folder to "sqll-harness merge --expect"
(merge.load_expected reads it the same way), so a missing shard report
makes CI fail.

The entries of the S7 suites (S7_SUITES) are not in the matrix of the test
jobs: with --s7, the output is only these entries, for the s7 jobs ("sqll-
harness s7 run"). The s7-report job gives the folder to "sqll-harness s7
merge --expect". The S7 runner has no shards, so an S7 entry must have 1
shard.

The entries of the S6 suites (S6_SUITES; S6: templater parity, sqll passes
100% of the placeholder and Python format-string templater fixtures that do
not need a Python runtime) are the same for the s6 jobs ("sqll-harness s7
run --scope s6"): with --s6, the output is only these entries, and the
s6-report job gives the folder to "sqll-harness s7 merge --scope s6
--expect". They run on the S7 runner, so an S6 entry must have 1 shard.

Usage: ci/matrix.py [--s7 | --s6] [MATRIX_DIR_OR_JSON]
"""

import json
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent / "matrix.d"
# The S7 suites (harness/sqll_harness/s7_tests/suites.py; a unit test
# compares them). This script runs before the harness is installed, so it
# does not import it.
S7_SUITES = ("s7_rules", "s7_config", "s7_cli")
# The S6 suites (harness/sqll_harness/s6/scope.py, SUITES; a unit test
# compares them).
S6_SUITES = ("s6_placeholder", "s6_python")
USAGE = "usage: ci/matrix.py [--s7 | --s6] [MATRIX_DIR_OR_JSON]"


def kind_of(suite: str) -> str:
    """The matrix of a suite: s7, s6, or s1."""
    if suite in S7_SUITES:
        return "s7"
    if suite in S6_SUITES:
        return "s6"
    return "s1"


def load(path: Path) -> list[dict]:
    """Return the entries of a fragment, or of all fragments of a folder."""
    if not path.is_dir():
        entries = json.loads(path.read_text(encoding="utf8"))
        if not isinstance(entries, list):
            raise ValueError(f"{path}: not a list")
        return entries
    files = sorted(path.glob("*.json"))
    if not files:
        raise ValueError(f"{path}: no *.json fragment")
    return [e for f in files for e in load(f)]


def expand(entries: list[dict], s7: bool = False, s6: bool = False) -> dict:
    """The matrix of the S1 entries, with s7 of the S7 entries, or with s6 of
    the S6 entries. Each entry is checked."""
    if s7 and s6:
        raise ValueError("s7 and s6 cannot be used together")
    want = "s7" if s7 else "s6" if s6 else "s1"
    include = []
    seen = set()
    for e in entries:
        suite, tool, shards = e["suite"], e["tool"], int(e["shards"])
        if shards < 1:
            raise ValueError(f"{suite}/{tool}: shards must be 1 or more")
        if kind_of(suite) == "s7" and shards != 1:
            raise ValueError(f"{suite}/{tool}: an S7 suite must have 1 shard")
        if kind_of(suite) == "s6" and shards != 1:
            raise ValueError(f"{suite}/{tool}: an S6 suite must have 1 shard")
        if (suite, tool) in seen:
            raise ValueError(f"{suite}/{tool}: two entries")
        seen.add((suite, tool))
        if kind_of(suite) != want:
            continue
        for k in range(1, shards + 1):
            include.append(
                {
                    "suite": suite,
                    "tool": tool,
                    "shard": f"{k}/{shards}",
                    "name": f"{suite}-{tool}-{k}-of-{shards}",
                }
            )
    return {"include": include}


def main(argv: list[str]) -> int:
    # --s7 or --s6 can be before or after the path. Another option, a second
    # option, or more than 1 path is an error (exit code 2): a wrong command
    # must not print a matrix.
    options = [a for a in argv if a in ("--s7", "--s6")]
    rest = [a for a in argv if a not in ("--s7", "--s6")]
    if len(options) > 1 or len(rest) > 1 or any(a.startswith("-") for a in rest):
        print(USAGE, file=sys.stderr)
        return 2
    path = Path(rest[0]) if rest else DEFAULT
    matrix = expand(load(path), s7="--s7" in options, s6="--s6" in options)
    print(json.dumps(matrix, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
