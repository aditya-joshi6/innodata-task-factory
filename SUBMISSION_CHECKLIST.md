# Submission checklist (Track 1)

Status keys: **DONE** (satisfied now), **TODO** (needs a person), **GAP** (the current code does not fully satisfy it; see section 2).

Results from run `dev1` (`runs/dev1/REPORT.md`): 12 ideas, 7 tasks built, 7/7 pass nop = 0.0 and oracle = 1.0, all on the first verify attempt, mutation scores 0.75 to 1.0, $5.87 model cost.

Source of requirements: "Innodata AI Hackathon - Participant Submission Process and Guidelines.pdf" (4 pages). Checked against the code in `factory/` and the outputs in `tasks/` and `runs/dev1/` as of 2026-12-06 late evening.

## 1. Requirement mapping

### Track 1 scope

| # | Requirement (guidelines) | Where satisfied | Status |
|---|---|---|---|
| 1 | Automated pipeline, not hand-crafted tasks | `python3 -m factory all`; `factory/cli.py` | DONE |
| 2 | Feature development or behaviour change, not bug fixes | Propose prompt constraint 1 (`factory/propose.py`); all 12 ideas in `runs/dev1/candidates.json` are new APIs or opt-in flags | DONE for dev1 ideas. No automatic check (see G13) |
| 3 | Tasks start from an unmodified real commit | `templates/Dockerfile` fetches exactly `base_commit`; no pre-patching | DONE |
| 4 | All existing tests pass at that commit | `repo.baseline`: 2434 pass twice, 0 fail, 25 skipped (`work/baseline-cf19179.json`, REPORT.md) | DONE with assumptions A2 (~31,000 `test_stress_*` cases excluded) and A2b (`less` added to the image for 24 pager tests) |
| 5 | Pipeline runs on a local clone at a chosen starting commit | `repo.prepare_clone` clones to `work/click`, checks out the hash | DONE |
| 6 | 5 distinct, substantively different tasks from one repo | 7 tasks in 7 different categories; primary 5: option-exclusive-with, group-command-sections, command-aliases, default-map-key-normalization, prompt-max-attempts | DONE |
| 7 | One of the three starter repos | pallets/click | DONE |

### Commit and language

| # | Requirement | Where | Status |
|---|---|---|---|
| 8 | Real, recent, stable commit (release tag ideal) | tag `8.5.1` | DONE |
| 9 | Builds and passes its suite at that commit | baseline | DONE (A2) |
| 10 | Full 40-char hash in `task.toml` under `base_commit` | `package.task_toml` writes `[metadata] base_commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"` | DONE (checked: all 7 task.toml files carry the full hash). Note: it sits under `[metadata]`, not at top level, because Harbor's TaskConfig only accepts free-form keys there |
| 11 | Generated features must not exist upstream | `repo.exists_upstream` + upstream commit list in prompt; manual check vs `origin/main@08b803c` found no overlap | DONE for dev1. Weak for common-word symbols (G8) |
| 12 | Tasks use the repo's own language, deps and test runner | Python 3.12, `pip install -e .`, pytest 9.0.2 (matches `uv.lock`) | DONE |

### Harbor package

| # | Requirement | Where | Status |
|---|---|---|---|
| 13 | Harbor 0.25.x | Harbor 0.25.0 installed; task.toml fields checked against `harbor/models/task/config.py` (schema 1.4, `org/name` task name, valid enums) | DONE for the run; `harbor lint` exits 1 on every task with a `[shared-verifier]` warning (G0) |
| 14 | `instruction.md`, only file visible to solver | `package.write_task`; Harbor mounts `tests/` and `solution/` only for verify and oracle | DONE |
| 15 | `solution/` reference implementation as a patch | `solution/solution.patch` + `solve.sh` | DONE |
| 16 | `tests/` with feature tests, regression list, runners | `tests/feature/`, `pass_to_pass.json`, `test.sh`, `grade.py`, `harbor_collect.py` | DONE |
| 17 | `tests/fail_to_pass.json` and `tests/pass_to_pass.json` | `package.write_task` | DONE |
| 18 | `environment/` Dockerfile building the repo at the commit | `templates/Dockerfile` | DONE |
| 19 | `task.toml` with repo details, base commit, licensing | `[metadata] repo, base_ref, base_commit, license = "BSD-3-Clause"` | DONE |

### Validation matrix

