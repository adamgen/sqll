"""The S9 exit record (status/S9.md, "S9 exit" and "Input for S3"): the
state text, a proof for each criterion, and the numbers of the record are
those of the manifest and of results/S9/baseline.json."""

import re
from collections import Counter

from sqll_harness.corpus import baseline, report
from sqll_harness.corpus.manifest import JINJA, RAW, load
from sqll_harness.paths import REPO_ROOT

MANIFEST = load()
BASE = report.load(baseline.BASELINE)
# The 3 tools of the approval of 2026-11-01. The sqll results are in the
# same baseline (T13); test_s9_baseline.py checks them.
TOOLS = ["sqlfluff", "sqlfluff-rs", "sqruff"]
ALL_TOOLS = ["sqlfluff", "sqlfluff-rs", "sqll", "sqruff"]
STATUS = (REPO_ROOT / "status" / "S9.md").read_text(encoding="utf8")
DECISION = (REPO_ROOT / "docs" / "decisions" / "s9-corpus.md").read_text(
    encoding="utf8"
)
INDEX = (REPO_ROOT / "STATUS.md").read_text(encoding="utf8")
# The approval of the sqll results (orchestrator, 2026-12-01, after the
# second independent check, on main 21b1268). Until then, the state line
# ended with "The sqll results are in the baseline".
APPROVED = (
    "Approved (orchestrator under the standing delegation of the human "
    "owner, 2026-12-01)"
)
STATE = (
    "- State: S9 (external corpus: large, complex SQL files from public "
    "sources, with their source and license; the report shows parse "
    "success and speed for each file, for each tool) approved (human "
    f"owner, 2026-11-01) for sqlfluff, `sqlfluff[rs]`, and sqruff. {APPROVED} "
    "for the sqll results"
)
# The names of AGENTS.md, "Names": a stone, a goal of CONSTITUTION.md, or a
# task. A part of a path (`results/S9/baseline.json`, `scripts/s9/select`)
# is not a name.
NAME = r"(?<![\w/.])(?:S\d+b?|G\d|R\d|[TC]\d+b?)(?![\w/.*])"
AGENTS = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf8")
# The goal of the stone, as each record of the approval gives it after the
# name (AGENTS.md, "Names").
S9_GOAL = (
    "S9 (external corpus: large, complex SQL files from public sources, with"
    " their source and license; the report shows parse success and speed for"
    " each file, for each tool)"
)
# The tasks of S9 and their pull requests (the table "S9 tasks").
TASK_PRS = {
    "T1": 29,
    "T2": 31,
    "T3": 33,
    "T4": 34,
    "T5": 35,
    "T6": 36,
    "T7": 39,
    "T8": 41,
    "T9": 87,
    "T10": 88,
    "T11": 89,
    "T12": 102,
    "T13": 114,
    "T14": 118,
}
LARGE = 500_000
BY_KEY = {(r["file"], r["tool"]): r for r in BASE["results"]}


def _words(text: str) -> str:
    return " ".join(text.split())


def _section(title: str) -> str:
    start = STATUS.index(f"\n## {title}\n")
    end = STATUS.find("\n## ", start + 1)
    return _words(STATUS[start:end])


def _proofs() -> dict[str, str]:
    rows = {}
    for line in STATUS.splitlines():
        if line.startswith("| ") and not line.startswith("| Criterion"):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
            if len(cells) == 2:
                rows[cells[0]] = cells[1]
    return rows


def test_status_has_the_exact_state_text():
    assert STATUS.splitlines().count(STATE) == 1
    assert "The sqll results are in the baseline" not in STATUS
    assert "Request: the approval of S9" not in _words(STATUS)


def _state() -> str:
    start = STATUS.index(STATE)
    return _words(STATUS[start : STATUS.index("\n- History:", start)])


def _same_as_sqlfluff() -> tuple[list[str], list[str]]:
    """The untemplated files where sqll gives the status and the unparsable
    data of sqlfluff, and all the untemplated files."""
    raw = [f.id for f in MANIFEST.files if f.templater == RAW]
    same = [
        f
        for f in raw
        if (BY_KEY[(f, "sqll")]["status"], BY_KEY[(f, "sqll")]["unparsable"])
        == (BY_KEY[(f, "sqlfluff")]["status"], BY_KEY[(f, "sqlfluff")]["unparsable"])
    ]
    return same, raw


def _summary_numbers() -> dict[str, object]:
    """The numbers of the 2 summaries of the proof (the state of
    status/S9.md and the S9 row of STATUS.md), calculated from the manifest
    and the baseline."""
    sqll = [r for r in BASE["results"] if r["tool"] == "sqll"]
    unsupported = [r["file"] for r in sqll if r["status"] == report.UNSUPPORTED]
    jinja = [f.id for f in MANIFEST.files if f.templater == JINJA]
    assert sorted(unsupported) == sorted(jinja)
    same, raw = _same_as_sqlfluff()
    pairs = {pair["other"]: pair for pair in BASE["pairs"]}
    assert sorted(pairs) == ["sqlfluff", "sqruff"]
    # "With no slow file": the list of slow files of each pair is empty.
    assert all(pair["slow_files"] == [] for pair in pairs.values())
    sqruff = [r for r in BASE["results"] if r["tool"] == "sqruff"]
    return {
        "results": len(BASE["results"]),
        "sqll": len(sqll),
        # The new full run of the second check: sqll and sqruff.
        "rerun": len(sqll) + len(sqruff),
        "same": len(same),
        "raw": len(raw),
        "jinja": len(unsupported),
        "sqlfluff": f"{pairs['sqlfluff']['wall_ratio']:.3f}",
        "sqruff": f"{pairs['sqruff']['wall_ratio']:.3f}",
    }


