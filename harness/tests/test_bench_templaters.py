"""The templater benchmarks (harness/bench.md, "Templater benchmarks"; T10
(goal of the task: each templater benchmark measures sqlfluff, sqruff, and
sqll on the same input; sqll is faster than sqlfluff on each and not slower
than sqruff on any, and a slower benchmark has its reason) of S6 (templater
parity: sqll passes 100% of the placeholder and Python format-string
templater fixtures that do not need a Python runtime)): the inputs, the
settings of each tool, the baseline, and the G3 check."""

import ast
import configparser
import copy
import hashlib
import json
import subprocess
import tomllib
from collections import Counter
from pathlib import Path

import pytest
from conftest import needs_sqlfluff
from test_sqll_bench import fake_sqll

from sqll_harness import cli
from sqll_harness.bench import baseline, definitions, gate, inputs, registry, report
from sqll_harness.bench import run as bench_run
from sqll_harness.bench import templaters as tpl
from sqll_harness.bench.adapter import INPUT_FILE, Context, check_tree
from sqll_harness.bench.timer import (
    ERROR,
    PROFILES,
    TIMED,
    UNSUPPORTED,
    VALID,
    WARMUP,
    Sample,
    sample_stats,
)
from sqll_harness.paths import REPO_ROOT, SQLFLUFF_ROOT, sqlfluff_ref

DEFS = definitions.load()
GROUPS = tpl.groups()
TEMPLATED = DEFS["templated"]
RECORDS = definitions.input_records(DEFS)
BENCHMARKS = DEFS["templater_benchmarks"]
TOOLS = ["sqlfluff", "sqlfluff-rs", "sqll", "sqruff"]
SMOKE = PROFILES["smoke"]
PLACEHOLDER_PY = SQLFLUFF_ROOT / "src/sqlfluff/core/templaters/placeholder.py"


@pytest.fixture(scope="module")
def pinned():
    return inputs.build(SQLFLUFF_ROOT)


# The groups and the definitions.


