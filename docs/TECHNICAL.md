# task-factory: technical explanation

Innodata AI Hackathon, Track 1 (Coding Task Factory). This document covers design decisions, core assumptions, reused components, model choices, the task variation strategy, validation and integrity measures, known limitations, and the declared tools and models. It describes what the code in `factory/` does at the time of submission.

## 1. What the pipeline does

Input: a public repository and a release commit (`factory.toml`). We use `pallets/click` at tag `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

Output: Harbor 0.25 task directories under `tasks/click@8.5.1-cf19179/`, plus run evidence under `runs/<run>/`.

Stages (`python3 -m factory all`, or one stage at a time):

| Stage | Module | What happens |
|---|---|---|
| baseline | `repo.py`, `sandbox.py` | Clones click, checks that tag `8.5.1` resolves to the configured 40-character hash, builds the task Docker image, runs the upstream suite twice in it. Tests that pass both times become regression candidates. Result cached in `work/baseline-cf19179.json`. |
| propose | `propose.py` | One model call proposes 12 features across 8 variation categories. Each idea carries rules, public API, distinctive symbols, files and a test plan. A novelty check drops ideas whose symbols appear on upstream `main` but not at the base commit. |
| select | `propose.py` | Greedy ordering for diversity: distinct categories first, text overlap (Jaccard) at most 0.3 with every idea already chosen. The output is an ordered list of all eligible ideas, so a failed build is replaced by the next idea. |
| build | `build.py` | Per idea: an agentic Claude Code session implements the feature and writes a new test file in a fresh git worktree. The pipeline extracts the patch, verifies it in Docker, and feeds failures back to the same session for up to 2 repair rounds. |
| mutation test | `mutate.py` | Up to 12 deterministic mutants of the added library lines. If the feature tests kill fewer than 60%, the agent is asked once to strengthen the tests only. |
| instruction | `build.py` | One model writes `instruction.md` from the idea, the patch and the tests. A second model lists test assertions a solver could not derive from the text. Up to 2 revise rounds. |
| package | `package.py` | Writes the Harbor directory: instruction, task.toml, Dockerfile, solution, tests, fail_to_pass/pass_to_pass lists. |
| validate | `harbor_check.py` | `harbor run -a nop` (expect 0.0 and no regression failures) and `harbor run -a oracle` (expect 1.0) per task, plus `harbor lint`. |
| report | `report.py` | `REPORT.md` and `summary.json`: validation matrix, failure cases, surviving mutants, model cost. |
| remutate | `cli.py` | Optional. Reruns mutation testing on already built tasks and repackages them. No model calls. |

## 2. Design decisions

**One base image, shared by the pipeline and Harbor.** `factory/templates/Dockerfile` is rendered once per run. The pipeline runs all its own test checks in an image built from that file, and the same text ships as `environment/Dockerfile` in every task. What the pipeline verified is what Harbor builds.

**The image contains only the base commit.** The Dockerfile runs `git fetch --depth 1 origin <base_commit>`, checks it out, removes the remote and tags the commit `base`. No later upstream history is in the container, so a solver cannot read the future of the repository from git.

**The verifier restores upstream tests.** Before running pytest, `tests/test.sh` restores `tests/` and `pyproject.toml` from the full base-commit hash (not a tag, which the solver could move; `GIT_NO_REPLACE_OBJECTS=1` blocks git replace refs). It then runs `git clean -fdx -- tests/` to delete files the solver added there, such as a nested `conftest.py`, and removes root `conftest.py`, `pytest.ini`, `tox.ini` and `setup.cfg` if they do not exist at the base commit. A solver who edits, deletes or shadows an existing test is graded against the original suite. Then it copies the hidden feature test file in, runs the whole suite once, and grades.

**Per-test outcomes, not exit codes.** `harbor_collect.py` is a 30-line pytest plugin that writes `{node_id: passed|failed|skipped}` to JSON. A failure in setup, call or teardown counts as failed. `grade.py` applies the rule from the guidelines: any `pass_to_pass` test not passing gives 0.0, otherwise the reward is the share of `fail_to_pass` tests that pass. The verifier writes `reward.txt` and a `grade.json` with the failing node ids.

**fail_to_pass is measured, not declared.** For each candidate, the pipeline runs the feature tests at the base commit, runs the full suite with the solution, and runs the feature tests a second time with the solution. A test is `fail_to_pass` only if it passed in both solution runs and did not pass at base. A task needs at least 3. Feature tests that already pass at base move into `pass_to_pass`.

**The agent works in a git worktree, the pipeline owns the patch.** Claude Code edits a detached worktree at the base commit. The pipeline then reverts any changes to existing files under `tests/`, deletes stray new test files, and builds the solution patch from `git diff` excluding `tests/`. The feature test file is stored separately. Rejected if the patch does not touch `src/`.

**Repair feeds the real failure back.** When Docker verification fails, the problems (patch does not apply, broken regression tests by node id, failing or flaky feature tests, too few fail-to-pass tests, and the pytest output tail) go back to the same Claude Code session via `--resume`, so the agent keeps its context.

**Mutation testing is deterministic.** No model is involved. Operators work on single added lines: comparison flips, `and`/`or` swap, `True`/`False` swap, `in`/`not in`, `is`/`is not`, negated `if`/`elif`/`while` conditions, `return X` to `return None`, statement deletion, and dropping a `raise`. Mutants that do not compile are skipped. The selection is seeded by task id so reruns pick the same mutants. All mutants run in one container. A mutant is killed if any `fail_to_pass` test stops passing, or if its test run hits the 120 s timeout. A mutant whose patch does not apply, or whose run produces no results file, is excluded from the score rather than counted as killed (see section 9, fix 3).

**Strengthening cannot change the solution.** If the mutation score is below 0.6, the agent gets the list of surviving mutants and may only add or tighten tests. The new tests are accepted only if the solution patch is byte-identical, full Docker verification passes again, and the mutation score does not drop.

**The instruction writer sees the tests, a different model audits it.** The writer gets the idea, the patch and the tests so it can state every name, default and exact message the tests check. It is told not to mention tests or include code. `claude-sonnet-5-5` then reads the instruction and the tests and lists anything a careful solver could not derive. Gaps go back to the writer for revision, up to 2 rounds.

**The verifier shares the agent's container.** `task.toml` sets `[verifier] environment_mode = "shared"`. The verifier has to grade the code the agent left in `/app`, which is the setup the guidelines' nop/oracle matrix assumes: nop leaves `/app` untouched, oracle patches it, and the same `test.sh` grades both. `harbor lint` flags this with a `[shared-verifier]` warning and exits 1. We accept the warning. `test.sh` limits what a solver can do to the grading by restoring the upstream tests first.

**Failures are recorded, not hidden.** A task that fails after repairs gets `<id>.error.json`, the build moves to the next idea, and `REPORT.md` lists every failed verify attempt, every abandoned idea and every surviving mutant.

## 3. Core assumptions

- **A1. Starting commit.** `8.5.1` is a release tag of click. The pipeline stops if the tag does not resolve to the configured hash. The baseline found 2434 tests passing in both runs, 0 failing, 25 skipped.
- **A2. Stress tests are excluded from the regression set.** `tests/test_stream_lifecycle.py` contains about 31,000 parametrized `test_stress_*` cases, roughly 92% of the 33k collected tests. In a 2-CPU container one of them hangs and the set takes more than an hour. Every pytest invocation (baseline, verification, mutation runs, `test.sh`) passes `-k "not test_stress_"`. All functional tests in that file and every other file stay in `pass_to_pass`. The statement "all existing tests pass at the base commit" holds for this filtered suite. The stress tests exercise stream lifecycle under load, which none of the generated features touch.
- **A2b. `less` in the image.** Click's 24 `echo_via_pager` tests call a real pager. `python:3.12-slim` has none, so they failed. The Dockerfile installs `less`. This is an environment dependency of the upstream suite, not a change to the repository.
- **A3. Flaky tests.** A test that does not pass in both baseline runs is excluded from `pass_to_pass`. A feature test that does not pass in both solution runs fails verification.
- **A4. Features are opt-in.** The proposal prompt requires new behaviour to be opt-in or backward compatible, so every existing test passes unchanged. Verification enforces it: any regression failure with the solution applied sends the task to repair. This rules out features that change a default.
- **A5. Network.** Pipeline-side test runs use `docker run --network none`. The verifier needs nothing outside the image and `/tests`. The image build needs network to fetch the base commit from GitHub. `task.toml` sets `network_mode = "public"` for the environment, so the solver agent has network during its run. Tests never need it.
- **A6. Feature, not bug fix.** The proposal prompt requires new functionality or a deliberate behaviour change. The pipeline has no automatic classifier for this; we reviewed the 12 proposals by hand (all are new APIs or new opt-in flags).
- **A7. Novelty.** Each idea lists 1 to 4 distinctive new symbols. `exists_upstream` runs `git grep -F` for each symbol on `origin/main` and at the base commit. A symbol present on main but absent at base drops the idea. The prompt also lists the subject of every upstream commit after the base. We also checked by hand against `origin/main` at `08b803c` (2026-11-16, 28 commits after the base): none of the 12 ideas appear in the upstream changelog or source.

## 4. Reused components

| Component | Role |
|---|---|
| Harbor 0.25.x | Task format, environment build, nop and oracle agents, verifier execution |
| pytest 9.0.2 | Test runner for click; our plugin hooks `pytest_runtest_logreport` |
| Docker | Base image, isolated test runs, mutation runs |
| git | Clone, `worktree` per attempt, `diff` for patches, `apply` in containers, `grep` for novelty |
| Claude Code CLI | Headless agent with file and shell tools (`Read, Edit, Write, Glob, Grep, Bash`), JSON output with cost and session id, `--resume` for repair |
| uv | Python 3.12 venv with pytest for the agent's own test runs; Harbor installation |

Everything else (selection, verification logic, mutation operators, grading, packaging, reporting) is our code, about 1,500 lines of standard-library Python.

## 5. Model choices

| Use | Model | Why |
|---|---|---|
| Propose 12 ideas | `claude-opus-5-5` | Needs to read a repository outline and changelog and write precise rules. One call per run, so cost is small. |
| Implement, repair, strengthen | `claude-opus-5-5` via Claude Code agent | Multi-step edit and test loop in a real checkout. The stronger model needs fewer repair rounds. |
| Write and revise instruction.md | `claude-opus-5-5` | Must state every tested detail without leaking test code. |
| Fairness review | `claude-sonnet-5-5` | A different model from the writer, so the audit does not share the writer's blind spots. Cheaper, and the job is a bounded comparison. |

The backend is the `claude` CLI, so it runs with either a Claude login or `ANTHROPIC_API_KEY`. Every prompt and reply is saved under `runs/<run>/llm/`, and model, duration, cost and turns per call go to `llm_calls.json`.

## 6. Task variation strategy

The guidelines require 5 tasks that differ in behaviour, rules or interactions. We get there in three steps.

**Categories.** The proposer must spread 12 ideas over 8 categories, each a different part of click:

| Category | Part of click |
|---|---|
| param-type | how a raw string is converted and validated (`types.py`) |
| option-semantics | how an Option or Argument gathers, combines or constrains values |
| help-and-usage | help pages, usage lines, error messages |
| command-structure | groups, subcommand lookup, aliasing, chaining |
| context-and-defaults | Context settings, `default_map`, envvar resolution |
| testing-utilities | `CliRunner` and `Result` |
| terminal-ui | prompt, confirm, echo, style, progress |
| shell-completion | completion candidates |

**Selection.** `select()` sorts ideas by difficulty (medium, hard, easy), then in a strict pass takes one idea per category as long as its token-set Jaccard overlap with every chosen idea is at most 0.3. A relaxed pass allows repeat categories with the same overlap limit. Remaining ideas go at the end. The build stage walks this list until 5 tasks are packaged.

**Reference run `dev1`.** 12 ideas, none rejected. Build order:

1. `option-exclusive-with` (option-semantics): `Option(exclusive_with=...)` for mutually exclusive options
2. `group-command-sections` (help-and-usage): `Command(section=...)` groups subcommands under help headings
3. `command-aliases` (command-structure): `Command(aliases=[...])` resolved by groups and shown in help
4. `default-map-key-normalization` (context-and-defaults): `default_map` keys match with dashes or underscores
5. `prompt-max-attempts` (terminal-ui): `prompt(max_attempts=...)` aborts after N invalid answers
6. `bytesize-param-type` (param-type), 7. `result-check-exit-code` (testing-utilities), 8. `choice-completion-help` (shell-completion), then `option-multiple-separator`, `group-prefix-matching`, `key-value-param-type`, `command-examples-section` as reserves.

The first five touch different code paths (option validation, help formatting, command resolution, default lookup, interactive input) and need different kinds of tests (usage errors, rendered help text, invocation routing, config precedence, simulated stdin).

Result: 7 tasks were built and validated. The primary five are build-order items 1 to 5 above, one per category. `bytesize-param-type` and `result-check-exit-code` ship as extra samples, in two more categories. All 7 passed verification on the first attempt, so the repair loop, the test-strengthening step and the replacement logic did not trigger in this run.

## 7. Validation and integrity

| Check | Where | What it proves |
|---|---|---|
| Baseline twice | `repo.baseline` | Upstream suite passes at the base commit; flaky tests excluded |
| Feature tests at base | `build.verify` | Each `fail_to_pass` test fails without the feature |
| Full suite with solution | `build.verify` | No regression; every feature test passes |
| Feature tests rerun with solution | `build.verify` | Feature tests are not flaky |
| Minimum 3 fail_to_pass | `build.verify` | Enough signal for partial credit |
| Repair loop (max 2) | `build.build_task` | Automated fixes, logged as failure cases |
| Mutation testing | `mutate.py` | Feature tests detect deliberately broken implementations |
| Fairness review | `build.write_instruction` | Tested behaviour is stated in the instruction |
| Harbor nop | `harbor_check` | Reward 0.0 and zero regression failures on the untouched repo |
| Harbor oracle | `harbor_check` | Reward 1.0 with the reference patch |
| Crash → null reward | `templates/grade.py` | If pytest produces no results file, no reward is written, so Harbor reports null (the spec's "environmental crash") instead of 0.0 |
| harbor lint | `harbor_check.lint` | Output stored in `validation.json` |
| Upstream test restore | `templates/test.sh` | Solver edits to existing tests have no effect |
| Solve test | `scripts/solve_eval.py` | A different model solves 7/7 tasks from `instruction.md` alone: the instructions are sufficient |
| Integrity check | `scripts/integrity_check.py` | Planted conftest, edited conftest and moved-tag cheats score 0.0; two of them scored 1.0 before hardening |
| Docker-out-of-Docker run | `sandbox._docker` | Verification works inside a container using the host Docker socket (`docker cp`, no bind mounts) |
| Shallow image, no remote | `templates/Dockerfile` | No future upstream history visible to the solver |

Mutation results (score, killed/total, each mutant with file, line, operator and killer tests) are stored in the per-task state, summarised in `task.toml` (`mutation_score`) and `REPORT.md`.

## 8. Declared tools and models

- Claude Code CLI 2.x, headless (`claude -p --output-format json`), models `claude-opus-5-5` and `claude-sonnet-5-5`, as described in section 5.
- Claude Code (interactive) was used to help write the pipeline code and this documentation.
- Harbor 0.25.x, Docker, git, uv, Python 3.12 (`python:3.12-slim`), pytest 9.0.2.
- No other models, datasets or external services.

## 9. Manual interventions

The guidelines ask for documented manual fixes. Generated task files are not edited by hand; when something was wrong we changed the pipeline and regenerated. Problems found during the reference run `dev1` and how they were fixed. Each one was a pipeline or template fix followed by regeneration or re-scoring; none was a hand edit to a generated task.

| # | Problem | Symptom | Fix |
|---|---|---|---|
| 1 | One `test_stress_*` case in `tests/test_stream_lifecycle.py` hangs in a 2-CPU container; the ~31,000 stress cases take over an hour | Baseline never finished | Added `-k "not test_stress_"` to every pytest call (baseline, verification, mutation, `test.sh`). Assumption A2 |
| 2 | 24 `echo_via_pager` tests failed at the base commit | `python:3.12-slim` has no pager | Added `less` to `templates/Dockerfile`. Assumption A2b |
| 3 | Mutation runner bug: the command was `timeout 120 OUT=... python -m pytest`. `timeout` treated the env assignment as the program name, so pytest never ran and every mutant counted as killed | False mutation scores of 1.0 | Export `OUT` first and call `timeout 120 env <pytest command>`. A mutant whose run produces no results is now excluded from the score instead of counted as killed. Re-scored all 7 tasks with `python3 -m factory remutate` (no model calls); real scores are 0.75 to 1.0 |
| 4 | `harbor lint` warns `[shared-verifier]` and exits 1 on every task | Lint not clean | Kept `environment_mode = "shared"` on purpose (section 2). Documented here and in the README |
| 5 | Verifier could be gamed: restore by the movable `base` tag, planted `conftest.py` not removed | Found in review; `scripts/integrity_check.py` later showed these cheats scoring 1.0 on all 7 tasks | `test.sh` restores by full hash with `GIT_NO_REPLACE_OBJECTS=1`, cleans `tests/`, removes non-base pytest config files. All 7 tasks repackaged and revalidated 7/7; cheats now score 0.0 |
| 6 | Pipeline used bind mounts | Would return empty test results when run inside a container on the host Docker socket | `docker cp` in and out of each container. Verified from inside a `docker:cli` container |
| 7 | `grade.py` wrote 0.0 when pytest produced no results | Spec says a crash is a null reward | No results file → no reward file → Harbor null. Verified with a simulated crash; 7 tasks revalidated 7/7 |
| 8 | With the hard difficulty profile, the proposer (no tools) wrote fake tool calls instead of JSON | `KeyError: 'id'`, run aborted (`runs/dev3-hard-failed-propose/`) | Proposer validates the reply shape and retries up to 2 more times with an explicit "no tools, JSON only" reminder |
| 9 | `--config factory-hard.toml` (relative path) made the project root relative, so `git worktree add` failed for every idea | `runs/dev3-hard/all.log`: 0/5 built | `Config.load` resolves the config path. The hard-profile batch was not rerun before the deadline; difficulty remains the main open limitation |

The REPORT.md "Failure cases" section is empty for `dev1` because every task passed verification on its first attempt. The four problems above were found by the pipeline's own checks (baseline, Docker verification, mutation results that looked too good) before the final run.

## 9b. Repeatability

A second run from scratch with one command (`python3 -m factory all --run dev2 --jobs 5 --tasks-dir runs/dev2/packages`) took 8 minutes and $4.42. It proposed a new set of 12 ideas and built 5 tasks; 5/5 pass the Harbor matrix, all on the first verification attempt, with mutation scores from 0.727 to 1.0 (`runs/dev2/REPORT.md`). Combined with `dev1`: 12/12 tasks pass.

## 10. Known limitations

- **Difficulty.** A fresh `claude-sonnet-5-5` agent given only `instruction.md` solved all 7 submitted tasks (reward 1.0 each, `docs/solve_eval.json`). The instructions are complete, but the tasks are not hard for a current frontier agent. The proposer is asked for 40 to 250 lines touching 1 to 3 files; harder tasks would need a higher size target, features that cut across several modules, and a difficulty gate that rejects tasks a reference solver passes on the first try. This is the main next step.
- **Mutation threshold does not reject tasks.** Below 0.6 the pipeline asks for stronger tests once. If the score stays low, the task is still packaged with its score recorded in `task.toml` and `REPORT.md`. In `dev1` every task scored 0.75 or higher, so this path did not trigger.
- **Fairness review does not reject tasks.** If gaps remain after 2 revise rounds, the task is packaged and `README.md` says "gaps remain". In `dev1` all 7 instructions passed review.
- **Surviving mutants.** 7 mutants survived across the 7 tasks, mostly `return None` and statement deletions (listed in REPORT.md). Some may be behaviour-equivalent; we did not classify them by hand.
- **Harbor validation failures are not replaced automatically.** The build stage replaces ideas that fail Docker verification. A task that builds but then fails `harbor run` stays in the matrix as failing; rerun `build --only <next id>` by hand.
- **Novelty check is symbol based.** It catches an upstream feature that introduced the same identifier. Common words (`section`, `check`, `separator`, `examples`) already exist at the base commit, so for those ideas the check passes without proving anything; the manual changelog review in A7 covers them for this run.
- **Feature-vs-bug-fix is enforced by prompt and human review only.**
- **Verifier hardening, residual risk.** The verifier closes the tag-move and planted-conftest routes (see section on the verifier). The environment is `shared` and the agent runs as root, so a determined solver could still modify site-packages or the Python install; that is the standard residual risk of SWE-bench-style in-container verifiers.
- **The implementing agent runs on the host** with Bash allowed, scoped to the worktree by its working directory but not sandboxed.
- **Image reproducibility.** `python:3.12-slim` is a floating tag and pytest's own dependencies are not pinned.
- **Runtime.** Model calls dominate. In `dev1` the proposal took a few minutes and the 7 builds ran in parallel in about 2 minutes. `llm_calls.json` reports 10,353 s of model time, inflated because the laptop slept during the proposal call.
- **Reruns produce different tasks.** `all` without `--run` starts a new run directory and proposes new ideas. The model output is not deterministic, so a rerun gives a different task set; the `dev1` packages are the reference sample.