def _smoke_results() -> int:
    """The results of a smoke run of the 4 tools."""
    return len(MANIFEST.selected(smoke=True)) * len(ALL_TOOLS)


def _state_summary() -> str:
    """The exact summary of the proof in the state of status/S9.md. The
    S9 row of STATUS.md has its own, shorter text (`_index_state`)."""
    n = _summary_numbers()
    return (
        "The orchestrator approved the sqll results by the standing delegation"
        " (CONSTITUTION.md, section 5) after an independent check found no"
        ' blocking gap. The data of the check: section "Approval of the sqll'
        ' results" below. Summary of the proof:'
        " 1. CI push run 46606675833 on main `21b1268`: 94 of 94 jobs passed;"
        f' `corpus-merge` gives "The stable data of {n["results"]} results is'
        ' that of the baseline", and the 6 `corpus-full` shards and'
        f" `corpus-smoke` ({_smoke_results()} results) passed."
        " 2. Local runs give the same data: `validate`, `fetch`,"
        " `scripts/s9/select --download --check`, and `check --full` pass; 541"
        " tests of `harness/tests/test_s9_*.py` pass; a new full run of sqll"
        f" and sqruff ({n['rerun']} results) has no difference of status or"
        " unparsable data against the baseline, and a new smoke run of the 4"
        f" tools ({_smoke_results()} results) passes `check --baseline` (all on"
        " 2026-12-01)."
        f" 3. sqll gives the sqlfluff result on {n['same']} of {n['raw']}"
        f" untemplated files, the {n['jinja']} Jinja results are `unsupported`"
        " with their reason, and on the files where both tools of a pair are"
        f" `ok`, the wall time ratios are {n['sqlfluff']} (to sqlfluff) and"
        f" {n['sqruff']} (to sqruff), with no slow file. Limit: the pairs do not"
        ' compare the speed on the other files ("S9 exit", "Limit of the'
        ' pairs").'
        ' The open items after the approval: "S9 exit", "Open items".'
    )


def _index_state() -> str:
    """The exact state cell of the S9 row of STATUS.md: the approval, the
    date, the short summary of the proof, and the link. The row is short
    because STATUS.md has a word limit (test_protocol_docs.py); the full
    data is in status/S9.md."""
    n = _summary_numbers()
    return (
        f"{APPROVED} for the sqll results; approved (human owner, 2026-11-01)"
        f" for sqlfluff, `sqlfluff[rs]`, and sqruff (track S9). {S9_GOAL}. Each"
        " task of the plan is merged. Proof of the independent check on main"
        " `21b1268`: (1) CI push run 46606675833: 94 of 94 jobs passed, and"
        f" `corpus-merge` gives the stable data of the {n['results']} results"
        " of the baseline; (2) local runs and a new full run of sqll and"
        f" sqruff give the same data ({n['rerun']} results); (3) sqll gives the"
        f" sqlfluff result on {n['same']} of {n['raw']} untemplated files, the"
        f" {n['jinja']} Jinja results are `unsupported`, and on the `ok` pairs"
        f" the wall time ratios are {n['sqlfluff']} (to sqlfluff) and"
        f" {n['sqruff']} (to sqruff), with no slow file. Details:"
        ' [status/S9.md](status/S9.md), "Approval of the sqll results"'
    )


def test_the_state_has_the_summary_of_the_approval():
    """The state of status/S9.md has the exact text of the approval and of
    the 3 lines of the summary, with the numbers of the baseline."""
    state = _state()
    assert state.count(_state_summary()) == 1
    assert state.endswith(
        f'{_state_summary()} The last 6 rows of "S9 tasks" give each task of'
        " the sqll part and its state."
    )


def test_each_task_is_done():
    rows = [x for x in STATUS.splitlines() if re.match(r"\| T\d+ \|", x)]
    states = {row.split(" | ")[0][2:]: row.rsplit(" | ", 1)[1] for row in rows}
    assert states == {t: f"Done (PR #{n}) |" for t, n in TASK_PRS.items()}


def test_index_row_records_the_approval():
    """The S9 row of STATUS.md is the exact text of the approval: the
    approval, the date, each of the 3 lines of the summary of the proof
    (with the numbers of the baseline), and the link."""
    (row,) = [x for x in INDEX.splitlines() if x.startswith("| S9 |")]
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert len(cells) == 4
    assert cells[0] == cells[1] == "S9"
    assert cells[2] == _index_state()
    assert cells[3] == "[status/S9.md](status/S9.md)"
    # The parts of the exact text that the record needs.
    assert cells[2].startswith(f"{APPROVED} for the sqll results;")
    for n in (1, 2, 3):
        assert cells[2].count(f"({n}) ") == 1, n
    assert '[status/S9.md](status/S9.md), "Approval of the sqll results"' in cells[2]
    assert "Next task" not in row and "In work" not in row
    # AGENTS.md, "Names": each name in the row has its goal, and the row
    # names no task.
    assert re.findall(NAME, cells[2]) == ["S9", "S9"]
    assert f"(track S9). {S9_GOAL}." in cells[2]


