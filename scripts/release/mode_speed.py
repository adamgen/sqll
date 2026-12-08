#!/usr/bin/env python3
"""The default mode against the strict mode of sqll on the lint and fix
benchmark inputs (R1 T3; docs/decisions/r1-release.md, item 1; the speed
goal: no benchmark becomes slower).

    flock /tmp/sqll-machine.lock uv run --frozen --project harness \\
        python scripts/release/mode_speed.py run --scratch DIR [--binary BIN]
    uv run --frozen --project harness python scripts/release/mode_speed.py check

run: for each lint and fix benchmark of the definitions (28 dialects, 3
sizes: 168 benchmarks), with the benchmark settings and only the rules
CP01, CP03, and CP04 (`core.rules`; the option `--rules CP01,CP03,CP04` of
a user gives the same selection):

1. The inputs are those of the definitions
   (harness/sqll_harness/bench/definitions.json). Else the run stops.
2. The 2 series run the same command. The strict series has the
   environment of the harness (`SQLL_STRICT=1`); the default series has
   the same environment with no `SQLL_STRICT`. The runs are in turn, with
   the policy of the full profile (harness/bench.md).
3. The warmup runs must give the same exit code, stdout (each time value
   of a json record as 0.0), stderr, and input file after the run.
4. The default mode against the strict mode with the slowdown rule of
   "sqll-harness bench compare" (harness/bench.md, "Slowdowns"), for the
   wall time and the CPU time.

The record goes to results/R1/t3-mode-speed.json. The exit code is 1 if an
output differs, a series is not valid, or the default mode is slower.
check reads the record and makes the summary again.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))

from sqll_harness import paths  # noqa: E402
from sqll_harness.bench import compare  # noqa: E402
from sqll_harness.bench import definitions as bench_definitions  # noqa: E402
from sqll_harness.bench import inputs as bench_inputs  # noqa: E402
from sqll_harness.bench import report as bench_report  # noqa: E402
from sqll_harness.bench import run as bench_run  # noqa: E402
from sqll_harness.bench.adapter import (  # noqa: E402
    CONFIG_DIR,
    EXPECTED_EXITS,
    INPUT_FILE,
    Context,
)
from sqll_harness.bench.sqll import SqllBench  # noqa: E402
from sqll_harness.bench.timer import (  # noqa: E402
    PROFILES,
    STDERR,
    STDOUT,
    VALID,
    Job,
    Series,
    run_in_turn,
)

RECORD_FILE = ROOT / "results" / "R1" / "t3-mode-speed.json"
KIND = "sqll-r1-t3-mode-speed"
FORMAT = 1
RULES = "CP01,CP03,CP04"
COMMANDS = ("lint", "fix")
PROFILE = "full"
STRICT = "strict"
DEFAULT = "default"
STRICT_VARIABLE = "SQLL_STRICT"


def load_oracle():
    path = ROOT / "scripts" / "s3b" / "cli_oracle.py"
    spec = importlib.util.spec_from_file_location("cli_oracle", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["cli_oracle"] = module
    spec.loader.exec_module(module)
    return module


def output_of(series: Series, mask) -> dict:
    """The output of the warmup run of a series."""
    run = series.warmup_run
    folder = run.folder
    stdout = (folder / STDOUT).read_bytes().decode("utf-8", errors="replace")
    return {
        "exit_code": run.sample.exit_code,
        "stdout": mask(stdout),
        "stderr": (folder / STDERR).read_bytes().decode("utf-8", errors="replace"),
        "file": hashlib.sha256((folder / INPUT_FILE).read_bytes()).hexdigest(),
    }


def one(benchmark: dict, adapter: SqllBench, ctx: Context, work: Path, mask) -> dict:
    """The 2 series of one benchmark: its entry of the record."""
    command = benchmark["command"]
    entry = {"id": benchmark["id"], "command": command, "input": benchmark["input"]}
    config = adapter.config(*ctx.settings_of(benchmark))
    item = adapter.unsupported_command(command, config) or adapter.unsupported(config)
    if item is not None:
        return {**entry, "status": "unsupported", "reason": str(item)}
    data = ctx.input_data(benchmark["input"])
    folder = work / benchmark["id"]
    if folder.exists():
        shutil.rmtree(folder)
    config_file = adapter.write_config(config, folder / CONFIG_DIR)

    def prepare(run_folder: Path) -> None:
        (run_folder / INPUT_FILE).write_bytes(data)

    strict_env = adapter.env()
    assert strict_env[STRICT_VARIABLE] == "1"
    default_env = {k: v for k, v in strict_env.items() if k != STRICT_VARIABLE}
    series = {}
    for mode, env in ((STRICT, strict_env), (DEFAULT, default_env)):
        job = Job(
            argv=adapter.argv(command, config_file, INPUT_FILE),
            expected_exits=EXPECTED_EXITS[command],
            env=env,
            prepare=prepare,
        )
        series[mode] = Series(job, PROFILES[PROFILE], folder / mode)
    strict, default = run_in_turn(list(series.values()))
    entry["status"] = {STRICT: strict.status, DEFAULT: default.status}
    if strict.status != VALID or default.status != VALID:
        return {**entry, "reason": strict.reason or default.reason}
    outputs = {mode: output_of(s, mask) for mode, s in series.items()}
    entry["same_output"] = outputs[STRICT] == outputs[DEFAULT]
    entry["exit_code"] = outputs[STRICT]["exit_code"]
    entry["changes_file"] = outputs[STRICT]["file"] != hashlib.sha256(data).hexdigest()
    entry["stdout_sha256"] = hashlib.sha256(
        outputs[STRICT]["stdout"].encode()
    ).hexdigest()
    entry[STRICT] = strict.stats
    entry[DEFAULT] = default.stats
    # BASE is the strict mode; NEW is the default mode.
    for name, key in compare.METRICS.items():
        entry[name] = compare.metric(name, strict.stats[key], default.stats[key])
    return entry


def summarize(results: list[dict]) -> dict:
    valid = [r for r in results if "wall" in r]
    slower = sorted(
        r["id"]
        for r in valid
        if compare.SLOWER in (r["wall"]["change"], r["cpu"]["change"])
    )
    out = {
        "benchmarks": len(results),
        "valid": len(valid),
        "same_output": sum(1 for r in valid if r["same_output"]),
        "output_differs": sorted(r["id"] for r in valid if not r["same_output"]),
        "not_valid": sorted(r["id"] for r in results if "wall" not in r),
        "slower": slower,
        "faster": sorted(
            r["id"]
            for r in valid
            if compare.FASTER in (r["wall"]["change"], r["cpu"]["change"])
        ),
    }
    for name, key in compare.METRICS.items():
        strict = sum(r[STRICT][key]["median"] for r in valid)
        default = sum(r[DEFAULT][key]["median"] for r in valid)
        ratios = sorted(r[name]["ratio"] for r in valid if r[name]["ratio"] is not None)
        out[name] = {
            "strict_s": round(strict, 6),
            "default_s": round(default, 6),
            "ratio_of_sums": round(default / strict, 4) if strict else None,
            "min_ratio": ratios[0] if ratios else None,
            "max_ratio": ratios[-1] if ratios else None,
        }
    return out


def ok(summary: dict) -> bool:
    return (
        summary["benchmarks"] == summary["valid"] == summary["same_output"] == 168
        and not summary["slower"]
    )


def dumps(data: dict) -> str:
    return json.dumps(data, indent=1) + "\n"


def run(scratch: Path, binary: Path | None) -> int:
    co = load_oracle()
    start = time.monotonic()
    adapter = SqllBench(binary)
    adapter.base_settings["core"]["rules"] = RULES
    defs = bench_definitions.load()
    _, benchmarks = bench_run.plan(
        defs, tools=["sqll"], profile=PROFILE, commands=list(COMMANDS)
    )
    work = scratch / "work"
    if work.exists():
        shutil.rmtree(work)
    built = bench_inputs.build(paths.SQLFLUFF_ROOT)
    errors = bench_definitions.check(defs, built)
    if errors:
        print(
            "mode_speed: the inputs are not those of the definitions", file=sys.stderr
        )
        return 2
    bench_inputs.write(built, work / "inputs")
    ctx = Context(defs, work / "inputs", work / "runs", PROFILES[PROFILE].timeout_s)
    results = []
    for i, b in enumerate(benchmarks, 1):
        entry = one(b, adapter, ctx, work / "runs", co.mask_timings)
        results.append(entry)
        wall = entry.get("wall", {})
        print(
            f"[{i}/{len(benchmarks)}] {b['id']}: {entry['status']} "
            f"same output {entry.get('same_output')} wall {wall.get('ratio')} "
            f"{wall.get('change')}",
            file=sys.stderr,
            flush=True,
        )
    data = {
        "kind": KIND,
        "format": FORMAT,
        "command": "flock /tmp/sqll-machine.lock uv run --frozen --project harness "
        "python scripts/release/mode_speed.py run --scratch $SCRATCH",
        "method": __doc__.split("\n\n", 2)[2].split("\n\nThe record goes", 1)[0],
        "rules": RULES,
        "profile": {"name": PROFILE, **PROFILES[PROFILE].as_dict()},
        "noise": {
            "wall_pct": compare.NOISE.wall_pct,
            "cpu_pct": compare.NOISE.cpu_pct,
            "k": compare.NOISE.k,
            "min_diff_s": compare.NOISE.min_diff_s,
        },
        "sqll": {
            "version": adapter.version(),
            "sha256": hashlib.sha256(Path(adapter.s1.binary).read_bytes()).hexdigest(),
        },
        "harness": bench_report.harness(),
        "machine": bench_report.machine(),
        "time_s": round(time.monotonic() - start, 1),
        "results": results,
        "summary": summarize(results),
    }
    RECORD_FILE.parent.mkdir(parents=True, exist_ok=True)
    RECORD_FILE.write_text(dumps(data), "utf8")
    print(json.dumps(data["summary"], indent=1))
    return 0 if ok(data["summary"]) else 1


def check() -> int:
    data = json.loads(RECORD_FILE.read_text("utf8"))
    summary = summarize(data["results"])
    if summary != data["summary"] or dumps(data) != RECORD_FILE.read_text("utf8"):
        print("mode_speed: the summary is not that of the results", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=1))
    return 0 if ok(summary) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--scratch", type=Path, required=True)
    r.add_argument("--binary", type=Path, default=None)
    sub.add_parser("check")
    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.scratch.resolve(), args.binary)
    return check()


if __name__ == "__main__":
    sys.exit(main())