| # | Requirement | Where | Status |
|---|---|---|---|
| 20 | nop: reward 0.0, feature tests fail, regression tests pass | `harbor_check.harbor_run` checks reward and `pass_to_pass.failed == 0`; `runs/dev1/validation.json` | DONE: 7/7 |
| 21 | oracle: reward 1.0 | `harbor_check.harbor_run`; `runs/dev1/validation.json` | DONE: 7/7 |
| 22 | Reward rule: any regression fail → 0; else share of feature tests | `templates/grade.py` | DONE |
| 23 | Null reward = environmental crash | `grade.py` writes 0.0 when pytest produced no results | GAP (G7, minor) |
| 24 | Exact harbor commands | README section 4; `harbor_check.py` uses `run -p -a -k 1 -o --no-delete -y` | DONE |

### Submission deliverables

| # | Deliverable | Where | Status |
|---|---|---|---|
| 25 | Runnable source code, clean repo, setup and run instructions | `factory/`, `factory.toml`, `README.md` | GAP: repo has no commits and no `.gitignore` (G3); DinD caveat (G10) |
| 26 | Sample outputs: inspectable task packages tagged to starting commit | `tasks/click@8.5.1-cf19179/<id>/` + `base_commit` in each task.toml | DONE (7 packages). Optional: also create a git tag in the submission repo, e.g. `tasks-click-8.5.1-cf19179` |
| 27 | Validation evidence: test logs | `runs/<run>/harbor-jobs/*/{nop,oracle}/` (Harbor logs, pytest.log, grade.json) | DONE, once `runs/` is committed (G3) |
| 28 | Execution metrics | `REPORT.md`, `summary.json`, `llm_calls.json` (seconds, cost, turns) | DONE. Note the 10,353 s model-time figure is inflated by laptop sleep; README explains |
| 29 | Failure cases | `REPORT.md` "Failure cases" (failed verify attempts, abandoned ideas, rejected ideas), `runs/<run>/tasks/*.error.json` | DONE. The REPORT section is empty for dev1 (every task passed first time); the 4 pipeline failures found tonight are in TECHNICAL.md section 9 |
| 30 | Documented manual fixes | docs/TECHNICAL.md section 9 (stress-test hang, missing pager, mutation-runner bug, lint warning) | DONE |
| 31 | Mutation testing (strongly recommended) | `factory/mutate.py`; per-task score in task.toml, REPORT.md "Surviving mutants" | DONE: scores 0.75 to 1.0 after the runner fix; 7 surviving mutants listed |
| 32 | Technical explanation: design, assumptions, reused components, models, variation | `docs/TECHNICAL.md` sections 2 to 6 | DONE |
| 33 | Walkthrough demo video, end to end | `docs/DEMO_SCRIPT.md` | TODO: record and upload |
| 34 | Idea submission deck | `docs/DECK.md` + `docs/architecture.png` | TODO: paste into template, fill team name and leader |

### Rules

| # | Rule | Where | Status |
|---|---|---|---|
| 35 | Declare all tools and models | docs/TECHNICAL.md section 8, README section 7, task.toml `models` | DONE. Confirm whether any other assistant was used while building (add it if so) |
| 36 | Security scope: no vulnerabilities, no malicious code, no tests needing network or real credentials | Prompt constraint 4 (offline, deterministic); pipeline tests run with `--network none`, so any network-dependent test would fail verification | DONE |
| 37 | API keys in environment variables | `ANTHROPIC_API_KEY` or Claude login; nothing stored in repo | DONE. Check `runs/*/llm/*.md` contain no keys before pushing |
| 38 | Team of 1 to 4 | | TODO: confirm on portal |

## 2. Gaps found in the current code

Ordered by how much they could cost at judging. None of these require changing generated outputs by hand; each is a pipeline or template fix, or a documentation note.

