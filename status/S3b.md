# S3b status (Core track)

S3b (STONES.md) is the stone of the Core track (the track that does S3b
and owns the shared core). The goal of S3b: the shared syntax tree,
source map, frozen interfaces, and the sqll binary skeleton (CLI, config,
output) with the sqll adapters of the test harness and the benchmarks;
exits: the test harness and the benchmarks run sqll through its adapters,
the interfaces are documented, and after this stone, each change to the
core goes through that track. The stone that chose the base and made the
sqll binary from it is approved (human owner, 2026-11-06).

- State: **Approved (orchestrator under the standing delegation of the
  human owner, 2026-11-11).** The exit record:
  [docs/decisions/s3b-exit.md](../docs/decisions/s3b-exit.md). The
  orchestrator approved the stone by the standing delegation
  (CONSTITUTION.md, section 5) after an independent check. The data of the
  check: section "Approval" below. Summary of the proof:
  1. CI run 43071390211 on main `7f98014` (the merge of PR #79): 77 of 77
     jobs pass, with the exit check, 162 of 162 native base tests, and the
     tree guard 84 of 84 inputs.
  2. A local harness run of sqll gives the numbers of the exit record
     (dialects 2306 of 2306 exact, rules 38 of 2527, autofix 0 of 61,
     templater 0 of 43), and 2942 harness tests pass.
  3. Each of the 8 interface documents has a test, 60 of 60 Core changes
     of the other tracks fail without the label `cross-track`, and 0 of
     112 benchmarks are slower than the base.

The plan: one pull request for each task of the table "Tasks".
The S3 code paths are Core paths since C3 (`tracks.yml`).
The design of C6 to C16 is in the C4 record
[docs/decisions/s3b-core.md](../docs/decisions/s3b-core.md). It adds
these details to the task list: a kind is the full static data of a node
(C6), C6 makes the crate `sqll_interfaces`, C7 makes the crate
`sqll_syntax` (the conversion; C9 adds `parse`), C8 makes the crate
`sqll_source`, C13 makes the crate `sqll_cli`, C15 makes the crates
`sqll_schema` and `sqll_codegen` (an S8 package), and C16 gives
`docs/decisions/s3b-*.md` to Core. C8 changed the C4 design (C8 task
text; the record has the change in Q2 and Q5): the raw templater is in
the S6 package `sqll_templater`, not in `sqll_source` (Core owns
`crates/**` until C16). The interface documents are in
`docs/interfaces/` (a Core path since C6); the index is
[docs/interfaces/README.md](../docs/interfaces/README.md) (C16). Since
C16 (the package ownership of the later tracks and the interface index),
`tracks.yml` gives `src/**` and `tests/**` of each later package to its
track; the port record `crates/ported.json` stays Core.

## Tasks

| Task | Description | State |
|---|---|---|
| C1 | Record the S3 approval and the standing delegation; freeze the inputs of the S3 exit record | Merged (PR #57) |
| C2 | `bench compare`: a table for each benchmark when it compares tools of one report | Merged (PR #58) |
| C3 | Record the S3b plan and move the S3 code paths to the Core track | Merged (PR #59) |
| C4 | Decision record: the S3b core design (answers to the 7 open interface questions): [docs/decisions/s3b-core.md](../docs/decisions/s3b-core.md) | Merged (PR #61) |
| C5 | Speed check tool for each Core change (G3.6): `scripts/speed-check`, `results/S3b/speed/C5.json` | Merged (PR #63) |
| C6 | Typed segment kinds from the frozen dialect tables: one kind for each distinct static data of a node (variant, class, type, instance types, class types, segment kwargs); the build fails if the kinds do not fit in a `u16`: [docs/interfaces/segment-kinds.md](../docs/interfaces/segment-kinds.md) | Merged (PR #64) |
| C7 | Lossless syntax tree (`sqll_tree`) and the conversion from the parser tree (`sqll_syntax::from_node`): [docs/interfaces/tree.md](../docs/interfaces/tree.md) | Merged (PR #65) |
| C8 | Source map (`sqll_source`): `TemplatedFile` as the frozen templater interface, raw templater (`sqll_templater`), source ranges of the tree. Fix of the C7 finding: the newline index of the ported `TemplatedFile` has code point offsets: [docs/interfaces/source-map.md](../docs/interfaces/source-map.md) | Merged (PR #66) |
| C9 | Frozen parse interface (lexer to parser to tree; `sqll_syntax::parse`) and `sqll parse` output from `SyntaxTree`. The copy of the parse settings in `crates/sqll_interfaces/src/parse.rs` is gone: the tests use the steps of the interface. The lexer input is a `TemplatedFile` (C8). The caller changes "\r\n" and "\r" to "\n" before the templater, as sqlfluff (`Linter.render_string`); `sqll parse` does it when it reads the file: [docs/interfaces/parse.md](../docs/interfaces/parse.md) | Merged (PR #67) |
| C10 | Typed view of the tree (`sqll_tree::view`): `NodeRef`, the sqlfluff query helpers (`child`, `children_of`, `first_descendant`, `crawl` as `recursive_crawl`), `AstNode`, `typed_node!`, and the typed nodes of the core set. Fix of C6: the meta kinds have the class types of their sqlfluff class: [docs/interfaces/typed-view.md](../docs/interfaces/typed-view.md) | Merged (PR #68) |
| C11 | Config skeleton (`sqll_config`) and its use in `sqll parse`: the config model, the sqlfluff defaults, the reader of the config files in the sqlfluff order, `--config`, `--ignore-local-config`, and the overrides; a setting that sqll cannot do fails closed: [docs/interfaces/config.md](../docs/interfaces/config.md) | Merged (PR #69) |
| C12 | Rule and fix interface (`sqll_lint`) with CP01, CP03, CP04 as the proof: the `Rule` trait, the lint results and fixes (source edits through the source map; a fix in a templated range is refused), the fix loop, and the rule registry. CP01, CP03, CP04 of `sqll_rules` implement it: [docs/interfaces/rules.md](../docs/interfaces/rules.md) | Merged (PR #71) |
| C13 | CLI skeleton (`sqll_cli`): lint, fix, rules, dialects, and the output formats; `EXIT_ERROR` is in `crates/sqll_cli/src/lib.rs` (`scripts/s3b/core_design.py` reads it there): [harness/sqll.md](../harness/sqll.md) | Merged (PR #72) |
| C14 | Harness adapters: `sqll lint` and `fix` in the S1 harness and the S2 benchmarks; the jinja as raw record (`results/S3b/C14-jinja-raw.json`); the oracle check of each sqll pass (`--passes-of sqll`). The path for a base binary from before C11 in `harness/sqll_harness/bench/sqll.py` is removed: [harness/sqll.md](../harness/sqll.md), "Adapter" | Merged (PR #74) |
| C15 | Code generation interface: tree to schema (`sqll_schema`: the description of a query, `Describe`, the JSON Schema writer) and the S8 stub `sqll_codegen::LiteralSelect`; the jsonschema package validates the output in CI (`scripts/s3b/schema_check.py`): [docs/interfaces/schema.md](../docs/interfaces/schema.md) | Merged (PR #75) |
| C16 | Package ownership of the later tracks and the interface index; `docs/decisions/s3b-*.md` to the Core paths; the empty package `sqll_plpgsql` of S10 (PL/pgSQL bodies): [docs/interfaces/README.md](../docs/interfaces/README.md) | Merged (PR #76) |
| C16b | Review and merge the Names rule (write the goal with each stone, goal, track, and task name in AGENTS.md); each row of the Names table gives each exit and each part of the goal | Merged (PR #81) |
| C17 | S3b exit: proof, exit record, and STATUS "S3b awaiting approval": [docs/decisions/s3b-exit.md](../docs/decisions/s3b-exit.md) | Merged (PR #79) |
| velocity | Velocity log: `scripts/velocity` and `results/velocity/` (PROCESS.md, "Velocity") | PR #132: the log has 122 merged pull requests (to #131) and 10 agents |
| issue #136 | `sqll fix` gives the positions of the input source after a fix that changes the length of the text (no panic) | In review (PR #141) |

Rules for each task:

- G4: CI passes on a head with origin/main merged. S1: 2306 of 2306
  exact for sqll, 0 new failures, 0 unexpected passes. The tree guard
  record and the `sqll parse` output do not change. Native base tests:
  162 of 162.
- G3: from C5, a task that changes code of the sqll binary records
  `results/S3b/speed/<task>.json`. A task that adds code that the binary
  does not link gives `cargo tree` proof.
- `sqll lint` and `fix` fail closed: a rule or setting that sqll does not
  have gives "unsupported" and exit code 2.

## C2: sqll and sqlfluff in the S2 baseline

`sqll-harness bench compare results/s2/baseline.json --tool sqll --tool
sqlfluff` (`harness/bench.md`, "Back-to-back comparison"). The ratio is
sqlfluff / sqll of the median wall times. sqll has only `start` and
`parse`: 168 benchmarks are left out (`unsupported`).

| Group | Benchmarks | sqll (s) | sqlfluff (s) | Ratio of the sums | Min | Median | Max | sqll faster |
|---|---|---|---|---|---|---|---|---|
| start | 28 | 0.1650 | 15.7311 | 95.330 | 71.628 | 101.515 | 130.030 | 28 |
| parse/small | 28 | 0.2606 | 17.1020 | 65.629 | 48.641 | 67.258 | 87.298 | 28 |
| parse/medium | 28 | 0.4505 | 21.8629 | 48.529 | 37.079 | 48.637 | 65.636 | 28 |
| parse/large | 28 | 1.2630 | 43.5264 | 34.463 | 30.741 | 34.522 | 40.207 | 28 |
| total | 112 | 2.1391 | 98.2224 | 45.918 | 30.741 | 57.270 | 130.030 | 112 |

`harness/tests/test_bench_compare.py` makes this table again from the
baseline and compares it with this file.

## C7: syntax tree proof and conversion cost

Interface: [docs/interfaces/tree.md](../docs/interfaces/tree.md). The test
output (`crates/sqll_interfaces/tests/tree.rs`, with `--nocapture`):

```text
tree: 2306 of 2306 dialect fixtures: lossless and node for node equal (685224 nodes: 432300 raw, 182196 segment, 70728 meta, 0 unparsable; 685224 with a position, 5938 with another ported line position; 1468552 bytes, 57623 lines)
tree: 84 of 84 S2 parse inputs: lossless and node for node equal (280339 nodes: 183383 raw, 71856 segment, 25100 meta, 0 unparsable; 280339 with a position, 5737 with another ported line position; 601133 bytes, 22766 lines)
```

"Another ported line position": the ported `get_line_pos_of_char_pos` of
`TemplatedFile` gave another line position after a multi-byte character.
C8 fixed it; now the test fails if the ported line position is another
one (C8 section).

The conversion cost (`scripts/s3b/tree_check.py measure`, record
[results/S3b/C7-conversion.json](../results/S3b/C7-conversion.json); the
sqll allocator and release profile, the median of 21 runs, with the
machine lock). The conversion includes the copy of the text and the kind
lookup (with a cache for each conversion). C9 uses these numbers in its
speed plan:

| Item | Value |
|---|---|
| Inputs | 28 large S2 parse inputs, 458473 bytes, 215024 nodes |
| Conversion time / parse time | 4.1% (for each input: min 2.6%, median 4.2%, max 5.6%) |
| Conversion time / (lex + parse) time | 3.6% |
| Conversion time for each node | 121.6 ns |
| Conversion heap bytes / parse heap bytes | 0.7% |
| Conversion peak / parse peak | 2.5% |
| SyntaxTree bytes / live bytes that the parse keeps (the Node tree) | 4.0% |

The sqll binary does not link `sqll_tree` or `sqll_syntax` (`cargo tree -p
sqll -e normal,build`), so C7 has no speed check (G3 rule above).

## C8: source map proof

Interface: [docs/interfaces/source-map.md](../docs/interfaces/source-map.md).
The sqlfluff data: `scripts/s3b/source_map_oracle.py` (record
[results/S3b/C8-source-map.json](../results/S3b/C8-source-map.json);
`check` in the CI job build). The test output (with `--nocapture`):

```text
source map: 20000 of 20000 random files: as sqlfluff (211080 ranges, 17415 of them ValueError; 193773 source offsets)
source map: 54 of 54 templater fixtures: as sqlfluff (776608 ranges, 1345 of them ValueError; 6711 source offsets; 3121 segments, 4 of them with a wider templated slice)
source map: 3 of 3 recorded fixtures: as sqlfluff (1678 ranges, 15 of them ValueError; 212 source offsets; 96 segments, 0 of them with a wider templated slice)
tree: 2306 of 2306 dialect fixtures: lossless and node for node equal (685224 nodes: 432300 raw, 182196 segment, 70728 meta, 0 unparsable; 685224 with a position, 0 with another source range; 1468552 bytes, 57623 lines)
tree: 2306 of 2306 dialect fixtures through the raw templater: lossless and node for node equal (685224 nodes: 432300 raw, 182196 segment, 70728 meta, 0 unparsable; 685224 with a position, 0 with another source range; 1468552 bytes, 57623 lines)
```

- The 54 templater fixtures (53 SQL files directly in the fixture folders
  and the subfolder case of the sqlfluff Jinja test table): the sqll lexer
  and parser give the sqlfluff tree of each templated file, segment for
  segment, with the source ranges, the literal flags, and the source
  positions of sqlfluff.
- Fixes of ported code (`crates/ported.json`; the interface document has
  the details): the newline index and `raw_slices_spanning_source_slice`
  count code points; `templated_slice_to_source_slice` does not panic for
  source slices out of order; the parser keeps the `end_of_file` of an
  empty templated text (the record has the empty file). `check` compares
  20000 random invented files (seed 8) with the pinned sqlfluff: 0
  differences. For the newline fix, the output of `sqll parse` (with and
  without `-m`) of the 2306 dialect fixtures and the 84 S2 parse inputs
  did not change (9560 runs).
- G4: S1 dialect suite of sqll 2306 of 2306 exact; the known failures of
  sqll (dialects, rules, autofix, templater) did not change; tree guard: 84
  of 84 the same; native base tests 162 of 162; the syntax tree check of
  the 84 S2 parse inputs passes.
- The sqll binary links the fixes (`sqll_types`, `sqll_parser`), but not
  `sqll_source` or `sqll_templater` (`cargo tree -p sqll -e
  normal,build`). Speed check
  ([results/S3b/speed/C8.json](../results/S3b/speed/C8.json), base
  `ee2434a356fe`, head `265e52cdc39b`): 112 benchmarks, 0 slower, 0
  failures; total wall time head / base 0.998; head faster than sqruff on
  108 of 108 pairs and faster than sqlfluff on 112 of 112.

## C9: parse interface proof

Interface: [docs/interfaces/parse.md](../docs/interfaces/parse.md). The
test output (`crates/sqll_interfaces/tests/parse.rs`, with `--nocapture`):

```text
parse: 2306 dialect fixtures, 685224 nodes
parse: 2306 of 2306 dialect fixtures: the tree of the steps
```

- `sqll parse` calls `sqll_syntax::parse` with the file of the raw
  templater; the JSON writer reads the `SyntaxTree`. The sqll binary links
  only `sqll_source`, `sqll_syntax`, `sqll_templater`, and `sqll_tree` of
  the sqll crates directly (`cargo tree -p sqll -e normal --depth 1`).
- The output did not change: the tree guard record is unchanged (84 of 84,
  2 runs each). A local run compared the binaries of base `dddab8d` and of
  C9 on the 2306 dialect fixtures, the 84 S2 parse inputs, and 9220
  invented changed fixtures (cuts, deletions, copies, and added text; many
  with lex errors and unparsable sections), each with no option, `-m`,
  `-c`, and `-c -m`: 46440 runs, 0 differences in stdout, stderr, and
  exit code, no exit code 2.
- G4: native base tests 162 of 162 (`scripts/s3/base_native_tests.py
  check`); the syntax tree check of the 84 S2 parse inputs and the source
  map check pass. The S3 hint check patch moved to the parse interface
  (cross-track, S3): `scripts/s3/hint_check.py` gives the T17 summary
  again (2390 inputs, 974128 exclusions, 0 probe matches, 0 probe limits,
  0 different runs).
- Speed check ([results/S3b/speed/C9.json](../results/S3b/speed/C9.json),
  base `dddab8dcf646`, head `5f4f1f476509`): 112 benchmarks, 0 slower, 0
  failures; total wall time head / base 1.028 (start 1.024, parse/small
  1.035, parse/medium 1.032, parse/large 1.026); head faster than sqruff
  on 108 of 108 pairs and faster than sqlfluff on 112 of 112.
- Reason of the remaining slowdown (G3.6): the conversion of the parser
  tree to the `SyntaxTree` (C7: 4.1% of the parse time) and the source map
  of the file. The writer that reads the `SyntaxTree` is faster than the
  writer of the `Node` tree.
  A cheaper hash and compare in the kind cache of the conversion gave no
  gain. The next step is a parser that builds the `SyntaxTree` with no
  `Node` tree (S4).

## C10: typed view proof

Interface: [docs/interfaces/typed-view.md](../docs/interfaces/typed-view.md).
The test output (`crates/sqll_interfaces/tests/typed_view.rs`, with
`--nocapture`) and the check of the sqlfluff data
(`scripts/s3b/crawl_oracle.py check`, record
[results/S3b/C10-crawl.json](../results/S3b/C10-crawl.json)):

```text
typed view: 135 of 135 crawl cases as sqlfluff (6 fixtures, 1182 segments; 111 cases also as the fixture YAML)
crawl check: PASS: 6 fixtures, 135 cases (111 YAML cases), 1182 segments
```

- Fix of C6: the meta kinds have the class types of their sqlfluff class
  (a dedent is also an indent). With the meta kinds of C6, the test fails.
  The type ids, the kind ids, and the kind counts did not change.
- G4: native base tests 162 of 162 (`scripts/s3/base_native_tests.py
  check`: 284 tests, 281 passed, 3 ignored); tree guard: 84 of 84 the same;
  the syntax tree check of the 84 S2 parse inputs and the source map check
  pass.
- The sqll binary links `sqll_tree` and `sqll_syntax` (the kind data and
  the conversion changed). Speed check
  ([results/S3b/speed/C10.json](../results/S3b/speed/C10.json), base
  `75f8ea231c4a`, head `b2502f889bec`): 112 benchmarks, 0 slower, 0
  failures; total wall time head / base 1.006; head faster than sqruff on
  108 of 108 pairs and faster than sqlfluff on 112 of 112.

## C11: config proof

Interface: [docs/interfaces/config.md](../docs/interfaces/config.md).
The check of the sqlfluff data (`scripts/s3b/config_oracle.py check`,
record [results/S3b/C11-config.json](../results/S3b/C11-config.json)):

```text
config check: PASS: 208 defaults, 40 coerce, 26 INI, 21 TOML, 34 load and 66 CLI scenarios; jinja as raw: 2303 of 2303 dialect fixtures that are not empty and have no Jinja delimiter
```

- `crates/sqll_config/tests/defaults.rs` reads `default_config.cfg` of the
  submodule: the 208 defaults are equal. The interface test
  (`crates/sqll_interfaces/tests/config.rs`, 6 tests) and
  `crates/sqll/tests/cli_config.rs` (4 tests) give the sqlfluff answer of
  each case (in the CLI scenarios also the warning lines of stderr), or
  fail closed where the record says so.
- `sqll parse` reads the config. The jinja templater (the default) is done
  only for a text that is not empty and has no Jinja delimiter; then
  sqlfluff gives the file of the raw templater (`jinja_as_raw`). For an
  empty text it does not (the raw templater gives an empty literal slice).
- G4: S1 dialect suite of sqll 2306 of 2306 exact; the known failures of
  sqll did not change (2631; 0 new, 0 unexpected); tree guard: 84 of 84 the
  same; the syntax tree check of the 84 S2 parse inputs passes; native base
  tests 162 of 162 (`scripts/s3/base_native_tests.py check`: 318 tests,
  315 passed, 3 ignored). Run again on the head after the review fixes
  (round 5: `ba3cb5c`, the same sqll source as the speed check head
  `9bfbed7`; the S1 suite and the known failures: CI job report on
  `ba3cb5c`, `results/s1/summary.json` is equal).
- Speed check ([results/S3b/speed/C11.json](../results/S3b/speed/C11.json),
  base `3104d473b8f1`, head `9bfbed79736e`, after the review fixes of
  round 5): 112 benchmarks, 0 slower, 0 failures; total wall time head /
  base 1.018 (start 1.082, max 1.205; parse/small 1.047, parse/medium
  1.029, parse/large 1.000); head faster than sqruff on 108 of 108 pairs and
  faster than sqlfluff on 112 of 112. The speed check also compares the
  sqll version, settings, and statuses with `results/s2/baseline.json`:
  the same.
- Reason of the start change (G3.6; no benchmark is slower than the noise
  limit): the config is in the start path. The benchmark gives the
  settings as a `--config` file (`pyproject.toml`), as for sqlfluff; sqll
  reads and checks it and makes the root and the file config (about 0.4
  ms for each start). The default table is made one time in a run
  (`default_table`).

## C12: rule interface proof

Interface: [docs/interfaces/rules.md](../docs/interfaces/rules.md). The
check of the sqlfluff data (`scripts/s3b/rules_oracle.py check`, record
[results/S3b/C12-rules.json](../results/S3b/C12-rules.json)) and the
test output (`crates/sqll_rules/tests/fixtures.rs`, with `--nocapture`):

```text
rules check: PASS: 79 rules, 37 validated config keywords, 51 rule fixture cases
rule fixtures (CP01, CP03, CP04), config: 25 passed, 0 failed, 7 unsupported, 0 not run
rule fixtures (CP01, CP03, CP04), default: 13 passed, 0 failed, 0 unsupported, 0 not run
rule fixtures (CP01, CP03, CP04), jinja: 0 passed, 0 failed, 0 unsupported, 6 not run
```

- The cases are read from the submodule. "default": only the raw
  templater and the default config (13 of 13 pass). "config": a rule
  setting or a dialect; the 7 unsupported cases set `ignore_words_regex`
  (fail closed). "jinja": a Jinja delimiter; not run (S11). A case passes
  if the `rules__test_helper` checks pass and each violation (code, lines,
  positions, description, fixable) and fixed text is that of sqlfluff.
- The 12 cases of `crates/sqll_rules/tests/rules.rs` (S3 T18; now
  `tests/capitalisation.rs`) pass on the new interface, through the fix
  loop. New: 3 cases of a target with
  children (the expected texts are sqlfluff output).
- Interface test (`crates/sqll_interfaces/tests/rules.rs`, 11 tests): a
  test templater gives the C8 hand-built map of `jinja_a`; a test rule
  fixes the literal keywords through the fix loop and keeps the tags; a
  fix of the output of a tag is refused (with `ignore_templated_areas`
  false, the violation is not fixable).
- The sqll binary does not link `sqll_lint` or `sqll_rules` (`cargo tree
  -p sqll -e normal,build`: 0 lines), and C12 changes no code that it
  links. Thus C12 has no speed check (G3 rule above). C13 links it.


## C13: CLI proof

Commands: [harness/sqll.md](../harness/sqll.md), "Lint and fix". The crate
`sqll_cli` has the commands and the output formats; `crates/sqll` keeps
main, the allocator, the license text, the version, and the dispatch.

- `scripts/s3b/cli_oracle.py` records the output of sqlfluff 4.4.0 for
  144 scenarios (record
  [results/S3b/C13-cli.json](../results/S3b/C13-cli.json); `check` in the
  CI job build). `crates/sqll/tests/cli.rs` runs sqll on each: 120 give
  the same stdout, stderr, exit code, and changed files; 22 fail closed
  (`unsupported`, exit code 2; sqlfluff runs them); 2 are usage errors
  (exit code 2 for both). Each command, each format, and the exit codes
  0, 1, and 2 have scenarios. The rules table of each of the 79 sqlfluff
  rules is that of `sqlfluff rules` (the record keeps that output of the
  scenario "rules default").
- Fail closed: the default `rules = all` (79 rules) and each selection
  with a rule that sqll does not have give `unsupported: rules ...` and
  exit code 2, in `lint`, `fix`, and `rules`. An in-file config line
  (`-- sqlfluff` or `--sqlfluff`) fails closed. A file that fails closed
  stops the command after the earlier files (`fix` has written their
  fixes; harness/sqll.md, "Fail closed").
- Memory (the allocator note of S3 T17; `scripts/s3b/memory_check.py`,
  record [results/S3b/C13-memory.json](../results/S3b/C13-memory.json)):
  the peak RSS (VmHWM) of 3, 30, 300, and 3000 files in one process
  (copies of the 3 ansi S2 parse inputs; the binary of commit `bb082d7`,
  as in the speed check): lint 26.1 to 27.0 MiB, fix 27.5 to
  28.5 MiB (3000 / 300 files: 1.015 and 1.023). The allocator
  needs no change: the free lists give the blocks of a file to the next
  file. The json format keeps the output of each file until the end
  (214 MiB for 3000 files; `stdout_bytes` 131437810). Core issue #38 is
  not needed: VmHWM is read from `/proc`.
- G4: `cargo test --workspace --locked` passes; tree guard: 84 of 84 the
  same (local, 2 runs each). The S1 suites, the native base tests, and
  the bench check: CI on the pull request.
- Speed check ([results/S3b/speed/C13.json](../results/S3b/speed/C13.json),
  base `0b57b6cddabe`, head `bb082d76f4b0`, after the review fixes of
  round 5): 112 benchmarks, 0 slower, 0 failures; total wall time head /
  base 0.9914 (start 1.0136, parse/small 1.0005, parse/medium 0.997,
  parse/large 0.9846); head faster than sqruff on 108 of 108 pairs and
  faster than sqlfluff on 112 of 112. No benchmark is slower than the
  noise limit (harness/bench.md, "Slowdowns"), so G3.6 needs no reason.
  The start total (1.0136) is likely from the size of the binary: it
  links the lint and fix code and is 3.9% larger (16666152 to 17313664
  bytes).
- The review fixes of round 6 (after `bb082d7`) change only the Ctrl-C
  or Ctrl-D answer of `fix --check`, the visibility of 2 functions of
  `sqll_config`, and the format of 2 lines. They do not change the code
  that `parse`, `lint`, or `fix` run on a file, so the memory and speed
  records stay.

## C14: harness adapter proof

Adapter: [harness/sqll.md](../harness/sqll.md), "Adapter" and "Benchmark
adapter". The jinja as raw check (`scripts/s3b/jinja_raw_oracle.py check`,
record [results/S3b/C14-jinja-raw.json](../results/S3b/C14-jinja-raw.json)):

```text
jinja as raw check: PASS: 3422 inputs (3361 rule, 61 autofix), 3178 equal (2522 texts), 244 with a Jinja delimiter, 0 notes
```

- S1 results of sqll (local run of the 4 suites, `sqll-harness run --tool
  sqll`; `results/s1/summary.json`): dialects 2306 of 2306 exact; rules 38
  of 2527 pass (CP01, CP03, CP04; 24 with a fix check), autofix 0 of 61,
  templater 0 of 43. The parity number is 2344 of 4937 (was 2306). Each of
  the 2593 other cases is `unsupported` (`known_failures/sqll.txt`, was
  2631): rules `rule` 2476, `setting` 7 (`ignore_words_regex`), `templater`
  6 (a Jinja tag); autofix `rule` 36, `setting` 4, `templater` 21;
  templater 43 `templater`. 0 new failures, 0 unexpected passes. No autofix
  case gets a fix from sqll: the adapter stops 54 before `sqll fix` (a rule
  that sqll does not have, or a Jinja tag or setting), and sqll refuses 7 (the
  default rule set in 3, a setting in 4). Each autofix case also needs
  `sqll fix --show-lint-violations` (the second run of the suite), so
  autofix stays at 0 of 61 until the S7 sqll part (CLI parity) adds this
  option.
- CI run 42536058890 (head `c0e8c75`, all jobs pass): the report job gives
  the same summary (`results/s1/summary.json is equal to the summary`), so
  the known-failure check has 0 new failures and 0 unexpected passes. The
  sqll rule and autofix cases that run and pass: rules 38, autofix 0.
- Each sqll pass is a pass of the sqlfluff test. In the CI report job, the
  oracles with `--passes-of sqll` give `sqll rules: 2527 cases, 38 pass, 38
  of them pass in the oracle`, `sqll autofix: 61 cases, 0 pass, 0 of them
  pass in the oracle`, and `sqll templater: 43 cases, 0 pass, 0 of them pass
  in the oracle`. The job dialect-oracle (sqlfluff) gives `sqll dialects:
  2306 cases, 2306 pass, 2306 of them pass in the oracle`.
- CI run 42536058890 also passes the S2 smoke bench check against
  `results/s2/baseline.json`, the build job (the tree guard, the native base
  tests, and the jinja as raw check), and the S1 dialect suite of sqll
  (2306 of 2306).
- S2: `lint` and `fix` of sqll are `unsupported: rule ...` with no run (the
  settings select all rules), so the statuses of
  `results/s2/baseline.json` do not change.
- C14 changes no file under `crates/` (no code of the sqll binary), so it
  has no speed check (G3 rule above), and the tree guard and the native
  base tests are those of C13.

## C15: code generation interface proof

Interface: [docs/interfaces/schema.md](../docs/interfaces/schema.md). The
check of the JSON Schema output (`scripts/s3b/schema_check.py check`,
record [results/S3b/C15-schema.json](../results/S3b/C15-schema.json) and
`results/S3b/C15-schema/`):

```text
schema check: PASS: 4 schemas valid against the JSON Schema draft 2020-12 meta-schema; 8 valid examples pass and 29 invalid examples fail
```

- `sqll_schema` (Core): the description of a query, `Describe`,
  `describe_file`, the catalog, and the JSON Schema writer. `sqll_codegen`
  (S8): the stub `LiteralSelect` (an ANSI `SELECT` of literals with
  aliases); each other form gives `unsupported`.
- The check writes the record again with cargo (the ignored test
  `write_the_record` of `crates/sqll_interfaces/tests/schema.rs`), compares
  it with the committed record, and validates it with the `jsonschema`
  package (4.26.0, a new dev dependency of the harness; THIRD_PARTY.md),
  with the format check (`rfc3339-validator` 0.1.4 checks `date-time` and
  `time`; a format with no checker fails the check). CI runs it in the job
  build. `harness/tests/test_s3b_schema.py` validates the committed
  record, shows that a changed schema fails, and shows that for each
  format one invalid example fails only by its format.
- Review round 1: `Time` has no format (the RFC 3339 format `time` needs a
  time zone offset), and the new `TimeTz` has the format `time`. The stub
  refuses a comma at the end of the select clause and an integer out of
  the range of `i64`.
- Interface test (`crates/sqll_interfaces/tests/schema.rs`): 12 passed, 1
  ignored (`write_the_record`).
- G4: `cargo test --workspace --locked --no-fail-fast` passes (local: 357
  passed, 0 failed, 4 ignored; round 1: 358 passed, 0 failed, 4 ignored).
  The S1 suites, the tree guard, and the native base tests: CI on the pull
  request (see the CI run below).
- CI run 42551279130 (head `da3393c`, all jobs pass): the job
  dialect-oracle (sqlfluff) gives `sqll dialects: 2306 cases, 2306 pass,
  2306 of them pass in the oracle`; the job report gives
  `results/s1/summary.json is equal to the summary` (0 new failures, 0
  unexpected passes); the job build gives `base native tests: PASS: 162
  base tests pass in the base; sqll: 362 tests, 358 passed, 0 failed, 4
  ignored`, `tree guard: 84 of 84 inputs, 2 runs each: same output as the
  record`, and the schema check line above.
- G3: the sqll binary does not link `sqll_schema` or `sqll_codegen`, and
  C15 changes no code that it links: `cargo tree -p sqll -e normal,build`
  gives the same output as on main (0 lines with the new crates). Thus C15
  has no speed check (G3 rule above).

## C16: package ownership proof

C16 (the package ownership of the later tracks and the interface index).
Index: [docs/interfaces/README.md](../docs/interfaces/README.md).
`tracks.yml` gives `src/**` and `tests/**` of each later package to its
track (the table of C4, the S3b core design record, Q5): S4 (parser parity) `sqll_parser` and
`sqll_dialects`, S5 (rule parity) `sqll_rules`, S6 (templater parity)
`sqll_templater`, S7-sqll (CLI and config parity, the sqll part)
`sqll_cli`, S8 (code generation) `sqll_codegen`, and S10 (PL/pgSQL
bodies) `sqll_plpgsql`. The Core track keeps each other file under
`crates/` (each `Cargo.toml` and `build.rs`, the table generator of
`sqll_dialects`, the port record `crates/ported.json`, the Core packages,
and `crates/sqll_interfaces`) and `docs/decisions/s3b-*.md`.

- S10 (PL/pgSQL bodies) gets `src/**` and `tests/**` of `sqll_plpgsql`,
  not `crates/sqll_plpgsql/**` (the task text): with `**`, S10 would own
  its `Cargo.toml`, and the rule of C4 (the S3b core design record, Q5) gives each `Cargo.toml` to Core.
  The new empty package has a `Cargo.toml` (Core) and `src/lib.rs` (S10
  in the new `tracks.yml`), so the pull request has the label
  `cross-track`.
- Limit (review round 1, finding B1): the port record
  `crates/ported.json` stays a Core path, because it keeps the license and
  attribution of the ported code. `harness/tests/test_sqll_ported.py`
  needs each file under `crates/` in the record. Thus a later track that
  adds a file to its package, or that changes a ported file for the first
  time, also changes the record, and that pull request needs the label
  `cross-track` and a Core review of the record. The README
  ("Ownership") tells this, and `test_ownership.py` tests it for each
  later package.
- `ci/ownership.py` on a local merge commit of the pull request (base
  `f9c2a1f`): the base `tracks.yml` gives `Result: pass. Each changed file
  is of this track or has no owner.`; the new `tracks.yml` gives
  `crates/sqll_plpgsql/src/lib.rs: owned by S10 (another track)` and
  `Result: fail.` with no label, and `Result: pass with the label
  'cross-track'. These tracks must review the pull request: S10.` with
  the label. Each other changed file is owned by core.
- `harness/tests/test_ownership.py`: the owner of a file of each package
  (each later track for `src/` and `tests/`; core for each `Cargo.toml`,
  `build.rs`, the other files of a later package, and each file of the
  Core packages and of `crates/sqll_interfaces`), each frozen interface
  document and test is a Core path, each tracked file under `crates/` has
  its owner, and a new file of a later package with its record entry
  needs the label. `harness/tests/test_s3b_core.py` compares the table of C4 (the S3b core design record)
  with `tracks.yml`.
- `harness/tests/test_s3b_interfaces.py`: the index has the 8
  interfaces with their task, packages, document, and test; each document
  and test exists, and each document names its test; each file of
  `crates/sqll_interfaces/tests/` and of `docs/interfaces/` is in the
  index; the track of each package in the index is its owner in
  `tracks.yml`. A missing or changed row fails.
- Local: `cargo test --workspace --locked --no-fail-fast` passes (358
  passed, 0 failed, 4 ignored); the changed harness test files pass; ruff
  passes.
- CI run 42561966246 on head `1cf92f8` (before the review fixes, which
  change only tests and documents): each check run is success or skipped
  (bench-full, bench-merge, corpus-full, corpus-merge). The pull request
  has the CI run of the last head.
- G3 (speed): the sqll binary does not link `sqll_plpgsql`, and C16
  changes no code that it links: `cargo tree -p sqll -e normal,build`
  gives the same output as on main (129 lines, 0 lines with
  `sqll_plpgsql`). Thus C16 has no speed check.

## C17: exit proof

C17 (S3b exit: proof, exit record, and STATUS "S3b awaiting approval";
a task of S3b, goal at the top of this file). Exit record:
[docs/decisions/s3b-exit.md](../docs/decisions/s3b-exit.md); data
[results/S3b/exit.json](../results/S3b/exit.json) (`scripts/s3b/exit.py
--check` in the CI job build and in `harness/tests/test_s3b_exit.py`):

```text
exit check: PASS: results/S3b/exit.json: no change; state: S3b awaiting approval
```

Since the approval (section "Approval"), the state text of the check is
"S3b exit met"; no other value of the data changed.

- Exit 1 (the test harness and the benchmarks run sqll through its
  adapters): CI run 42986804942 (push on main `a77e821`, the merge of PR
  #76; 77 jobs, conclusion success). The report job gives
  `results/s1/summary.json is equal to the summary.` and the
  `--passes-of sqll` lines (rules 38 of 2527, autofix 0 of 61, templater
  0 of 43, each pass also in the oracle); the job dialect-oracle
  (sqlfluff) gives `sqll dialects: 2306 cases, 2306 pass, 2306 of them
  pass in the oracle`; the job bench-merge checks the full benchmark
  report (1120 results) against the baseline; the job build gives native
  base tests 162 of 162, tree guard 84 of 84, and the PASS line of each
  oracle check. The CI record is `results/S3b/exit-ci.json`.
- Main after `a77e821`: PR #78 and PR #80 (the conversion of the CLI
  and config tests: `harness/sqll_harness/s7_tests/`,
  `harness/tests/test_s7_tests_*.py`, `scripts/s7-tests/`,
  `results/S7-tests/`, `docs/decisions/s7-tests-*.md`,
  `status/S7-tests.md`) and PR #81 (the Names table and its test:
  `AGENTS.md`, `harness/tests/test_protocol_docs.py`) and PR #82 (the
  harness hooks of the converted CLI and config tests: the paths of the
  conversion above, `harness/sqll_harness/cli.py`, `harness/README.md`,
  `harness/not-reproduced.md`, `THIRD_PARTY.md`). These 4 pull requests
  change no file under `crates/`, `Cargo.toml`, or `Cargo.lock`; of the
  Core paths under `harness/`, they change the test
  `harness/tests/test_protocol_docs.py` and `harness/sqll_harness/cli.py`
  (`git diff --name-only a77e821 98cb57e`). CI run 43052814194 on the
  merge commit `1819a89` (head `b88898b` merged into main `98cb57e`):
  conclusion success; the job build gives native base tests 162 of 162,
  tree guard 84 of 84, the PASS line of each oracle check, and `exit
  check: PASS`; the job report gives rules 38 of 2527, autofix 0 of 61,
  templater 0 of 43, `different status: 0`, and `results/s1/summary.json
  is equal to the summary.`
- Exit 2 (the interfaces are documented): the 4 STONES interfaces map to
  the 8 rows of the interface index, each with its document and test.
- Exit 3 (after this stone, each change to the core goes through the
  Core track: the track that does S3b and owns the shared core): the probe runs `ci/ownership.py` on a pull request of
  each of the 10 tracks of `tracks.yml` that do not own the core, for
  each of 6 Core paths (an interface document, an interface test, a Core
  package, a `Cargo.toml`, a `build.rs`, `Cargo.lock`): 60 of 60 fail
  without the label `cross-track` and pass with it; the 10 control runs
  pass. Review round 2 added the closed track and the 2 active tracks to
  the 7 later tracks.
- Speed: `results/S3b/speed/C17.json`, base `319b7d6` (the exit head of
  the stone that chose the base), head `a77e821`: 112 benchmarks, 0
  slower, 0 failures; total wall time head / base 1.048 (start 1.096,
  parse/small 1.068, parse/medium 1.031, parse/large 1.043); head faster
  than sqruff on 108 of 108 pairs and faster than sqlfluff on 112 of
  112. The base binary reads no config, so `sqll-base` gives it the
  settings as options again (`legacy_options`, only for `sqll-base`;
  tests in `harness/tests/test_sqll_bench.py`).
- This task changes no file under `crates/`, `Cargo.toml`, or
  `Cargo.lock`. It changes 2 files of the harness code (Core paths):
  `harness/sqll_harness/bench/sqll.py` (`legacy_options`, only for
  `sqll-base`) and `harness/sqll_harness/verify.py` (the check
  `s3b-exit`). Thus the sqll binary of the head is that of the exit
  head.
- Local, on `1649f34` (main `7bc4cb6` merged; the tree of `108b452`;
  with the machine lock):
  `cargo test --workspace --locked --no-fail-fast` passes (358 passed, 0
  failed, 4 ignored); `pytest harness/tests`: 2779 passed, 133 skipped
  (tools that this machine does not have; CI sets `SQLL_REQUIRE_TOOLS`);
  `speed-check report --task C17 --check`: up to date.
- Local, review round 2 (with the machine lock; no change under
  `crates/`): `pytest harness/tests`: 2779 passed, 133 skipped;
  `scripts/s3b/exit.py --check`: PASS; `ruff check` and `ruff format
  --check`: no problem.
- Local, review round 3 (with the machine lock; no change under
  `crates/`): `pytest harness/tests`: 2780 passed, 133 skipped (1 new
  test); `scripts/s3b/exit.py --check`: PASS; `ruff check` and `ruff
  format --check`: no problem.
- Review round 1 of PR #79: each name in the exit record and in this
  section has its goal (AGENTS.md, "Names").
- Review round 2 of PR #79: the exit record has fewer names, and each
  name that stays has its full goal; the exit head is the merge of PR
  #76 (not the merge of the last task); the table "Tasks" has the row of
  PR #81; the probe has each track other than core; `exit.py` says that
  the version check compares only the hash of the dialect tables.
- Review round 3 of PR #79: the exit record names the 2 harness code
  files of this task and each path that main changed after `a77e821`;
  the section "Each S3b bullet" of the exit record points to
  `bullets[].tasks` of `results/S3b/exit.json` and to the table "Tasks"
  (a test checks that each such task is a row of the table); the code
  comments of this task give the goal with each name.
- Review round 4 of PR #79: main `98cb57e` (PR #82) merged into the
  branch; the exit record and this section give the 4 pull requests
  after `a77e821`, the paths of PR #82, and CI run 43052814194 on the
  merge with main `98cb57e` as the proof. Local (with the machine lock;
  no change under `crates/`): `pytest harness/tests` on the merged
  tree: 2805 passed, 136 skipped, 1 failed (the record had
  the pull request numbers and the CI run id outside code; now they are
  in code, as the commit ids, and `harness/tests/test_s3b_exit.py`
  passes); `scripts/s3b/exit.py --check`: PASS; `ruff check` and `ruff
  format --check`: no problem.

## Approval

Approved (orchestrator under the standing delegation of the human owner,
2026-11-11; CONSTITUTION.md, section 5). An independent agent checked the
stone on main `7f98014` (the merge of PR #79, the exit task C17: S3b exit:
proof, exit record, and STATUS "S3b awaiting approval"; a task of S3b,
goal at the top of this file) in a temporary worktree, and found no
blocking gap.

- CI on main: run 43071390211 at `7f98014`: conclusion success, 77 of 77
  jobs success. The job build gives `exit check: PASS: results/S3b/exit.json:
  no change; state: S3b awaiting approval` (the state text of the exit
  check before this approval; now "S3b exit met"), native base tests 162
  of 162, sqll 358 passed, 0 failed, 4 ignored, `tree guard: 84 of 84
  inputs`, and the PASS line of the tree, source map, crawl, config,
  rules, cli, jinja as raw, and schema checks. The CI run at the exit
  head, 42986804942 at `a77e821`, is success with 77 of 77 jobs, and its
  report job has the recorded lines. On the last head of PR #79 (run
  43062734890), each of the 67 check runs is success or skipped, and the
  Ownership check is success. Review round 4 of PR #79 approved the work
  (4 rounds; the reviewer and the fixer were different agents).
- Local, with the machine lock, the sqlfluff submodule at `0348222`:
  `scripts/setup` and `scripts/build-sqll`: OK (no Python: 0 calls during
  cargo, no pyo3). `scripts/s3b/exit.py --check`: PASS, no change (it runs
  the ownership probe again). Native base tests: 162 of 162; sqll: 362
  tests, 358 passed, 0 failed, 4 ignored. Tree guard: 84 of 84, the output
  of the record. Tree check, schema check: PASS. CLI oracle: PASS, 144
  scenarios. `pytest harness/tests` with `SQLL_REQUIRE_TOOLS=1`: 2942
  passed. `sqll-harness run --tool sqll`: dialects 2306 of 2306 exact and
  2306 with no unparsable segment, rules 38 of 2527, autofix 0 of 61,
  templater 0 of 43; each number agrees with the exit record and
  `results/S3b/exit.json`.
- Each bullet of S3b (goal at the top of this file) in STONES.md. Each
  task name below is a task of S3b (goal at the top of this file), and
  its goal is in parentheses:
  - The lossless tree with the sqlfluff tree format: C6 (typed segment
    kinds from the frozen dialect tables), C7 (lossless syntax tree and
    the conversion from the parser tree), C9 (frozen parse interface:
    lexer to parser to tree, and `sqll parse` output from the tree), C10
    (typed view of the tree), the tree guard, and the tree check.
  - The source map: C8 (source map: `TemplatedFile` as the frozen
    templater interface, raw templater, source ranges of the tree): 20000
    of 20000 random files and 54 of 54 templater fixtures as sqlfluff.
  - The frozen interfaces: the 4 STONES interfaces map to the 8 rows of
    [docs/interfaces/README.md](../docs/interfaces/README.md), each with a
    document and a test in `crates/sqll_interfaces/tests/`;
    `test_s3b_interfaces.py` checks the index.
  - The binary skeleton: C11 (config skeleton and its use in `sqll
    parse`), C13 (CLI skeleton: lint, fix, rules, dialects, and the
    output formats), C14 (harness adapters: `sqll lint` and `fix` in the
    test harness and the benchmarks); [harness/sqll.md](../harness/sqll.md).
  - One package for each part:
    [docs/decisions/s3b-core.md](../docs/decisions/s3b-core.md), Q5.
- Exit 1 (the test harness and the benchmarks run sqll through its
  adapters): the CI jobs report and bench-merge run sqll. The benchmark
  adapter fails closed on lint and fix with "unsupported"
  ([harness/sqll.md](../harness/sqll.md)). Exit 2 (the interfaces are
  documented): as above. Exit 3 (after this stone, each change to the core
  goes through the Core track): `tracks.yml` keeps the interfaces, each
  `Cargo.toml` and `build.rs`, `Cargo.lock`, and `crates/sqll_interfaces`
  as Core paths; the probe gives 60 of 60 failures without the label
  `cross-track`, 60 of 60 passes with it, and 10 control runs that pass.
- G3 (speed: each command is as fast as reasonably possible and has a
  benchmark of sqlfluff, sqruff, and sqll; sqll is faster than sqlfluff on
  each benchmark, not slower than sqruff on any benchmark, and faster than
  sqruff on the total; a change that makes a benchmark slower gives the
  reason): `results/S3b/speed/C17.json` compares the base `319b7d6` and the
  head `a77e821` on 112 benchmarks: 0 slower than the noise limit; sqll is
  faster than sqlfluff on 112 of 112 and faster than sqruff on 108 of 108
  pairs. No file under `crates/`, `Cargo.toml`, or `Cargo.lock` changed
  after `a77e821`.
- G4 (verification first: each behavior has an automated test, one
  command runs all tests and benchmarks with machine-readable output, and
  each known failure is in a list): CI and the local runs show 0 new
  failures.
- The stone does not weaken a goal of CONSTITUTION.md or an exit rule.
  The one gap that the check found (not blocking): this file and STATUS.md
  showed C17 (S3b exit: proof, exit record, and STATUS "S3b awaiting
  approval"; a task of S3b, goal at the top of this file) "in review".
  This approval changes them.