def test_status_records_the_approval_and_its_data():
    part = _section("Approval of the sqll results")
    assert part.startswith(
        f"## Approval of the sqll results {APPROVED[:-1]}; CONSTITUTION.md,"
        f" section 5) for the sqll results of {S9_GOAL}. An independent agent"
        " that did not author the work of this stone checked it on main"
        " `21b1268` on 2026-12-01 in a temporary worktree, and removed the"
        " worktree at the end. Result: no blocking gap."
        " This is the second check. A first independent check, on 2026-11-30"
        " on main `335d6e6` (the merge of PR #118), also found no blocking gap."
    )
    results = BASE["results"]
    timed = [r for r in results if r["status"] in report.TIMED_STATUSES]
    other = [r for r in results if r["status"] not in report.TIMED_STATUSES]
    invalid = [r for r in other if r["status"] == report.INVALID]
    unsupported = [r for r in other if r["status"] == report.UNSUPPORTED]
    assert len(invalid) + len(unsupported) == len(other)
    same, raw = _same_as_sqlfluff()
    smoke = MANIFEST.selected(smoke=True)
    totals = BASE["totals"]
    # The status counts of the CI log are those of the baseline, because
    # the stable data of the CI report is that of the baseline.
    counts = {
        tool: f"{totals[tool]['ok']}, {totals[tool]['unparsable']}, and"
        f" {totals[tool]['invalid']}"
        for tool in ALL_TOOLS
    }
    assert {t: totals[t]["unsupported"] for t in ALL_TOOLS} == {
        "sqlfluff": 0,
        "sqlfluff-rs": 0,
        "sqll": len(unsupported),
        "sqruff": 0,
    }
    assert all(totals[t]["error"] == totals[t]["no_reference"] == 0 for t in ALL_TOOLS)
    sqll, sqruff = totals["sqll"], totals["sqruff"]
    # The statuses of sqll on the untemplated files.
    raw_status = Counter(BY_KEY[(f, "sqll")]["status"] for f in raw)
    version = BASE["tools"]["sqll"]["version"]
    assert version.startswith("0.1.0+tables.5371ded8")
    sizes = [f.bytes for f in MANIFEST.files]
    blobs = {(s.id, b.path) for s in MANIFEST.sources.values() for b in s.license_files}
    for item in (
        "[46606675833](https://github.com/adamgen/sqll/actions/runs/46606675833)"
        " on `21b1268`: 94 of 94 jobs passed, with `corpus-smoke`, the 6"
        " `corpus-full` shards, and `corpus-merge`.",
        '"out/corpus.json: no schema error; complete for its profile and shard.",'
        f' "The stable data of {len(results)} results is that of the baseline'
        ' results/S9/baseline.json.", and "The report has the profile and each'
        ' result of the baseline."',
        "The status counts of that log (`ok`, `unparsable`, `invalid`): sqlfluff"
        f" {counts['sqlfluff']}; `sqlfluff[rs]` {counts['sqlfluff-rs']}; sqll"
        f" {counts['sqll']}, with {sqll['unsupported']} `unsupported`; sqruff"
        f" {counts['sqruff']}.",
        f'The `corpus-smoke` log: "The stable data of {len(smoke) * len(ALL_TOOLS)}'
        ' results is that of the baseline results/S9/baseline.json."',
        "The push runs on `c6f3707` (46494974916, 94 of 94 jobs) and on `335d6e6`"
        " (46461416583, 87 of 87 jobs; the run of the first check) also passed,"
        " with the same 3 lines in the `corpus-merge` log.",
        "Local runs of the check on `21b1268`, all on 2026-12-01,",
        "`python -m sqll_harness.corpus validate`: exit code 0,"
        f" {len(MANIFEST.sources)} sources, {len(MANIFEST.files)} files,"
        f" {len(smoke)} smoke files.",
        f"`fetch`: exit code 0, {len(MANIFEST.files)} SQL files and {len(blobs)}"
        f" license files ({len(MANIFEST.files) + len(blobs) - 1} downloaded and 1"
        " cached), each sha256 checked.",
        "`scripts/s9/select --download --check` (each source read again with"
        ' git at its pinned commit): exit code 0, `"same_as_manifest": true`'
        f" (the manifest: {len(MANIFEST.sources)} sources,"
        f" {len(MANIFEST.files)} files, {sum(sizes)} bytes).",
        "`check results/S9/baseline.json --baseline results/S9/baseline.json"
        f' --full`: exit code 0, "The stable data of {len(results)} results is'
        ' that of the baseline".',
        '`scripts/build-sqll`: exit code 0, "no Python: 0 calls during cargo, no'
        ' pyo3 in 84 packages, 1 binaries without libpython". The sqll version is'
        " `0.1.0+tables.5371ded8...`, the version of the baseline.",
        '`pytest harness/tests/test_s9_*.py` (10 files): "541 passed in 80.79s",'
        " with no skipped test.",
        "A new full-profile corpus run of sqll and sqruff"
        f" ({len(MANIFEST.files)} files, {2 * len(MANIFEST.files)} results):"
        f" exit code 0. The status counts: sqll ok {sqll['ok']}, unparsable"
        f" {sqll['unparsable']}, invalid {sqll['invalid']}, and unsupported"
        f" {sqll['unsupported']}; sqruff ok {sqruff['ok']}, unparsable"
        f" {sqruff['unparsable']}, and invalid {sqruff['invalid']}. A script of"
        " the check found 0 differences of status or of unparsable count and"
        " bytes against the baseline, and the tool records are equal.",
        "wall time ratio 0.625, CPU time ratio 0.618, 0 slow files, and the"
        " largest ratio of one file is 0.771.",
        f"A new smoke run of the 4 tools ({len(smoke)} files,"
        f" {len(smoke) * len(ALL_TOOLS)} results): exit code 0. `check"
        ' --baseline`: exit code 0, "The stable data of'
        f" {len(smoke) * len(ALL_TOOLS)} results is that of the baseline"
        ' results/S9/baseline.json."',
        "a copy of the smoke report with 1 changed sqll result (unparsable bytes"
        ' 368 to 369) fails `check` with exit code 1 and the message "worse; the'
        ' new result is not the sqlfluff result of the file".',
        f"{len(results)} results, one for each (file, tool) pair of"
        f" {len(BASE['inputs'])} files x {len(ALL_TOOLS)} tools",
        f"{len(timed)} results with a tree, each with the timing stats.",
        f"{len(other)} results with no tree ({len(invalid)} `invalid`, and"
        f" {len(unsupported)} sqll `unsupported` with no samples).",
        "sqll gives the status and the unparsable data of sqlfluff on"
        f" {len(same)} of {len(raw)} untemplated files ({raw_status[report.OK]}"
        f" `ok`, {raw_status[report.UNPARSABLE]} `unparsable`, and"
        f" {raw_status[report.INVALID]} `invalid`), and `unsupported` on the"
        f" {len(unsupported)} Jinja files.",
        "those of the first baseline (492 results, 0 differences).",
        "`corpus/sources.json` and `corpus/select.json` have no commit after"
        " 2026-10-28, so no corpus file changed for sqll.",
        f"is met: {len(MANIFEST.sources)} public GitHub sources, each with a full"
        " commit of 40 digits, a license of the allowlist, the copyright"
        f" holders, and the license files with their sha256 ({len(blobs)}"
        f" license files); {len(sizes)} files, {sum(sizes)} bytes,"
        f" {len({f.dialect for f in MANIFEST.files})} dialects, and"
        f" {sum(s >= LARGE for s in sizes)} files of 0.5 MB or more.",
        "(the report shows parse success and speed for each file, for each tool)"
        " is met for the 4 tools: one result for each file and tool, with the"
        " status, the reason, and the times.",
        f"The {len(unsupported)} Jinja results of sqll are `unsupported` (sqll"
        " fails closed, with no run).",
        'Each stone that this stone needs is approved (STONES.md, "Needs:";'
        ' "History" above).',
        "The approval does not weaken a goal of CONSTITUTION.md or an exit rule.",
        "PROCESS.md: PR #118 (the exit task of sqll) had an independent Reviewer"
        ' result "no blocking finding", CI on its final head `a68dff7` was 73'
        " success and 4 skipped, and it merged on 2026-11-30. PR #114 (the sqll"
        " results) merged on 2026-11-21.",
        "[#38](https://github.com/adamgen/sqll/issues/38) (max RSS) and"
        " [#106](https://github.com/adamgen/sqll/issues/106) (the time limit of"
        ' the `lint` job) are open ("Open items").',
    ):
        assert item in part, item
    assert len(same) == len(raw) == sum(raw_status.values())
    assert sorted(raw_status) == sorted([report.OK, report.UNPARSABLE, report.INVALID])
    assert not any(r["samples"] for r in unsupported)
    for source in MANIFEST.sources.values():
        assert source.repository.startswith("https://github.com/"), source.id
    # Each pair number of the check is that of the baseline.
    for pair in BASE["pairs"]:
        assert (
            f"sqll to {pair['other']}, {pair['files']} files, {pair['bytes']}"
            f" bytes, wall time ratio {pair['wall_ratio']:.3f}, CPU time ratio"
            f" {pair['cpu_ratio']:.3f}, largest ratio of one file"
            f" {_largest(pair['other'], 'wall_s'):.3f}"
        ) in part
        assert pair["slow_files"] == []
        # The speed goal on the `ok` pairs: sqll is faster in total.
        assert pair["wall_ratio"] < 1 and pair["cpu_ratio"] < 1
        # The pair of the CI log and of the new run of the check has the
        # files and the bytes of the baseline.
        assert f"sqll to {pair['other']}, {pair['files']} files, wall time" in part
    sq = next(pair for pair in BASE["pairs"] if pair["other"] == "sqruff")
    assert (
        f"The pair sqll to sqruff of this run: {sq['files']} files,"
        f" {sq['bytes']} bytes, wall time ratio 0.625"
    ) in part
    # The speed goal has its limit: the result is for the `ok` pairs, and
    # the text gives the files where sqll is slower than sqruff.
    limit = _limit("sqruff")
    assert (
        "is served on the corpus with a limit. On the files where both tools of"
        " a pair are `ok` (the pairs above), sqll is faster than sqlfluff on"
        " each file, not slower than sqruff on any file, and faster than sqruff"
        " in total. Limit: the pairs do not compare the speed on the other"
        f" files. On the {limit['files']} files where sqll and sqruff give the"
        " same `unparsable` result, sqll is faster in total, but slower than"
        f" sqruff on {len(limit['slow'])} files (gap 3 below;"
        ' "Limit of the pairs").'
    ) in part
    assert "is met on the corpus" not in part.split("Gaps of the 2 checks")[0]
    assert all(
        _largest(o, k) < 1 for o in ("sqlfluff", "sqruff") for k in ("wall_s", "cpu_s")
    )