**G0. `harbor lint` fails on every task (`factory/package.py`, `[verifier] environment_mode = "shared"`).** `runs/dev1/validation.json` shows return code 1 with `[shared-verifier] Verifier shares the agent sandbox; set verifier.environment_mode = "separate"`. A judge who runs `harbor lint` sees 7 failures. The decision to keep `shared` is defensible (the verifier must grade the agent's edits in `/app`) and is now documented in README section 5 and TECHNICAL.md sections 2 and 9. Do not switch to `separate` tonight without testing: in separate mode the verifier would likely not see the agent's changes and oracle would score 0. Mention the warning in the portal text so it reads as a decision, not an oversight.

**G1. [FIXED 22:13, all 7 tasks repackaged and revalidated 7/7] Regression-test restore can be bypassed through git state (`factory/templates/test.sh`, line 11).** `git checkout base -- tests/` trusts the `base` tag, which lives in the same repository the solver controls. A solver can commit edited tests and run `git tag -f base`, and the verifier will then restore the edited tests. Fix: restore by the full hash, which is content-addressed, and ignore replace refs:
```bash
GIT_NO_REPLACE_OBJECTS=1 git checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 -- tests/
```
(render the hash into test.sh from `cfg.base_commit`, like the Dockerfile). Low effort, closes a reward-hacking path that a judge testing "test suite integrity" might try.

**G2. [FIXED 22:13, same revalidation] New files planted by the solver are not removed (`templates/test.sh`).** `git checkout` restores tracked files but leaves untracked ones. A solver could add `/app/conftest.py`, `tests/<subdir>/conftest.py`, `pytest.ini`, `tox.ini` or `setup.cfg` with pytest hooks that rewrite outcomes, and pytest will load them. `-o addopts=""` neutralises only `addopts`. Fix: before running pytest, `git clean -fdq -- tests/` (then copy the feature tests in) and `rm -f conftest.py pytest.ini tox.ini setup.cfg` if they do not exist at base (click 8.5.1 has none of these at the root), and `git checkout <hash> -- pyproject.toml` if the solution patch does not touch it. The environment is `environment_mode = "shared"` and the agent runs as root, so a determined solver can still alter site-packages; that residual risk is standard for SWE-bench-style verifiers and should be listed under limitations (already in TECHNICAL.md section 10).

**G3. [FIXED: committed and pushed to github.com/aditya-joshi6/innodata-task-factory] The repository is not submission-ready.** `git status` shows no commits; `factory/`, `factory.toml`, `runs/`, `work/` are untracked and there is no `.gitignore`. `work/` holds a full click clone (an embedded git repo), the attempt worktrees and a venv; it must not be committed. `runs/` and `tasks/` must be committed (they are the evidence). `factory/__pycache__/` should be ignored. Suggested `.gitignore`:
```
work/
__pycache__/
*.pyc
runs/*/.llm_calls.lock
```

**G4. Quality gates record but do not reject (no impact on dev1).** `build.build_task` packages a task even when the mutation score stays below `min_mutation_score` (0.6) after strengthening, and `write_instruction` packages it even when the fairness review still lists gaps (`final_fair = false`). The docs now say so honestly. In dev1 all 7 tasks scored at least 0.75 and all passed review, so nothing to do now.

**G5. Harbor validation failures are not auto-replaced.** `cmd_build` counts a task as done when it is packaged. `cmd_validate` runs afterwards and does not trigger a rebuild. If a task fails nop or oracle, someone has to run `build --only <next id>` and `validate --only <id>` by hand. The deck and docs avoid claiming otherwise.

**G6. [MITIGATED: `--tasks-dir` lets each run write its own folder; dev2 used runs/dev2/packages] `tasks/` can contain stale packages (checked: fine for dev1).** `tasks_dir` is shared across runs, and `validate` validates every folder in it, while `report` only lists tasks built in the current run. If earlier dev runs packaged other ideas, the submission folder will hold more than the 5 reported tasks, some possibly unvalidated. Checked: `tasks/click@8.5.1-cf19179/` holds exactly the 7 tasks in REPORT.md plus VALIDATION.md.

**G7. [FIXED 23:00: no results file -> no reward -> Harbor null; verified with a simulated crash; 7 tasks revalidated 7/7] Crash yields 0.0, not null (`templates/grade.py`).** If pytest never writes `results.json` (container crash, timeout), every test counts as not passing and the reward is 0.0. The guidelines say a null reward indicates an environment crash. Fix: if the results file is missing or empty, exit non-zero without writing `reward.txt`, so Harbor reports null. Minor.

**G8. Novelty check is weak for ordinary words (`repo.exists_upstream`).** It flags a symbol only if it appears on `main` and not at base. Symbols such as `section`, `check`, `examples`, `separator` already appear in click's source at the base commit, so the check cannot detect an upstream feature with those names. I checked by hand: the 28 commits between `cf19179` and `origin/main@08b803c` (2026-11-16) add none of the 12 ideas. Say this in the docs (done) rather than claim the automatic check proves it.

**G9. Stray files can leak into the solution patch (`build._extract`) (checked: clean for dev1).** The patch is `git diff` of everything except `tests/`, with all untracked files added as intent-to-add. Scratch files the agent leaves at the repo root (notes, debug scripts) become part of `solution.patch`. Quick check before submitting:
```bash
grep '^+++ b/' tasks/click@8.5.1-cf19179/*/solution/solution.patch | grep -v 'src/click\|CHANGES.md\|docs/'
```
Checked: the 7 patches touch only `src/click/*`, `CHANGES.md` and `docs/*.md`. I also grepped the 7 instructions for "pytest", "test file" and "hidden test": no hits.

**G10. [FIXED 22:50: docker cp instead of bind mounts; verified from inside a docker:cli container, 13/13 f2p and 2434/2434 p2p] Judges' "standardized Docker environment" (`factory/sandbox.py`).** The pipeline bind-mounts host temp dirs (`-v <tmpdir>:/work`, `-v factory/templates:/harness`). If judges run the pipeline inside a container that uses the host Docker socket, those paths do not exist on the host and every test run returns empty results, so baseline would report 0 tests. README section 1 states the requirement. If time allows, a one-line mitigation is to tell judges to mount the repo at the same absolute path and set `TMPDIR` inside it. Also, `all` without `--run` always proposes a fresh set of ideas, so a judge rerun produces different tasks than the samples; that is expected for a factory but worth one sentence in the portal text.

**G11. Excluded stress tests are not checked against the solution.** `-k "not test_stress_"` applies to the solution runs too, so a patch that broke a stress case would pass. None of the dev1 ideas touch stream lifecycle code, so the risk is low; it is listed as assumption A2.

**G12. Minor reproducibility points.** `python:3.12-slim` is a floating tag and pytest's dependencies are not pinned; the image fetches from GitHub at build time. Fine for the judging window. Pinning the image digest is a one-line change in `templates/Dockerfile` if wanted.

**G14. Repair, strengthening and replacement paths are not shown in the evidence.** All 7 tasks passed on the first attempt, so REPORT.md "Failure cases" is empty and no `repair-*` or `strengthen-*` calls appear in `runs/dev1/llm/`. The docs say so. If a judge asks, the code paths are `build.build_task` (repair, strengthen) and `cli.cmd_build` (replacement).

**G13. No feature-vs-bugfix gate.** Only the prompt enforces it. Manual review of the final 5 instructions is the control; record it in TECHNICAL.md section 9.

Optional improvement: set `[verifier] network_mode = "no-network"` in `package.task_toml`. Harbor 0.25 supports it (`PhaseNetworkPolicyConfig`), and it would demonstrate offline grading rather than assert it. Only do this if a validation rerun fits in the time left.

## 3. Human TODOs before the portal closes (in order)

About 1 h 40 min left at the time of writing. Estimated total: about 1 h 15 min, leaving slack.

| # | Task | Owner | Est. |
|---|---|---|---|
| 2 | Skim the 5 primary `instruction.md` files for bug-fix framing or anything odd (G13) | anyone | 10 min |
| 3 | Add `.gitignore` (G3: `work/`, `__pycache__/`, `*.pyc`, `runs/*/.llm_calls.lock`). Check `runs/dev1/llm/` and `runs/dev1/build-logs/` for API keys or personal paths you do not want public (`grep -rn "sk-ant\|ANTHROPIC_API_KEY=" runs/`). Commit factory/, factory.toml, README.md, docs/, SUBMISSION_CHECKLIST.md, tasks/, runs/. Push to the submission repo. Optionally tag `tasks-click-8.5.1-cf19179` | anyone | 10 min |
| 4 | Record the demo video following docs/DEMO_SCRIPT.md (warm the Docker cache first) | presenter | 20 min |
| 5 | Upload the video; put the link in DECK.md slide 10 and the portal | presenter | 5 min |
| 6 | Paste DECK.md text and `docs/architecture.png` into the IDEA SUBMISSION template; remove the Track 2 draft text (synthetic images, multimodal) on every slide; fill team name and leader; export PDF | anyone | 20 min |
| 7 | Submit on the portal: repo link, deck PDF, video link, team details. Mention in the notes: 7/7 tasks pass nop/oracle; `harbor lint` shared-verifier warning is deliberate; stress tests excluded (A2) | team lead | 10 min |

Steps 2, 3 and 6 can run in parallel with 4 and 5 if two people are available.
