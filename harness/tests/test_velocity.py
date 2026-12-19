"""The velocity log: scripts/velocity (PROCESS.md, "Velocity").

The tests use no network: they give the functions of the script data
that has the form of the GitHub REST data and of the workflow transcripts.
"""

import importlib.machinery
import importlib.util
import json

from sqll_harness.paths import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "velocity"


def load():
    loader = importlib.machinery.SourceFileLoader("velocity", str(SCRIPT))
    spec = importlib.util.spec_from_loader("velocity", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


V = load()

TRACKS = """tracks:
  core:
    stones: [S3b]
    branches: [claude/core, claude/core-*]
    paths:
      - crates/**
  release:
    stones: [R1]
    branches: [claude/release, claude/release-*]
  S5:
    stones: [S5]
    branches: [claude/s5, claude/s5-*]
"""


def test_passing_counts_each_suite_from_the_known_failures():
    known = (
        "rules/AL01/a  # unsupported: rule AL01\n"
        "rules/AL01/b  # unsupported: rule AL01\n"
        "autofix/ansi/001_x  # unsupported: rule LT05\n"
        "# a comment line\n\n"
    )
    got = V.passing(known)
    assert got == {"rules": 2525, "autofix": 60, "templater": 43}
    assert V.passing(None) == {"rules": None, "autofix": None, "templater": None}


def test_the_feature_is_the_track_of_the_branch():
    globs = V.track_globs(TRACKS)
    assert [t for t, _ in globs] == ["core", "release", "S5"]
    assert V.feature_of("claude/s5-al01", globs) == "S5"
    assert V.feature_of("claude/release", globs) == "release"
    assert V.feature_of("claude/core-x", globs) == "core"
    # A branch that no glob matches gets the core rules (PROCESS.md, Tracks).
    assert V.feature_of("feature/other", globs) == "core"
    assert V.track_stones(TRACKS) == {"S3b": "core", "R1": "release", "S5": "S5"}


def test_a_pr_record_has_the_size_the_time_open_and_the_week(monkeypatch):
    monkeypatch.setattr(
        V,
        "known_at",
        lambda sha: {"m": "rules/x/a\n", "p": "rules/x/a\nrules/x/b\n"}.get(sha),
    )
    monkeypatch.setattr(V, "parent_of", lambda sha: "p")
    pr = {
        "number": 7,
        "title": "T9: CP02",
        "head": {"ref": "claude/s5-cp02"},
        "created_at": "2026-12-14T10:00:00Z",
        "merged_at": "2026-12-14T13:30:00Z",
        "merge_commit_sha": "m",
        "additions": 120,
        "deletions": 30,
        "changed_files": 4,
        "commits": 2,
    }
    rec = V.pr_record(pr, 1, V.track_globs(TRACKS))
    assert rec["feature"] == "S5"
    assert rec["hours_open"] == 3.5
    assert rec["week"] == "2026-W51"
    assert (rec["rules_before"], rec["rules_after"]) == (2525, 2526)
    assert rec["reviews"] == 1


def test_tokens_count_each_request_once_and_name_no_model(tmp_path):
    run = tmp_path / "wf_x"
    run.mkdir()
    usage = {
        "input_tokens": 2,
        "output_tokens": 10,
        "cache_read_input_tokens": 5,
        "cache_creation_input_tokens": 7,
    }
    lines = [
        {"type": "user", "timestamp": "2026-12-14T10:00:00Z"},
        # Two lines of the same request: count once.
        {
            "type": "assistant",
            "requestId": "r1",
            "timestamp": "2026-12-14T10:01:00Z",
            "message": {"model": "m-1", "usage": usage},
        },
        {
            "type": "assistant",
            "requestId": "r1",
            "timestamp": "2026-12-14T10:01:01Z",
            "message": {"model": "m-1", "usage": usage},
        },
        {
            "type": "assistant",
            "requestId": "r2",
            "timestamp": "2026-12-14T10:05:00Z",
            "message": {"model": "m-1", "usage": usage},
        },
    ]
    (run / "agent-a1.jsonl").write_text("\n".join(json.dumps(x) for x in lines), "utf8")
    (run / "agent-a1.meta.json").write_text(
        json.dumps({"description": "author:R1:T4:1", "model": "m-1"}), "utf8"
    )
    rec = V.agent_tokens(
        run / "agent-a1.jsonl", {"description": "author:R1:T4:1"}, "wf_x"
    )
    assert rec["requests"] == 2
    assert (rec["input"], rec["output"], rec["cache_read"], rec["cache_write"]) == (
        4,
        20,
        10,
        14,
    )
    assert (rec["role"], rec["feature"], rec["task"]) == ("author", "R1", "T4")
    assert (rec["start"], rec["end"]) == (
        "2026-12-14T10:00:00Z",
        "2026-12-14T10:05:00Z",
    )
    assert "m-1" not in json.dumps(rec)


def test_the_report_sums_by_feature_and_by_week():
    prs = [
        {
            "feature": "S5",
            "week": "2026-W51",
            "additions": 10,
            "deletions": 5,
            "hours_open": 2.0,
            "rules_before": 38,
            "rules_after": 50,
        },
        {
            "feature": "S5",
            "week": "2026-W52",
            "additions": 1,
            "deletions": 0,
            "hours_open": 4.0,
            "rules_before": 50,
            "rules_after": 51,
        },
        {
            "feature": "core",
            "week": "2026-W51",
            "additions": 3,
            "deletions": 3,
            "hours_open": 1.0,
            "rules_before": None,
            "rules_after": None,
        },
    ]
    toks = [
        {
            "feature": "S5",
            "week": "2026-W51",
            "input": 1,
            "cache_read": 2,
            "cache_write": 3,
            "output": 4,
        }
    ]
    by_feature = V.summarize(prs, toks, "feature")
    assert by_feature["S5"]["prs"] == 2
    assert by_feature["S5"]["lines"] == 16
    assert by_feature["S5"]["rules_gained"] == 13
    assert by_feature["S5"]["mean_hours_open"] == 3.0
    assert (by_feature["S5"]["input_tokens"], by_feature["S5"]["output_tokens"]) == (
        6,
        4,
    )
    assert "rules_gained" not in by_feature["core"]
    by_week = V.summarize(prs, toks, "week")
    assert by_week["2026-W51"]["prs"] == 2 and by_week["2026-W52"]["prs"] == 1


def test_the_records_in_the_repository_are_valid():
    for name, key in (("prs.jsonl", "pr"), ("tokens.jsonl", "agent")):
        path = REPO_ROOT / "results" / "velocity" / name
        if not path.exists():
            continue
        rows = [json.loads(line) for line in path.read_text("utf8").splitlines()]
        assert rows, name
        keys = [r[key] if key == "pr" else (r["run"], r["agent"]) for r in rows]
        assert len(keys) == len(set(keys)), name