def test_the_approval_has_the_gaps_of_the_check():
    """The exact text of the gaps of the 2 independent checks."""
    part = _section("Approval of the sqll results")
    pairs = {pair["other"]: pair for pair in BASE["pairs"]}
    fluff, ruff = _limit("sqlfluff"), _limit("sqruff")
    assert not fluff["slow"]
    assert part.endswith(
        "Gaps of the 2 checks, none blocking. The approval record (this file"
        " and STATUS.md) closes each:"
        " 1. The row of this stone in STATUS.md was out of date: it said that"
        " the sqll results were in work, and it named a next task that was"
        f" merged (PR #{TASK_PRS['T12']}). It now records the approval."
        f" 2. The row of the exit task of sqll (PR #{TASK_PRS['T14']}) in the"
        ' task table said "In review", and the local proof named `2c25cce`,'
        f" but the final head of PR #{TASK_PRS['T14']} is `a68dff7` (a merge of"
        " main that changes only 4 files of another track). That row is now"
        f' "Done (PR #{TASK_PRS["T14"]})", and the row "Local proof on the'
        ' final commit" names both commits and that track.'
        " 3. Second check: the text of the speed goal in the record of the"
        ' first check had no limit. It said that the goal "is met on the'
        ' corpus", but the pairs compare the speed only on the files where both'
        f" tools are `ok` ({pairs['sqlfluff']['files']} files with sqlfluff,"
        f" {pairs['sqruff']['files']} files with sqruff). A script of this"
        " record on the baseline gives the data of the files where the 2 tools"
        " give the same `unparsable` result: sqll is faster than sqlfluff on"
        f" each of {fluff['files']} files (ratio of the totals"
        f" {fluff['wall_ratio']:.3f} in wall time and {fluff['cpu_ratio']:.3f}"
        f" in CPU time). sqll is slower than sqruff on {len(ruff['slow'])} of"
        f" {ruff['files']} files (largest ratio of one file"
        f" {ruff['wall_largest']:.3f} in wall time and"
        f" {ruff['cpu_largest']:.3f} in CPU time), and faster in total (ratio"
        f" of the totals {ruff['wall_ratio']:.3f} in wall time and"
        f" {ruff['cpu_ratio']:.3f} in CPU time). The text of the speed goal"
        " above, the state of this file, and the row of STATUS.md now give the"
        ' limit. The new section "Limit of the pairs" gives the data and the'
        f' {len(ruff["slow"])} files, and "Open items" has the item.'
        " 4. Nit of the first check: the section of the pair results of sqll"
        " gave the largest ratio of one file only in wall time. It now also"
        " gives the CPU time values."
    )
    proof = _proofs()["Local proof on the final commit"]
    assert "`2c25cce`" in proof and "`a68dff7`" in proof
    assert "that changes only 4 files of the S6 track (templater parity:" in proof
    assert (
        "The 2 approval checks ran again on main `335d6e6` and on main"
        ' `21b1268` ("Approval of the sqll results").'
    ) in proof
    # The limit is in each summary of the proof.
    assert "on the `ok` pairs the wall time ratios are" in _index_state()
    assert "Limit: the pairs do not compare the speed" in _state_summary()