def _known_styles() -> dict[str, str]:
    """The KNOWN_STYLES regexes of the pinned sqlfluff, read with ast."""
    tree = ast.parse(PLACEHOLDER_PY.read_text(encoding="utf8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "KNOWN_STYLES":
            return {
                k.value: v.args[0].value
                for k, v in zip(node.value.keys, node.value.values, strict=True)
            }
    raise AssertionError("no KNOWN_STYLES")


def test_the_styles_are_those_of_the_pinned_sqlfluff():
    known = _known_styles()
    assert list(tpl.STYLES) == list(known)
    for style, pattern in tpl.STYLES.items():
        # The "re" module needs a named back reference; sqlfluff uses "\1".
        assert pattern == known[style].replace(r"\1", "(?P=quotation)"), style
    assert set(tpl.FORMS) == set(tpl.STYLES)


def test_sqruff_has_each_style(tmp_path):
    """Each param_style of the pinned sqlfluff is a style of the pinned
    sqruff: its placeholder templater replaces a placeholder of the style."""
    adapter = registry.get("sqruff")
    for style in tpl.STYLES:
        form, key = tpl.FORMS[style]
        settings = {
            "core": {"templater": "placeholder"},
            "templater": {
                "placeholder": {"param_style": style, key.format(i=1): "4242"}
            },
        }
        folder = tmp_path / style
        config = adapter.write_config(adapter.config("tsql", settings), folder)
        (folder / INPUT_FILE).write_text(f"SELECT {form.format(i=1)}\n")
        proc = subprocess.run(
            adapter.argv("parse", config, INPUT_FILE),
            cwd=folder,
            capture_output=True,
            env=adapter.env(),
            check=False,
            timeout=60,
        )
        assert proc.returncode == 0, (style, proc.stderr)
        assert "".join(_leaves(adapter.read_tree(proc.stdout, INPUT_FILE))) == (
            "SELECT 4242\n"
        ), style


def _leaves(record):
    from sqll_harness.bench.adapter import leaves

    return list(leaves(record))


def test_the_definitions_have_13_groups_of_9_benchmarks():
    assert GROUPS == sorted(
        [f"tsql+placeholder-{s}" for s in tpl.STYLES] + ["tsql+python"]
    )
    assert len(GROUPS) == 13
    assert sorted({b["dialect"] for b in BENCHMARKS}) == GROUPS
    for group in GROUPS:
        mine = [b["id"] for b in BENCHMARKS if b["dialect"] == group]
        assert mine == [
            f"{c}/{group}/{s}"
            for c in ("parse", "lint", "fix")
            for s in ("small", "medium", "large")
        ]
    assert sorted(TEMPLATED) == sorted({b["input"] for b in BENCHMARKS})
    for name, entry in TEMPLATED.items():
        assert entry["base"] == "tsql/" + name.split("/")[1]
        assert entry["params"] > 0


def test_the_templater_inputs_are_not_in_the_inputs_of_the_dialects():
    """A reader of "inputs" gets the 85 inputs of the dialect benchmarks
    only (the tree checks of the build job count its 84 parse inputs);
    input_records() gives the record of each input."""
    assert len(DEFS["inputs"]) == 85 and len(TEMPLATED) == 39
    assert not set(DEFS["inputs"]) & set(TEMPLATED)
    parse = [n for n in DEFS["inputs"] if n.split("/")[-1] in inputs.SIZES]
    assert len(parse) == 84 and not any(tpl.is_group(n.split("/")[0]) for n in parse)
    assert list(RECORDS) == [*DEFS["inputs"], *TEMPLATED]
    for name, entry in DEFS["inputs"].items():
        assert RECORDS[name] == entry
    for name, entry in TEMPLATED.items():
        assert list(entry) == [*report.INPUT, "base", "params", "settings_sha256"]
        assert RECORDS[name] == {k: entry[k] for k in report.INPUT}
    both = {**DEFS, "templated": {"tsql/small": TEMPLATED["tsql+python/small"]}}
    with pytest.raises(ValueError, match="in inputs and in templated"):
        definitions.input_records(both)


def test_each_input_has_its_source_version_and_license(pinned):
    """The definitions give the source, the version, and the license of the
    fixtures that each input is made from. They are those of the pinned
    sqlfluff (the submodule) and of THIRD_PARTY.md."""
    source = DEFS["source"]
    assert source == {
        "project": "sqlfluff",
        "url": "https://github.com/sqlfluff/sqlfluff",
        "version": "4.4.0",
        "license": "MIT",
        "fixtures": "test/fixtures/dialects",
    }
    commit = "0348222a3bcdb0226563f7349c5a39beb0641955"
    assert DEFS["sqlfluff_ref"] == commit == sqlfluff_ref(SQLFLUFF_ROOT)
    project = tomllib.loads((SQLFLUFF_ROOT / "pyproject.toml").read_text("utf8"))
    assert project["project"]["version"] == source["version"]
    assert project["project"]["license"] == {"file": "LICENSE.md"}
    assert (SQLFLUFF_ROOT / "LICENSE.md").read_text("utf8").startswith("MIT License")
    third_party = (REPO_ROOT / "THIRD_PARTY.md").read_text("utf8")
    record = third_party.split("## sqlfluff\n", 1)[1].split("\n## ", 1)[0]
    assert f"- Source: {source['url']}\n" in record
    assert f"tag `{source['version']}`, commit `{commit}`" in record
    assert "- License: MIT." in record
    assert "templater\n  benchmarks" in record and "`0348222a`" in record
    # Each templater input is made from fixture files of the base dialect
    # in the fixture folder of the source.
    fixtures = SQLFLUFF_ROOT / source["fixtures"]
    for name in TEMPLATED:
        files = pinned.inputs[name].files
        assert files and files == pinned.inputs[TEMPLATED[name]["base"]].files
        for file in set(files):
            assert file.startswith("tsql/") and (fixtures / file).is_file()
            assert (fixtures / file).with_suffix(".yml").is_file()


def test_the_build_does_not_change_the_submodule(pinned):
    """No fixture file changes: the builder reads the fixtures in place."""
    proc = subprocess.run(
        [REPO_ROOT / "scripts" / "check-submodule"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_each_templater_input_has_a_sqlfluff_reference():
    ref = DEFS["reference"]["inputs"]
    for name in TEMPLATED:
        assert ref[name]["sha256"] == RECORDS[name]["sha256"]
    assert definitions.check_reference(DEFS) == []


# The inputs.


def test_each_templater_input_gives_its_base_input(pinned):
    """The templated text of each input is the S2 input of tsql, byte for
    byte, and the parameter counts and settings are those of the
    definitions."""
    assert sorted(pinned.templated) == sorted(TEMPLATED)
    for name, t in pinned.templated.items():
        base = pinned.inputs[t.base]
        _, variant = tpl.split(name.split("/")[0])
        section = t.settings["templater"]
        if variant == tpl.PYTHON:
            params = section["python"]["context"]
        else:
            params = dict(section["placeholder"])
            assert params.pop("param_style") == variant.split("-", 1)[1]
        assert len(params) == t.params == TEMPLATED[name]["params"]
        source = t.data.decode("utf8")
        assert tpl.render(variant, source, params).encode("utf8") == base.data
        assert source != base.data.decode("utf8")
        assert t.settings_sha256 == TEMPLATED[name]["settings_sha256"]
        assert t.settings["core"] == {"templater": tpl.templater_of(variant)}
    counts = {n: t.params for n, t in pinned.templated.items()}
    assert {n.split("/")[1]: c for n, c in counts.items()} == {
        "small": 10,
        "medium": 36,
        "large": 99,
    }


def test_the_python_text_is_that_of_str_format(pinned):
    """The python templater of sqlfluff renders with str.format and the
    context values of ast.literal_eval."""
    t = pinned.templated["tsql+python/large"]
    context = {
        k: tpl.eval_value(v)
        for k, v in t.settings["templater"]["python"]["context"].items()
    }
    text = t.data.decode("utf8").format(**context)
    assert text.encode("utf8") == pinned.inputs["tsql/large"].data


@pytest.mark.parametrize(
    "data, leaves, found",
    [
        (
            "SELECT 1, 'ab c' FROM t;",
            [("numeric_literal", "1"), ("quoted_literal", "'ab c'")],
            [(7, "1", "numeric"), (10, "'ab c'", "quoted")],
        ),
        ("SELECT 10", [("integer_literal", "10")], [(7, "10", "numeric")]),
        # Only literal leaves.
        ("SELECT 1", [("naked_identifier", "1")], []),
        # A literal next to a word character, a brace, or a colon stays.
        ("SELECT x.1", [("numeric_literal", "1")], []),
        ("SELECT {1}", [("numeric_literal", "1")], []),
        ("SELECT a:1", [("numeric_literal", "1")], []),
        # The value must be the same after ast.literal_eval and in INI files.
        ("SELECT 1.50", [("numeric_literal", "1.50")], []),
        ("SELECT 'a#b'", [("quoted_literal", "'a#b'")], []),
        ("SELECT 'a '", [("quoted_literal", "'a '")], []),
        ("SELECT '1_0'", [("quoted_literal", "'1_0'")], []),
        ("SELECT 007", [("numeric_literal", "007")], [(7, "007", "numeric")]),
    ],
)
def test_the_literal_rules(data, leaves, found):
    tree = ("file", (("keyword", "SELECT"), *leaves))
    got = tpl.literals(data, tree)
    assert [(lit.start, lit.text, lit.kind) for lit in got] == found


def test_a_text_that_a_style_finds_stops_the_build():
    text = "SELECT a ? b, 1;\n"
    found = [tpl.Literal(14, "1", "numeric")]
    with pytest.raises(tpl.TemplaterBuildError, match="question_mark regex finds"):
        tpl.make("tsql+placeholder-question_mark", "tsql/small", text, found)
    # Another style does not find it.
    t = tpl.make("tsql+placeholder-colon", "tsql/small", text, found)
    assert t.data == b"SELECT a ? b, :p1;\n"


def test_the_python_input_escapes_the_braces():
    text = "SELECT '{a}', 7;\n"
    t = tpl.make("tsql+python", "tsql/small", text, [tpl.Literal(14, "7", "numeric")])
    assert t.data == b"SELECT '{{a}}', {p1};\n"


# Each tool gets the same input and settings.


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    folder = tmp_path_factory.mktemp("inputs")
    built = inputs.build(SQLFLUFF_ROOT)
    inputs.write(built, folder)
    return Context(DEFS, folder, tmp_path_factory.mktemp("work"))


def _read_back(tool: str, path: Path) -> dict:
    """Return the settings of a config file in the sqlfluff structure:
    core.dialect, core.templater, and the templater section."""
    if tool == "sqruff":
        ini = configparser.ConfigParser(interpolation=None, delimiters=("=",))
        ini.optionxform = str
        ini.read_string(path.read_text(encoding="utf8"))
        core = dict(ini["sqruff"])
        section = {}
        for name in ini.sections():
            if name.startswith("sqruff:templater:"):
                parts = name.split(":")[2:]
                node = section
                for p in parts[:-1]:
                    node = node.setdefault(p, {})
                node[parts[-1]] = dict(ini[name])
    else:
        data = tomllib.loads(path.read_text(encoding="utf8"))["tool"]["sqlfluff"]
        core = data["core"]
        section = data["templater"]
    return {
        "dialect": core["dialect"],
        "templater": core["templater"],
        "section": section,
    }


@pytest.mark.parametrize("tool", TOOLS)
def test_each_tool_gets_the_same_input_and_settings(tool, ctx, tmp_path, monkeypatch):
    adapter = registry.get(tool)
    monkeypatch.setattr(adapter, "unsupported_command", lambda c, s: None)
    monkeypatch.setattr(adapter, "unsupported", lambda s: None)
    for b in BENCHMARKS:
        dialect, settings = ctx.settings_of(b)
        assert dialect == "tsql"
        bj = adapter.job(b, ctx, tmp_path / tool / b["id"])
        assert bj.job is not None, (b["id"], bj.reason)
        run_folder = tmp_path / tool / "run" / b["id"]
        run_folder.mkdir(parents=True)
        bj.job.prepare(run_folder)
        data = (run_folder / INPUT_FILE).read_bytes()
        assert hashlib.sha256(data).hexdigest() == RECORDS[b["input"]]["sha256"]
        config = next((tmp_path / tool / b["id"] / "config").iterdir())
        got = _read_back(tool, config)
        want = {
            "dialect": "tsql",
            "templater": settings["core"]["templater"],
            "section": settings["templater"],
        }
        assert got == want, b["id"]


# The templater of the pinned sqlfluff, with the config file that the
# sqlfluff adapter writes for a benchmark: print the sha256 of the templated
# text of each input.
_RENDER = """
import hashlib, json, sys
from sqlfluff.core import FluffConfig, Linter

out = {}
for name, config_file, sql in json.load(sys.stdin):
    config = FluffConfig.from_root(
        extra_config_path=config_file, ignore_local_config=True
    )
    with open(sql, encoding="utf8", newline="") as f:
        source = f.read()
    rendered = Linter(config=config).render_string(source, sql, config, "utf8")
    out[name] = {
        "templater": config.get("templater"),
        "sha256": [
            hashlib.sha256(v.templated_str.encode("utf8")).hexdigest()
            for v in rendered.templated_variants
        ],
        "errors": [str(e) for e in rendered.templater_violations],
    }
print(json.dumps(out))
"""


@needs_sqlfluff
def test_the_pinned_sqlfluff_gives_the_base_input_as_the_templated_text(ctx, tmp_path):
    """The proof with the tool, not with the copy of its replacement: the
    templater of the pinned sqlfluff, with the config file of a benchmark,
    gives the input of the base dialect, byte for byte."""
    adapter = registry.get("sqlfluff")
    jobs = []
    for name in TEMPLATED:
        b = next(x for x in BENCHMARKS if x["input"] == name)
        config = adapter.write_config(
            adapter.config(*ctx.settings_of(b)), tmp_path / name / "config"
        )
        sql = tmp_path / name / INPUT_FILE
        sql.write_bytes(ctx.input_data(name))
        jobs.append([name, str(config), str(sql)])
    proc = subprocess.run(
        [str(adapter.s1.venv / "bin" / "python"), "-I", "-c", _RENDER],
        input=json.dumps(jobs),
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=adapter.env(),
        check=False,
        timeout=600,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    got = json.loads(proc.stdout)
    assert sorted(got) == sorted(TEMPLATED)
    for name, entry in TEMPLATED.items():
        _, variant = tpl.split(name.split("/")[0])
        assert got[name] == {
            "templater": tpl.templater_of(variant),
            "sha256": [RECORDS[entry["base"]]["sha256"]],
            "errors": [],
        }, name
        assert entry["sha256"] != RECORDS[entry["base"]]["sha256"]


def test_a_changed_settings_file_gives_an_error(ctx, tmp_path):
    folder = tmp_path / "inputs"
    built = inputs.build(SQLFLUFF_ROOT)
    inputs.write(built, folder)
    name = "tsql+placeholder-colon/small"
    path = folder / inputs.settings_file(name)
    settings = json.loads(path.read_text())
    settings["templater"]["placeholder"]["p1"] = "0"
    path.write_text(json.dumps(settings))
    mine = Context(DEFS, folder, tmp_path / "work")
    b = next(x for x in BENCHMARKS if x["input"] == name)
    bj = registry.get("sqlfluff").job(b, mine)
    assert bj.job is None and bj.status == ERROR
    assert "is not the templater settings of the definitions" in bj.reason


def test_the_parse_check_compares_the_tree_with_the_templated_text(ctx):
    adapter = registry.get("sqlfluff")
    name = "tsql+placeholder-colon/small"
    source = ctx.input_data(name)
    templated = ctx.input_data("tsql/small")
    assert ctx.templated_text(name, source) == templated
    assert ctx.templated_text("tsql/small", templated) == templated

    def tree(text: bytes) -> bytes:
        record = {"file": [{"raw": text.decode("utf8")}]}
        return json.dumps([{"filepath": INPUT_FILE, "segments": record}]).encode()

    assert check_tree(adapter, tree(templated), templated) is None
    assert "is not the input text" in check_tree(adapter, tree(source), templated)


# sqll: unsupported now; compared when it has the templater.


def test_sqll_runs_a_templater_benchmark_when_it_has_the_templater(
    ctx, tmp_path, monkeypatch
):
    binary, log = fake_sqll(tmp_path, templaters=("raw", "placeholder", "python"))
    monkeypatch.setenv("SQLL_BIN", str(binary))
    tool = registry.get("sqll")
    found = Counter()
    for b in BENCHMARKS:
        m = tool.job(b, ctx).measure(SMOKE)
        found[(b["command"], m.status)] += 1
        if b["command"] == "parse":
            assert m.status == VALID, (b["id"], m.reason)
        else:
            # The settings select all rules; the fake has 2 of them.
            assert m.reason.startswith("unsupported: rule "), m.reason
    assert found == {
        ("parse", VALID): 39,
        ("lint", UNSUPPORTED): 39,
        ("fix", UNSUPPORTED): 39,
    }


# The recorded baseline of the templater benchmarks.

BASE = report.load(baseline.TEMPLATER_BASELINE)
S2 = report.load(baseline.BASELINE)


def test_the_templater_baseline_is_a_full_run_of_all_tools():
    assert baseline.recorded(BASE, DEFS) == []
    assert BASE["profile"] == "full" and BASE["harness"]["clean"] is True
    assert BASE["scope"]["dialects"] == GROUPS
    assert BASE["scope"]["tools"] == TOOLS
    keys = Counter((r["id"], r["tool"]) for r in BASE["results"])
    assert set(keys) == {(b["id"], t) for b in BENCHMARKS for t in TOOLS}
    assert set(keys.values()) == {1}
    assert sorted(BASE["inputs"]) == sorted(TEMPLATED)


def test_the_two_baselines_combine_with_no_error():
    merged, errors = baseline.combine([("s2", S2), ("s6", BASE)])
    assert errors == []
    assert len(merged["results"]) == (280 + 117) * 4
    assert baseline.drift(BASE, merged) == []
    assert baseline.drift(S2, merged) == []


def test_the_baseline_statuses():
    """sqll is unsupported on each templater benchmark, with the reason of
    sqll and the S6 tasks that remove it, and with no run and no time."""
    mine = [r for r in BASE["results"] if r["tool"] == "sqll"]
    assert len(mine) == 117
    for r in mine:
        name = tpl.templater_of(tpl.split(r["dialect"])[1])
        tasks = tpl.sqll_tasks(name, r["command"])
        assert r["status"] == UNSUPPORTED
        assert r["reason"] == (
            f"unsupported: templater {name} ({tasks}): setting core:templater = "
            f"'{name}'. sqll has only the raw templater, and the jinja templater "
            "for a file with no Jinja tag (S6, S11)"
        ), r["reason"]
        assert sum(r["runs"].values()) == 0 and r["samples"] == []
        assert r["stats"] is None
        assert r["ratio"] is None and r["work"] is None
    sqlfluff = {r["status"] for r in BASE["results"] if r["tool"] == "sqlfluff"}
    assert sqlfluff == {VALID}


REPORT_KEYS = (
    "sqlfluff_ref",
    "profile",
    "machine",
    "harness",
    "timer",
    "scope",
    "tools",
    "inputs",
    "results",
)


def _rebuild(rep: dict, **changes) -> dict:
    """Return the report of the data of rep with these changes: the ratios,
    the totals, and the pairs are those of the new data."""
    return report.build(**{**{k: rep[k] for k in REPORT_KEYS}, **changes})


def test_a_part_of_the_templater_baseline_is_not_a_baseline():
    # A run of 12 of the 13 groups, with no schema error.
    group = GROUPS[-1]
    scope = {**BASE["scope"], "dialects": GROUPS[:-1]}
    part = _rebuild(
        BASE,
        scope=scope,
        inputs={n: e for n, e in BASE["inputs"].items() if n.split("/")[0] != group},
        results=[r for r in BASE["results"] if r["dialect"] != group],
    )
    assert report.check(part) == []
    errors = baseline.recorded(part, DEFS)
    assert "the scope is not all tools" in errors[0]
    assert errors[1:] == [
        f"{tool}: the benchmark ids are not those of the definitions" for tool in TOOLS
    ]
    # A run with no result of 1 benchmark of 1 tool.
    part = _rebuild(BASE, results=BASE["results"][:-1])
    assert report.check(part) == []
    errors = baseline.recorded(part, DEFS)
    assert any("sqruff: no result for 1" in e for e in errors)
    # A smoke run, and a run in a worktree with changes.
    errors = baseline.recorded(_smoke(), DEFS)
    assert "profile smoke, not full" in errors
    dirty = _rebuild(BASE, harness={**BASE["harness"], "clean": False})
    assert baseline.recorded(dirty, DEFS) == ["the harness worktree had changes"]


def test_combine_refuses_a_group_in_two_baselines_and_other_tool_records():
    _, errors = baseline.combine([("a", BASE), ("b", BASE)])
    assert any("is also in a" in e for e in errors)
    other = copy.deepcopy(S2)
    other["tools"]["sqruff"]["version"] = "0.0.1"
    _, errors = baseline.combine([("s2", other), ("s6", BASE)])
    assert errors == ["s6: the tool versions or settings are not those of s2"]


def _write(tmp_path: Path, rep: dict, name: str) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(rep))
    return path


def test_check_with_both_baselines(tmp_path, capsys):
    path = _write(tmp_path, BASE, "bench.json")
    args = ["bench", "check", str(path)]
    both = [
        "--baseline",
        str(baseline.BASELINE),
        "--baseline",
        str(baseline.TEMPLATER_BASELINE),
    ]
    assert cli.main([*args, *both]) == 0
    assert "is that of the baseline" in capsys.readouterr().out
    # Only the S2 baseline: the templater results are not in it.
    assert cli.main([*args, "--baseline", str(baseline.BASELINE)]) == 1
    assert "no result in the baseline" in capsys.readouterr().out
    # --full: the report must have each result of each baseline.
    assert cli.main([*args, *both, "--full"]) == 1
    assert "no result for 1120 results of the baseline" in capsys.readouterr().out


def _full_run() -> dict:
    """The report of a full run of each dialect and templater group, as the
    bench-merge job of CI gives it: the results and inputs of the 2
    baselines."""
    return report.build(
        sqlfluff_ref=BASE["sqlfluff_ref"],
        profile="full",
        machine=BASE["machine"],
        harness=BASE["harness"],
        timer=BASE["timer"],
        scope=report.scope(
            TOOLS,
            definitions.groups(DEFS),
            report.ALL_COMMANDS,
            tuple(inputs.SIZES),
            None,
        ),
        tools=BASE["tools"],
        inputs={**S2["inputs"], **BASE["inputs"]},
        results=[*S2["results"], *BASE["results"]],
    )


def test_a_full_run_of_each_group_passes_the_full_check(tmp_path, capsys):
    """The check of the bench-merge job: a full run of the 397 benchmarks
    has each result of the 2 baselines, and passes the G3 check."""
    rep = _full_run()
    assert len(rep["results"]) == (280 + 117) * 4
    path = _write(tmp_path, rep, "bench.json")
    both = [
        "--baseline",
        str(baseline.BASELINE),
        "--baseline",
        str(baseline.TEMPLATER_BASELINE),
    ]
    assert cli.main(["bench", "check", str(path), *both, "--full"]) == 0
    out = capsys.readouterr().out
    assert "The stable data of 1588 results is that of the baseline" in out
    assert "The report has the profile and each result of the baseline." in out
    assert cli.main(["bench", "g3", str(path)]) == 0
    assert "0 compared, 117 not compared" in capsys.readouterr().out
    # A status that is not that of the templater baseline fails the check.
    changed = copy.deepcopy(rep)
    r = next(
        x
        for x in changed["results"]
        if x["id"] == "parse/tsql+python/small" and x["tool"] == "sqruff"
    )
    r["status"], r["reason"], r["stats"] = "invalid", "invalid: x", None
    changed = _rebuild(changed)
    path = _write(tmp_path, changed, "changed.json")
    assert cli.main(["bench", "check", str(path), *both, "--full"]) == 1
    assert (
        "sqruff parse/tsql+python/small: status invalid (invalid: x), baseline valid"
        in capsys.readouterr().out
    )


def test_a_run_of_the_2_families_is_not_a_baseline():
    """A "bench run" with no --family and no --dialect (the full run of CI)
    has each dialect and each templater group in one report."""
    errors = baseline.recorded(_full_run(), DEFS)
    assert errors[0].startswith(
        "the scope is not all tools of the registry on all benchmarks of the "
        "dialects of the definitions"
    )
    assert errors[1:] == [
        f"{tool}: the benchmark ids are not those of the definitions" for tool in TOOLS
    ]


@pytest.mark.parametrize(
    "family, base", [(definitions.DIALECTS, S2), (definitions.TEMPLATERS, BASE)]
)
def test_a_full_run_of_one_family_has_the_scope_of_its_baseline(family, base):
    """The run "scripts/bench --profile full --family F" has the scope of
    the baseline of family F (harness/README.md, "Benchmark baseline")."""
    args = cli._parser().parse_args(["bench", "run", "--family", family])
    assert args.profile == "full" and args.dialect is None
    assert args.tool is None and args.size is None and args.shard is None
    scope, benchmarks = bench_run.plan(
        DEFS,
        tools=registry.names(),
        profile=args.profile,
        dialects=definitions.groups(DEFS, args.family),
        commands=args.bench_commands,
        sizes=args.size,
        shard=args.shard,
    )
    assert scope == base["scope"]
    assert sorted(b["id"] for b in benchmarks) == sorted(
        {r["id"] for r in base["results"]}
    )
    assert baseline.BASELINES[family].samefile(
        baseline.TEMPLATER_BASELINE if base is BASE else baseline.BASELINE
    )


# The G3 check.


def _valid(r: dict, median: float, n: int = 3) -> None:
    """Make r a valid result: the warmup run and n timed runs of this time."""
    one = {
        "wall_s": median,
        "user_s": median,
        "sys_s": 0.0,
        "max_rss_kib": 1000,
        "exit_code": 0,
        "timed_out": False,
    }
    r["status"], r["reason"] = VALID, None
    r["samples"] = [{"kind": k, **one} for k in (WARMUP, *[TIMED] * n)]
    r["runs"] = {WARMUP: 1, TIMED: n}
    r["stats"] = sample_stats([Sample(**s) for s in r["samples"]])


def _with_sqll(medians: dict[str, float], bench_id: str = "parse/tsql+python/large"):
    """The baseline with other results of one benchmark: valid, with these
    median times and 3 timed runs. The report has no schema error."""
    rep = copy.deepcopy(BASE)
    for r in rep["results"]:
        if r["id"] == bench_id and r["tool"] in medians:
            _valid(r, medians[r["tool"]])
    rep = _rebuild(rep)
    assert report.check(rep) == []
    return rep


SMOKE_ID = "parse/tsql+python/small"


def _smoke(medians: dict[str, float] | None = None) -> dict:
    """A smoke report of the templater groups, made from the baseline: the
    small inputs, and 1 timed run of each valid result. medians: other
    results of SMOKE_ID, valid, with these times. The report has no schema
    error."""
    results = []
    for r in copy.deepcopy(BASE["results"]):
        if r["size"] != "small":
            continue
        if r["id"] == SMOKE_ID and r["tool"] in (medians or {}):
            _valid(r, medians[r["tool"]], n=1)
        elif r["status"] == VALID:
            r["samples"] = r["samples"][:2]
            r["runs"] = {WARMUP: 1, TIMED: 1}
            r["stats"] = sample_stats([Sample(**s) for s in r["samples"]])
        results.append(r)
    rep = _rebuild(
        BASE,
        profile="smoke",
        scope={**BASE["scope"], "sizes": ["small"]},
        inputs={n: e for n, e in BASE["inputs"].items() if n.endswith("/small")},
        results=results,
    )
    assert report.check(rep) == []
    assert bench_run.incomplete(rep, DEFS) == []
    return rep


def test_the_g3_check_passes_on_the_baseline(capsys):
    result = gate.check(BASE, DEFS, {})
    assert result.ok and result.compared == []
    assert len(result.not_compared) == 117
    assert cli.main(["bench", "g3", str(baseline.TEMPLATER_BASELINE)]) == 0
    out = capsys.readouterr().out
    assert "0 compared, 117 not compared" in out
    assert "The G3 check of the templater benchmarks passes." in out


def test_the_recorded_reasons_file_is_valid():
    assert gate.load_reasons(gate.REASONS) == {}


@pytest.mark.parametrize(
    "medians, reasons, error",
    [
        ({"sqll": 0.05, "sqlfluff": 1.0, "sqruff": 0.06}, {}, None),
        # Not faster than sqlfluff (G3.4).
        ({"sqll": 1.0, "sqlfluff": 1.0, "sqruff": 2.0}, {}, "not faster than sqlfluff"),
        # Slower than sqruff over the noise limit, with no reason (G3.5).
        ({"sqll": 0.2, "sqlfluff": 1.0, "sqruff": 0.1}, {}, "no recorded reason"),
        # The same, with a recorded reason.
        (
            {"sqll": 0.2, "sqlfluff": 1.0, "sqruff": 0.1},
            {"parse/tsql+python/large": "a reason"},
            None,
        ),
        # In the noise limit (25%): not slower.
        ({"sqll": 0.12, "sqlfluff": 1.0, "sqruff": 0.1}, {}, None),
    ],
)
def test_the_g3_check_of_a_supported_benchmark(medians, reasons, error):
    result = gate.check(_with_sqll(medians), DEFS, reasons)
    assert result.compared == ["parse/tsql+python/large"]
    if error is None:
        assert result.ok, result.errors
    else:
        assert len(result.errors) == 1 and error in result.errors[0]


def test_a_report_with_1_timed_run_has_a_larger_noise_limit():
    """The smoke profile has 1 timed run: sqll is slower than sqruff only
    above the largest ratio that 2 smoke runs of the same tools gave."""
    assert gate.MIN_RUNS == 3 and gate.ONE_RUN_LIMIT == 1.18
    times = {"sqll": 0.2, "sqlfluff": 1.0, "sqruff": 0.1}
    result = gate.check(_smoke(times), DEFS, {})
    assert result.ok and result.compared == [SMOKE_ID]
    assert not gate.check(_with_sqll(times, SMOKE_ID), DEFS, {}).ok
    times["sqll"] = 0.25
    result = gate.check(_smoke(times), DEFS, {})
    assert len(result.errors) == 1
    assert "ratio 2.5, limit 1.18" in result.errors[0]
    assert "no recorded reason" in result.errors[0]
    # A tie with sqlfluff fails with each count of runs.
    times = {"sqll": 1.0, "sqlfluff": 1.0, "sqruff": 2.0}
    result = gate.check(_smoke(times), DEFS, {})
    assert len(result.errors) == 1 and "not faster than sqlfluff" in result.errors[0]


def test_the_checks_of_the_bench_smoke_job_pass_on_a_smoke_report(tmp_path, capsys):
    """The CI job bench-smoke: "bench check" with the 2 baselines, then
    "bench g3", on a smoke report (here: its templater groups)."""
    path = _write(tmp_path, _smoke(), "bench.json")
    both = [
        "--baseline",
        str(baseline.BASELINE),
        "--baseline",
        str(baseline.TEMPLATER_BASELINE),
    ]
    assert cli.main(["bench", "check", str(path), *both]) == 0
    assert "The stable data of 156 results is that of the baseline" in (
        capsys.readouterr().out
    )
    assert cli.main(["bench", "g3", str(path)]) == 0
    assert "0 compared, 39 not compared" in capsys.readouterr().out
    # sqll runs a benchmark: the baseline check fails until a new baseline
    # is recorded, and the G3 check compares the benchmark.
    times = {"sqll": 0.5, "sqlfluff": 1.0, "sqruff": 0.1}
    path = _write(tmp_path, _smoke(times), "sqll.json")
    assert cli.main(["bench", "check", str(path), *both]) == 1
    assert f"sqll {SMOKE_ID}: status valid (None), baseline unsupported" in (
        capsys.readouterr().out
    )
    assert cli.main(["bench", "g3", str(path)]) == 1
    out = capsys.readouterr().out
    assert "1 compared, 38 not compared" in out
    assert f"error: {SMOKE_ID}: sqll 0.5000 s is slower than sqruff 0.1000 s" in out


def test_a_reason_of_a_benchmark_that_is_not_slower():
    bench_id = "parse/tsql+python/large"
    # sqll does not run the benchmark: it has no time, so the reason is false.
    result = gate.check(BASE, DEFS, {bench_id: "a reason"})
    assert result.errors == [
        f"{bench_id}: a reason, but sqll has no valid result of it (unsupported), "
        "so it is not slower"
    ]
    # sqll runs it and is not slower in this report: a note, not an error
    # (a timing can change between 2 runs).
    rep = _with_sqll({"sqll": 0.05, "sqlfluff": 1.0, "sqruff": 0.06})
    result = gate.check(rep, DEFS, {bench_id: "a reason"})
    assert result.ok
    assert any("a recorded reason, but sqll is not slower" in n for n in result.notes)
    # A benchmark that the report does not have (a smoke report has only
    # the small inputs) is not examined.
    smoke = copy.deepcopy(BASE)
    smoke["results"] = [r for r in smoke["results"] if r["size"] == "small"]
    assert gate.check(smoke, DEFS, {bench_id: "a reason"}).ok


def test_the_g3_command(tmp_path, capsys):
    """Exit code 0 if the check passes, 1 if it fails, and 2 if a file
    cannot be read or the reasons file is not valid."""
    bench_id = "parse/tsql+python/large"
    slow = _write(
        tmp_path, _with_sqll({"sqll": 0.2, "sqlfluff": 1.0, "sqruff": 0.1}), "slow.json"
    )
    assert cli.main(["bench", "g3", str(slow)]) == 1
    out = capsys.readouterr().out
    assert "1 compared, 116 not compared" in out
    assert f"error: {bench_id}: sqll 0.2000 s is slower than sqruff 0.1000 s" in out
    assert "FAIL: 1 errors (G3)." in out
    reasons = tmp_path / "slower.txt"
    reasons.write_text(f"{bench_id}  # the reason of the test\n")
    assert cli.main(["bench", "g3", str(slow), "--reasons", str(reasons)]) == 0
    out = capsys.readouterr().out
    assert "recorded reason: the reason of the test" in out
    assert "The G3 check of the templater benchmarks passes." in out
    # A reason for a benchmark that is not a templater benchmark.
    reasons.write_text("parse/tsql/large  # a dialect benchmark\n")
    assert cli.main(["bench", "g3", str(slow), "--reasons", str(reasons)]) == 1
    assert "parse/tsql/large: a reason, but not a templater benchmark" in (
        capsys.readouterr().out
    )
    # sqll is not faster than sqlfluff (G3.4).
    tie = _with_sqll({"sqll": 1.0, "sqlfluff": 1.0, "sqruff": 2.0})
    assert cli.main(["bench", "g3", str(_write(tmp_path, tie, "tie.json"))]) == 1
    out = capsys.readouterr().out
    assert (
        f"error: {bench_id}: sqll 1.0000 s is not faster than sqlfluff 1.0000 s"
    ) in out
    # sqll is supported and not valid.
    invalid = copy.deepcopy(BASE)
    r = next(
        x for x in invalid["results"] if x["tool"] == "sqll" and x["id"] == bench_id
    )
    r["status"], r["reason"] = "invalid", "invalid: warmup run: exit code 1"
    invalid = _rebuild(invalid)
    path = _write(tmp_path, invalid, "invalid.json")
    assert cli.main(["bench", "g3", str(path)]) == 1
    assert (
        f"error: {bench_id}: sqll runs it, but its status is invalid: "
        "invalid: warmup run: exit code 1"
    ) in capsys.readouterr().out
    # No reason text, and a missing file.
    reasons.write_text(f"{bench_id}\n")
    assert cli.main(["bench", "g3", str(slow), "--reasons", str(reasons)]) == 2
    assert "no reason for" in capsys.readouterr().err
    assert cli.main(["bench", "g3", str(slow), "--reasons", str(tmp_path / "x")]) == 2
    assert cli.main(["bench", "g3", str(tmp_path / "no.json")]) == 2
    capsys.readouterr()
    # A report with a schema error.
    bad = copy.deepcopy(BASE)
    del bad["results"][0]["status"]
    assert cli.main(["bench", "g3", str(_write(tmp_path, bad, "bad.json"))]) == 1
    assert "has a schema error" in capsys.readouterr().out


def test_the_g3_check_fails_on_a_sqll_result_that_is_not_valid():
    rep = copy.deepcopy(BASE)
    r = next(x for x in rep["results"] if x["tool"] == "sqll")
    r["status"], r["reason"] = "invalid", "invalid: warmup run: exit code 1"
    result = gate.check(rep, DEFS, {})
    assert result.errors == [
        f"{r['id']}: sqll runs it, but its status is invalid: {r['reason']}"
    ]


def test_the_g3_check_skips_a_tool_that_is_not_valid():
    rep = _with_sqll({"sqll": 0.05})
    for r in rep["results"]:
        if r["id"] == "parse/tsql+python/large" and r["tool"] == "sqruff":
            r["status"], r["reason"], r["stats"] = "invalid", "invalid: x", None
    result = gate.check(rep, DEFS, {})
    assert result.ok and any("sqruff is invalid; skipped" in n for n in result.notes)


def test_the_g3_check_fails_closed():
    rep = copy.deepcopy(BASE)
    rep["results"] = [r for r in rep["results"] if r["tool"] != "sqll"]
    assert gate.check(rep, DEFS, {}).errors == [
        "the report has no templater benchmark of sqll"
    ]
    errors = gate.check(BASE, DEFS, {"parse/tsql/large": "x"}).errors
    assert errors == ["parse/tsql/large: a reason, but not a templater benchmark"]


def test_a_reason_must_have_text(tmp_path):
    path = tmp_path / "slower.txt"
    path.write_text("parse/tsql+python/large\n")
    with pytest.raises(gate.GateError, match="no reason"):
        gate.load_reasons(path)
