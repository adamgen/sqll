"""Tests of the record of the default mode against the strict mode on the
lint and fix benchmark inputs (scripts/release/mode_speed.py;
results/R1/t3-mode-speed.json). Task T3 (goal of the task: in the default
mode, the default config `rules = all` lints with the rules that sqll has
and names each other selected rule; the strict mode does not change) of R1
(first usable release: a released, installable sqll binary that the human
owner can run on real SQL projects now, and a release process for each
later version). The speed goal G3 (speed: no benchmark becomes slower;
CONSTITUTION.md) is the reason of the record."""

import copy
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "release" / "mode_speed.py"


def load():
    spec = importlib.util.spec_from_file_location("mode_speed", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["mode_speed"] = module
    spec.loader.exec_module(module)
    return module


ms = load()
RECORD = json.loads(ms.RECORD_FILE.read_text("utf8"))


def test_the_record_passes_the_check_of_the_script(capsys):
    assert ms.main(["check"]) == 0
    assert json.loads(capsys.readouterr().out) == RECORD["summary"]


def test_the_record_has_each_lint_and_fix_benchmark_with_the_rules_of_sqll():
    definitions = json.loads(
        (REPO_ROOT / "harness/sqll_harness/bench/definitions.json").read_text("utf8")
    )
    want = sorted(
        b["id"] for b in definitions["benchmarks"] if b["command"] in ms.COMMANDS
    )
    assert len(want) == 168
    assert sorted(r["id"] for r in RECORD["results"]) == want
    assert RECORD["rules"] == "CP01,CP03,CP04"
    assert RECORD["profile"]["name"] == "full"
    assert RECORD["profile"]["min_runs"] >= 3


def test_each_benchmark_has_the_same_output_and_is_not_slower():
    summary = RECORD["summary"]
    assert summary["benchmarks"] == summary["valid"] == summary["same_output"] == 168
    assert summary["slower"] == [] and summary["output_differs"] == []
    for r in RECORD["results"]:
        assert r["status"] == {"strict": "valid", "default": "valid"}, r["id"]
        assert r["same_output"] is True, r["id"]
        for metric in ("wall", "cpu"):
            assert r[metric]["change"] != "slower", r["id"]
            for mode in ("strict", "default"):
                assert r[mode][f"{metric}_s"]["n"] >= 3, r["id"]


def test_a_slower_default_mode_or_a_different_output_fails_the_check():
    slower = copy.deepcopy(RECORD["results"])
    slower[0]["wall"]["change"] = "slower"
    assert not ms.ok(ms.summarize(slower))
    differs = copy.deepcopy(RECORD["results"])
    differs[0]["same_output"] = False
    assert not ms.ok(ms.summarize(differs))
    assert ms.ok(ms.summarize(RECORD["results"]))