def test_the_approval_gives_the_full_goal_of_each_name():
    """AGENTS.md, "Names": each name of a stone or of a goal in the section
    of the approval has its full goal after it, and the section names no
    task. The goals are those of the table of AGENTS.md."""
    table = dict(re.findall(r"(?m)^\| (\S+) \| (.+?) \|$", AGENTS))

    def norm(text: str) -> str:
        # The sentences of a goal can be divided by "." or by ";".
        return re.sub(r"[.;]", ";", text).lower()

    part = _section("Approval of the sqll results")
    # Each name occurs one time, so each occurrence has the goal below.
    assert sorted(re.findall(NAME, part)) == ["G1", "G3", "G4", "S11", "S8", "S9"]
    # The goal of S11 has the name S8, and the text gives the goal of S8
    # after that name.
    s8 = f"S8 ({table['S8']})"
    assert table["S11"].count("S8 supports") == 1
    goals = dict(table, S11=table["S11"].replace("S8 supports", f"{s8} supports"))
    assert norm(S9_GOAL) == norm(f"S9 ({table['S9']})")
    for name in ("S9", "S8", "S11", "G1", "G3", "G4"):
        assert norm(f"{name} ({goals[name]})") in norm(part), name


def _largest(other: str, key: str) -> float:
    """The largest ratio of one file of the pair sqll to other: the median
    time of sqll divided by that of the other tool, on the files where both
    are `ok`."""
    return max(
        BY_KEY[(f, "sqll")]["stats"][key]["median"]
        / BY_KEY[(f, other)]["stats"][key]["median"]
        for f in BASE["inputs"]
        if BY_KEY[(f, "sqll")]["status"] == report.OK
        and BY_KEY[(f, other)]["status"] == report.OK
    )


def test_the_largest_ratio_of_one_file_is_that_of_the_baseline():
    text = _words(STATUS)
    s = {
        o: {k: _largest(o, k) for k in ("wall_s", "cpu_s")}
        for o in ("sqlfluff", "sqruff")
    }
    assert (
        f"The largest ratio of one file is {s['sqlfluff']['wall_s']:.3f} in wall"
        f" time and {s['sqlfluff']['cpu_s']:.3f} in CPU time (sqll to sqlfluff),"
        f" and {s['sqruff']['wall_s']:.3f} in wall time and"
        f" {s['sqruff']['cpu_s']:.3f} in CPU time (sqll to sqruff)."
    ) in text
    assert (
        f"largest ratio of one file {s['sqruff']['wall_s']:.3f} (wall time) and"
        f" {s['sqruff']['cpu_s']:.3f} (CPU time), so no file is slower"
    ) in text
    # The goal of the pairs: no file of a pair is slower.
    assert all(v < 1 for d in s.values() for v in d.values())


