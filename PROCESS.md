# sqll Process

This document tells agents how to do the work in STONES.md.

## Roles

- **Orchestrator:** starts and stops the tracks and the other agents. It
  does not write code.
- **Planner:** divides a stone into tasks. Each task is one pull request.
- **Author:** does one task and opens one pull request.
- **Reviewer:** examines the pull request and writes findings. It does not change the code.
- **Fixer:** changes the code for the findings. Usually the author does this.

Each agent starts with new context. Use a Workflow script to run the cycle when one is available.

## Cycle for each task

1. The author opens a pull request.
2. CI runs the tests and the benchmarks. For a pull request that changes
   only documents, CI runs only the changes, image, and lint jobs.
3. A reviewer writes findings. There is one review round.
4. If there are findings, the fixer changes the code and pushes. A new
   review round occurs only if a test or a CI check fails after the fix.
5. Before the merge, a different agent (the reviewer or the merge step)
   checks the fix diff against the findings. This is not a new round.
6. Merge when CI passes and the reviewer approves or step 5 finds each
   finding fixed. The short status line of the pull request (rule 5) is
   in the pull request itself.

## Rules

1. A task is smaller than a stone. A reviewer must be able to examine it well.
2. CI is the main gate. Do not merge when CI fails, even with an approval.
3. An agent must not approve its own changes.
4. Use one review round (Cycle, steps 3 to 5). Use as little human
   supervision as possible. The approval of a stone and of
   a decision that STONES.md or a stop rule gives to a human (for example
   the S3 base) comes from the human owner, or from the orchestrator by the
   standing delegation (CONSTITUTION.md, section 5). Ask the human owner
   only for: a change to CONSTITUTION.md, a change of the pinned sqlfluff
   version, an item that the standing delegation keeps for the human owner,
   and a blocker that only a human can remove (for example an account
   setting). Do not continue past such a decision before it is approved.
5. Request of the human owner (2026-12-18): each pull request adds one
   short line to the status file of its track (task, pull request,
   result). It makes no other change to the status file, except a change
   that a test, an exit rule, or a decision record needs, or that corrects
   a false statement. The orchestrator keeps the STATUS.md index short.
6. The human owner, or the orchestrator by the standing delegation
   (CONSTITUTION.md, section 5), approves each completed stone. A stone
   starts only when each stone that it needs is approved (STONES.md,
   "Needs:").
7. A false pass that only a mutated or invented fixture shows (no fixture of
   the pinned sqlfluff version has the pattern) does not block a merge if
   `harness/not-reproduced.md` records it or a fail-closed check covers it.
   It blocks a merge if a pinned fixture has the pattern or the oracle does
   not agree on a pinned case. A missing or false record, or a false claim
   in a document, also blocks a merge.
8. If `sqll-harness bench compare` flags a benchmark of a change as slower,
   the pull request body must give the reason (G3.6, `harness/bench.md`,
   "Slowdowns").

## Tracks

Stones that do not need each other run in parallel, one track for each.

1. A track does one stone, or one part of a split stone (for example
   `S7-tests`). The Core track (`core`) does S3b.
2. Each track has its own branches (`claude/<track>` or
   `claude/<track>-<topic>`, in lowercase, for example `claude/s9-corpus`),
   and its own git worktree for each open pull request. A track can have
   more than one open pull request when they change different files (for
   example one rule each). Keep each pull request small: one rule, one
   helper, or one fix. `tracks.yml` gives the branches of each track.
3. `tracks.yml` gives the paths that each track owns. The `Ownership` CI
   check fails a pull request that changes a path of another track, unless
   the pull request has the label `cross-track`. Then the owning track must
   review it. A branch that is not in `tracks.yml` gets the Core track rules.
   The check uses the `tracks.yml` of the base branch.
4. The Core track owns the shared tree and interfaces, the harness core,
   the CI workflow files, `ci/`, `scripts/`, and the protocol files
   (CONSTITUTION.md, PROCESS.md, STONES.md, STATUS.md, `tracks.yml`). Other
   tracks ask for a Core change with an issue.
5. Hot files: STATUS.md is a short index. Each track writes only its own
   status file `status/<track>.md` (for example `status/S9.md`), its CI
   matrix entries in `ci/matrix.d/<track>.json`, and its results in
   `results/<track>/`. The Core track writes `status/S3b.md`,
   `ci/matrix.d/core.json`, and `results/S3b/`. The old `results/s1/` and
   `results/s2/` stay. The Core track also writes the velocity log
   `results/velocity/` (Velocity).
6. Merge the newest main into the branch only if it has a conflict or if
   main changed a file that the pull request also changes. Then push and
   wait for CI on that head. CI must pass on the head that merges. If the
   CI push run on main fails after a merge, fix main first: no other pull
   request merges while it fails.
7. Do only one long local run at a time on a machine (for example a full
   `scripts/verify` or `scripts/bench`). Take the machine lock:
   `flock /tmp/sqll-machine.lock scripts/verify`. Else CI is the proof.
8. One orchestrator starts and stops the tracks. It is the only editor of
   PROCESS.md, STONES.md, and the STATUS.md index. It makes these changes
   in Core track pull requests.

## Velocity

Request of the human owner (2026-12-18): track the speed of the work and
what each feature costs. `scripts/velocity` keeps the log in
`results/velocity/`.

1. After each batch of merges, the orchestrator runs `scripts/velocity
   backfill`: one record for each merged pull request that has no record
   (size, time open, reviews, and the passing rule, autofix, and templater
   cases before and after). `scripts/velocity log <PR>` writes the record
   of one pull request again.
2. After each workflow run, the orchestrator runs `scripts/velocity tokens
   <run folder>` (the tokens of each agent, by feature and task).
3. The Core track owns `results/velocity/` (`tracks.yml`). Only a Core
   track pull request on a branch `claude/core-velocity-<tag>` changes it,
   and that pull request changes only `results/velocity/`. Thus the track
   pull requests do not change it and have no conflict in it. It needs no
   review round, because it changes only the log.
4. `scripts/velocity report` sums the log by feature and by week.
