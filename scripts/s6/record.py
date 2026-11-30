#!/usr/bin/env python3
"""Record the results of the S6 suites in results/S6/ with one command.

S6 (templater parity: sqll passes 100% of the placeholder and Python
format-string templater fixtures that do not need a Python runtime).

  uv run --frozen --project harness python scripts/s6/record.py [--jobs N]

It runs the commands of the CI jobs s6 and s6-report (.github/workflows/ci.yml)
and writes their output to results/S6/:

  report.json                 sqll-harness s7 run --scope s6 (all suites and
                              tools; the sqll binary is out/sqll/bin/sqll of
                              scripts/build-sqll), with the known-failure
                              check of results/S6/known_failures/
  summary.json                sqll-harness s7 summarize --scope s6
  oracle.json                 scripts/s7-tests/oracle --scope s6 --write
  oracle-trace-sqlfluff.json  the trace of the oracle

It does not write the known-failure lists (results/S6/known_failures/): each
reason gives the task that removes it, so a person or an agent writes them.
The run prints each difference between the results and the lists.

Exit code: 2 if a command has an error (then the next commands do not run),
else 1 if a command fails (for example a difference from the known-failure
lists, or an oracle error), else 0.
"""

import argparse
import subprocess
import sys

from sqll_harness import cli
from sqll_harness.paths import REPO_ROOT

RESULTS = REPO_ROOT / "results" / "S6"
ORACLE = REPO_ROOT / "scripts" / "s7-tests" / "oracle"
REPORT = str(RESULTS / "report.json")


def harness_commands(jobs: int) -> list[list[str]]:
    """The sqll-harness commands of the record, in order."""
    known = str(RESULTS / "known_failures")
    return [
        ["s7", "run", "--scope", "s6", "--jobs", str(jobs)]
        + ["--known-failures", known, "--out", REPORT],
        ["s7", "summarize", "--scope", "s6", REPORT]
        + ["--out", str(RESULTS / "summary.json")],
    ]


def oracle_command() -> list[str]:
    """The oracle command. --write also writes oracle.json and the trace to
    results/S6/."""
    out = str(REPO_ROOT / "out" / "s6" / "oracle.json")
    return [
        *(sys.executable, str(ORACLE), "--scope", "s6", "--report", REPORT),
        *("--out", out, "--write"),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args(argv)
    status = 0
    for command in harness_commands(args.jobs):
        print(f"$ sqll-harness {' '.join(command)}", flush=True)
        code = cli.main(command)
        if code == 2:
            return 2
        status = max(status, code)
    oracle = oracle_command()
    print(f"$ {' '.join(oracle[1:])}", flush=True)
    code = subprocess.run(oracle, check=False).returncode
    if code not in (0, 1):
        return 2
    return max(status, code)


if __name__ == "__main__":
    sys.exit(main())