def _limit(other: str) -> dict:
    """The speed data of the files that the pairs do not show: the files
    where sqll and the other tool give the same `unparsable` result (the
    status, the count, and the bytes), calculated from the baseline as the
    report calculates a pair. `slow` has each file where the median wall or
    CPU time of sqll is more than that of the other tool."""
    files = [
        f
        for f in BASE["inputs"]
        if BY_KEY[(f, "sqll")]["status"]
        == BY_KEY[(f, other)]["status"]
        == report.UNPARSABLE
        and BY_KEY[(f, "sqll")]["unparsable"] == BY_KEY[(f, other)]["unparsable"]
    ]

    def median(f: str, tool: str, key: str) -> float:
        return BY_KEY[(f, tool)]["stats"][key]["median"]

    data: dict = {
        "files": len(files),
        "bytes": sum(BASE["inputs"][f]["bytes"] for f in files),
        "rows": {},
    }
    slower = {}
    for key, name in (("wall_s", "wall"), ("cpu_s", "cpu")):
        data[f"{name}_sqll"] = sum(median(f, "sqll", key) for f in files)
        data[f"{name}_other"] = sum(median(f, other, key) for f in files)
        data[f"{name}_ratio"] = data[f"{name}_sqll"] / data[f"{name}_other"]
        data[f"{name}_largest"] = max(
            median(f, "sqll", key) / median(f, other, key) for f in files
        )
        slower[name] = {
            f for f in files if median(f, "sqll", key) > median(f, other, key)
        }
    data["slower"] = slower
    data["slow"] = sorted(
        slower["wall"] | slower["cpu"],
        key=lambda f: -median(f, "sqll", "wall_s") / median(f, other, "wall_s"),
    )
    for f in data["slow"]:
        wall = median(f, "sqll", "wall_s"), median(f, other, "wall_s")
        cpu = median(f, "sqll", "cpu_s"), median(f, other, "cpu_s")
        data["rows"][f] = (
            f"| `{f}` | {BASE['inputs'][f]['bytes']} | {wall[0]:.6f} |"
            f" {wall[1]:.6f} | {wall[0] / wall[1]:.3f} | {cpu[0]:.6f} |"
            f" {cpu[1]:.6f} | {cpu[0] / cpu[1]:.3f} |"
        )
    return data


def _subsection(title: str) -> str:
    start = STATUS.index(f"\n### {title}\n")
    end = STATUS.index("\n##", start + 1)
    return STATUS[start:end]


def test_the_limit_of_the_pairs_is_that_of_the_baseline():
    """The record gives the limit of the pairs (gap 3 of the second approval
    check): the pairs compare the speed only on the files where both tools
    are `ok`. Each number of the files with the same `unparsable` result is
    that of the baseline."""
    raw = _subsection("Limit of the pairs")
    text = _words(raw)
    assert text.startswith(
        "### Limit of the pairs The pairs and their lists of slow files compare"
        " the speed only on the files where both tools of a pair are `ok`"
        ' (decision 4 of the decision record, "sqll results").'
    )
    assert (
        "Thus the speed result of the pairs is not a result for the full corpus."
        in text
    )
    fluff, ruff = _limit("sqlfluff"), _limit("sqruff")
    assert (
        f"- sqll to sqlfluff: {fluff['files']} files, {fluff['bytes']} bytes;"
        f" wall time {fluff['wall_sqll']:.3f} s to {fluff['wall_other']:.3f} s,"
        f" ratio {fluff['wall_ratio']:.3f}; CPU time {fluff['cpu_sqll']:.3f} s"
        f" to {fluff['cpu_other']:.3f} s, ratio {fluff['cpu_ratio']:.3f}. sqll"
        " is faster on each file. The largest ratio of one file is"
        f" {fluff['wall_largest']:.3f} in wall time and"
        f" {fluff['cpu_largest']:.3f} in CPU time."
    ) in text
    assert fluff["slow"] == [] and fluff["wall_largest"] < 1
    assert fluff["cpu_largest"] < 1
    wall, cpu = ruff["slower"]["wall"], ruff["slower"]["cpu"]
    assert (
        f"- sqll to sqruff: {ruff['files']} files, {ruff['bytes']} bytes; wall"
        f" time {ruff['wall_sqll']:.3f} s to {ruff['wall_other']:.3f} s, ratio"
        f" {ruff['wall_ratio']:.3f}; CPU time {ruff['cpu_sqll']:.3f} s to"
        f" {ruff['cpu_other']:.3f} s, ratio {ruff['cpu_ratio']:.3f}. sqll is"
        " faster in total, but sqll is slower than sqruff on"
        f" {len(ruff['slow'])} files ({len(wall)} in wall time, {len(cpu)} in"
        f" CPU time, and {len(wall & cpu)} in both), with no noise margin. The"
        f" largest ratio of one file is {ruff['wall_largest']:.3f} in wall time"
        f" and {ruff['cpu_largest']:.3f} in CPU time."
    ) in text
    # The record must not hide the limit: sqll is slower on a file, and
    # faster only on the total.
    assert ruff["slow"] and ruff["wall_largest"] > 1 and ruff["cpu_largest"] > 1
    assert ruff["wall_ratio"] < 1 and ruff["cpu_ratio"] < 1
    # The other files where sqll and the other tool have a tree.
    rest = {}
    for other in ("sqlfluff", "sqruff"):
        timed = [
            f
            for f in BASE["inputs"]
            if BY_KEY[(f, "sqll")]["status"] in report.TIMED_STATUSES
            and BY_KEY[(f, other)]["status"] in report.TIMED_STATUSES
        ]
        status = [
            f
            for f in timed
            if BY_KEY[(f, "sqll")]["status"] != BY_KEY[(f, other)]["status"]
        ]
        pair = next(p for p in BASE["pairs"] if p["other"] == other)
        data = sum(
            BY_KEY[(f, "sqll")]["unparsable"] != BY_KEY[(f, other)]["unparsable"]
            for f in timed
            if f not in status
        )
        assert len(timed) == pair["files"] + _limit(other)["files"] + len(status) + data
        rest[other] = (len(status), data)
    assert rest["sqlfluff"] == (0, 0)
    assert (
        "- The other files where sqll and sqruff have a tree:"
        f" {sum(rest['sqruff'])} files with different results"
        f" ({rest['sqruff'][0]} with another status, and {rest['sqruff'][1]}"
        " with other unparsable data). Decision 4 does not compare the speed"
        " on these files. sqll and sqlfluff have no such file."
    ) in text
    # The table has one exact row for each slower file, in the order of the
    # wall time ratio, and no other row.
    assert f"The {len(ruff['slow'])} files of the same `unparsable` result" in text
    rows = [x for x in raw.splitlines() if x.startswith("| `")]
    assert rows == [ruff["rows"][f] for f in ruff["slow"]]
    assert (
        "| File | Bytes | Wall time of sqll (s) | Wall time of sqruff (s) |"
        " Wall time ratio | CPU time of sqll (s) | CPU time of sqruff (s) |"
        " CPU time ratio |\n|---|---|---|---|---|---|---|---|\n" + rows[0]
    ) in raw
    assert f"These {len(ruff['slow'])} files have no reason and no issue." in text
    assert (
        'Thus this limit is not a gap of the exit. It stays open ("Open items").'
        in (text)
    )
    # AGENTS.md, "Names": the subsection names no stone, goal, or task.
    assert re.findall(NAME, raw) == []


def test_the_open_items_have_the_limit_of_the_pairs():
    text = _words(_subsection("Open items"))
    ruff = _limit("sqruff")
    assert (
        "- The speed on the files that are not in a pair: sqll is slower than"
        f" sqruff on {len(ruff['slow'])} of the {ruff['files']} files where the"
        ' 2 tools give the same `unparsable` result ("Limit of the pairs"). The'
        " pairs do not show these files. No issue is open for them."
    ) in text


def test_each_exit_criterion_has_a_proof():
    proofs = _proofs()
    criteria = [
        "STONES.md S9: collect large, complex SQL files from public sources",
        "STONES.md S9: record source and license; G4.3: source, version, "
        "and license of external test data",
        "G4.2: large, complex SQL files from public sources",
        "STONES.md S9 exit: the report shows parse success and speed for "
        "each file, for each tool",
        "The report runs in CI on main",
        "Local proof on the final commit",
    ]
    assert list(proofs) == criteria
    for name, proof in proofs.items():
        assert len(proof) > 40, name
        assert not re.search(
            r"\b(TODO|TBD|RUNID|MAINHEAD|JOBCOUNTS|VERIFYPROOF)\b", proof
        )
    ci = proofs["The report runs in CI on main"]
    assert re.search(r"CI run \[?\d{11}", ci)
    assert re.search(r"`[0-9a-f]{7,40}`", ci)
    assert "--baseline results/S9/baseline.json --full" in ci
    assert "scripts/verify --quick" in proofs["Local proof on the final commit"]
    assert "PR #PRNUM" not in STATUS


def test_the_corpus_proof_has_the_numbers_of_the_manifest():
    proof = _proofs()[
        "STONES.md S9: collect large, complex SQL files from public sources"
    ]
    sizes = [f.bytes for f in MANIFEST.files]
    kinds = Counter(f.templater for f in MANIFEST.files)
    dialects = {f.dialect for f in MANIFEST.files}
    assert (
        f"{len(sizes)} files ({kinds[RAW]} raw, {kinds[JINJA]} Jinja) of "
        f"{len(MANIFEST.sources)} public git sources"
    ) in proof
    assert f"{len(dialects)} dialects" in proof
    assert f"{min(sizes)} to {max(sizes)} bytes, {sum(sizes)} bytes in total" in proof
    large = _proofs()["G4.2: large, complex SQL files from public sources"]
    assert f"{sum(s >= LARGE for s in sizes)} files have 0.5 MB or more" in large


def test_the_license_proof_has_the_numbers_of_the_manifest():
    proof = _proofs()[
        "STONES.md S9: record source and license; G4.3: source, version, "
        "and license of external test data"
    ]
    blobs = {(s.id, b.path) for s in MANIFEST.sources.values() for b in s.license_files}
    n = len(MANIFEST.files)
    assert f"{len(MANIFEST.sources)} sources, {n} files" in proof
    assert f"{n + len(blobs)} files ({n} SQL and {len(blobs)} license files)" in proof
    for source in MANIFEST.sources.values():
        assert re.fullmatch(r"[0-9a-f]{40}", source.commit)
        assert source.license and source.copyright and source.license_files


def test_the_report_proof_has_the_numbers_of_the_baseline():
    proof = _proofs()[
        "STONES.md S9 exit: the report shows parse success and speed for "
        "each file, for each tool"
    ]
    results = BASE["results"]
    timed = [r for r in results if r["status"] in report.TIMED_STATUSES]
    other = [r for r in results if r["status"] not in report.TIMED_STATUSES]
    invalid = [r for r in other if r["status"] == report.INVALID]
    unsupported = [r for r in other if r["status"] == report.UNSUPPORTED]
    assert sorted(BASE["tools"]) == ALL_TOOLS
    assert (
        f"{len(results)} results = {len(BASE['inputs'])} files x {len(ALL_TOOLS)} tools"
    ) in proof
    assert f"{len(timed)} results have a tree and the timing stats" in proof
    assert f"The other {len(other)}: {len(invalid)} are `invalid`" in proof
    assert f"{len(unsupported)} are `unsupported`" in proof
    assert len(invalid) + len(unsupported) == len(other)
    # Only sqll fails closed, and only on the Jinja files (decision 2).
    jinja = {f.id for f in MANIFEST.files if f.templater == JINJA}
    assert {(r["tool"], r["file"]) for r in unsupported} == {("sqll", f) for f in jinja}
    for r in unsupported:
        assert not r["samples"] and r["reason"], r["file"]
    other = invalid
    for r in timed:
        assert r["stats"]["wall_s"]["median"] > 0 and r["bytes_per_s"] > 0
    for r in other:
        assert r["samples"] and r["samples"][0]["wall_s"] > 0, r["file"]


def test_the_s3_input_has_the_numbers_of_the_baseline():
    text = _section("Input for S3")
    files = list(BASE["inputs"])

    def outcome(f, t):
        r = BY_KEY[(f, t)]
        return r["status"], r["unparsable"]

    assert all(outcome(f, "sqlfluff") == outcome(f, "sqlfluff-rs") for f in files)
    other_status = [
        f
        for f in files
        if BY_KEY[(f, "sqlfluff")]["status"] != BY_KEY[(f, "sqruff")]["status"]
    ]
    other_counts = [
        f
        for f in files
        if f not in other_status and outcome(f, "sqlfluff") != outcome(f, "sqruff")
    ]
    ok_unparsable = [
        f
        for f in files
        if BY_KEY[(f, "sqlfluff")]["status"] == report.OK
        and BY_KEY[(f, "sqruff")]["status"] == report.UNPARSABLE
    ]
    assert f"sqruff gives another status on {len(other_status)} files" in text
    assert f"On {len(other_counts)} other files, all 3 tools give unparsable" in text
    assert f"sqlfluff gives `ok` on {len(ok_unparsable)} files" in text
    groups = Counter()
    for f in ok_unparsable:
        name = f.rsplit("/", 1)[1]
        if f.startswith("sql-server-maintenance-solution/"):
            groups["maintenance"] += 1
        elif name.startswith("instnwnd"):
            groups["instnwnd"] += 1
        else:
            assert f"`{name}`" in text, name
    assert f"the {groups['instnwnd']} `instnwnd` files" in text
    assert f"{groups['maintenance']} `sql-server-maintenance-solution` files" in text
    compared = BASE["compared"]
    assert (
        f"{compared['files']} files where each tool is `ok` ({compared['bytes']} bytes)"
        in text
    )
    for tool in TOOLS[1:]:
        assert f"{compared['results'][tool]['wall_ratio']:.3f}" in text
    for tool in TOOLS:
        top = max(
            (r for r in BASE["results"] if r["tool"] == tool),
            key=lambda r: r["max_rss_kib"],
        )
        assert f"{top['max_rss_kib'] // 1024} MiB" in text
        assert top["file"].endswith("/Chinook_PostgreSql.sql")


def _ok_files() -> list[str]:
    return [
        f
        for f in BASE["inputs"]
        if all(BY_KEY[(f, t)]["status"] == report.OK for t in TOOLS)
    ]


def test_the_s3_input_has_the_details_of_the_baseline():
    text = _section("Input for S3")
    files = list(BASE["inputs"])
    ok_unparsable = [
        f
        for f in files
        if BY_KEY[(f, "sqlfluff")]["status"] == report.OK
        and BY_KEY[(f, "sqruff")]["status"] == report.UNPARSABLE
    ]
    dialects = Counter(BASE["inputs"][f]["dialect"] for f in ok_unparsable)
    assert f"{len(ok_unparsable)} files: {dialects['tsql']} tsql (" in text
    panics = [
        r["file"]
        for r in BASE["results"]
        if r["tool"] == "sqruff" and "panic" in (r["reason"] or "")
    ]
    assert len(panics) == 1
    assert f"sqruff panics on `{panics[0].rsplit('/', 1)[1]}`" in text

    ok = sorted(_ok_files(), key=lambda f: -BASE["inputs"][f]["bytes"])
    chinook = [f for f in ok if f.startswith("chinook-database/")]
    assert ok[: len(chinook)] == chinook
    sizes = [BASE["inputs"][f]["bytes"] / 1e6 for f in chinook]
    assert (
        f"Largest such files: {len(chinook)} Chinook files of "
        f"{min(sizes):.2f} to {max(sizes):.2f} MB" in text
    )
    pg = "chinook-database/ChinookDatabase/DataSources/Chinook_PostgreSql.sql"
    walls = [f"{BY_KEY[(pg, t)]['stats']['wall_s']['median']:.3f} s" for t in TOOLS]
    assert f"`Chinook_PostgreSql.sql`: {walls[0]}, {walls[1]}, and {walls[2]}" in text


def _no_tree() -> list[dict]:
    """The results of the 3 tools of the T8 decision that stop at
    max_parse_depth: the record gives the tool message of each ("S9
    results"). test_s9_baseline.py checks the sqll results."""
    return [
        r
        for r in BASE["results"]
        if r["tool"] in TOOLS
        and r["status"] == report.INVALID
        and "no parse tree" in (r["reason"] or "")
    ]


def test_the_max_parse_depth_results_are_those_of_the_baseline():
    no_tree = _no_tree()
    files = sorted({r["file"] for r in no_tree})
    decision = _words(DECISION)
    t8 = decision[decision.index("T8 decision:") :]
    t8 = t8[: t8.index("## ")]
    assert f"The {len(no_tree)} `invalid` results that stop at `max_parse_depth`" in t8
    text = _section("Input for S3")
    assert (
        f"`max_parse_depth` stops {len(no_tree)} results with no tree on "
        f"{len(files)} files" in text
    )
    for f in files:
        name = f.rsplit("/", 1)[1]
        assert f"`{name}`" in t8 and f"`{name}`" in text, name
        tools = {r["tool"] for r in no_tree if r["file"] == f}
        assert {"sqlfluff", "sqlfluff-rs"} <= tools, f
        if tools == set(TOOLS):
            assert f"No tool gives a tree on `{name}`" in text
            assert f"all 3 tools on `{name}`" in t8
        else:
            assert BY_KEY[(f, "sqruff")]["status"] in report.TIMED_STATUSES


def test_the_t8_decision_keeps_max_parse_depth():
    """No tool setting of the baseline changes max_parse_depth, so each tool
    uses the default (600) of the pinned sqlfluff, as the record says."""
    assert "T8 decision: S9 keeps `max_parse_depth = 600`" in _words(DECISION)
    assert "S9 keeps `max_parse_depth = 600`" in _words(STATUS)
    for tool in ALL_TOOLS:
        assert "max_parse_depth" not in repr(BASE["tools"][tool]["settings"])
