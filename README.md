# task-factory

An automated pipeline that reads the `pallets/click` repository at a fixed release commit and produces Harbor 0.25 task packages for feature-development work. Each package holds a written requirement, a reference patch, hidden feature tests, the upstream regression suite, and a Dockerfile that rebuilds the repository at the starting commit.

Innodata AI Hackathon, Track 1 (Coding Task Factory).

| | |
|---|---|
| Repository | https://github.com/pallets/click |
| Starting commit | release tag `8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| Task language / runner | Python 3.12 (`python:3.12-slim`), pytest 9.0.2 (same version as the repo's `uv.lock`) |
| Task format | Harbor 0.25.x |
| Generator | Claude Code CLI in headless mode (`claude -p`): `claude-opus-5-5` for proposing, implementing and writing instructions, `claude-sonnet-5-5` for the fairness review |

More detail: [docs/TECHNICAL.md](docs/TECHNICAL.md) (design, assumptions, models, validation), [docs/architecture.svg](docs/architecture.svg) (diagram), [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) (requirement mapping).

## 1. Requirements

The pipeline itself is standard-library Python, so the host needs no `pip install`. You need these tools on the host:

| Tool | Version | Used for |
|---|---|---|
| Python | 3.11 or newer (uses `tomllib`) | runs the pipeline |
| Docker | daemon running, a few GB free disk | base image, test runs, Harbor environments |
| git | any recent | clone, worktrees, patches |
| uv | any recent | creates the local Python 3.12 venv the implementing agent tests with; installs Harbor |
| Harbor CLI | 0.25.x | `uv tool install "harbor==0.25.*"` (or `pip install "harbor==0.25.*"`) |
| Claude Code CLI | recent 2.x | `npm install -g @anthropic-ai/claude-code`, then `claude login`, or set `ANTHROPIC_API_KEY` |

Network access is needed on the host to clone click from GitHub and to build the task image (the Dockerfile fetches the base commit). Test runs inside the pipeline use `docker run --network none`.

The pipeline must run on a host where Docker bind mounts resolve to the same paths the pipeline sees: a normal Linux or macOS machine with Docker. If you run it inside a container that talks to the host's Docker socket, `-v <tmpdir>:/work` mounts point at the host filesystem and the test runs return no results. See "Known limitations" in docs/TECHNICAL.md.

Check the setup:

```bash
python3 --version          # >= 3.11
docker info > /dev/null && echo docker ok
harbor --version           # 0.25.x
claude --version
uv --version
```

## 2. Run the pipeline

From the repository root:

```bash
# Full pipeline in a new run directory: baseline -> propose -> build -> validate -> report
python3 -m factory all

# Or stage by stage, reusing one named run directory
python3 -m factory baseline              --run demo   # build image, run upstream suite twice
python3 -m factory propose               --run demo   # 12 ideas + build order
python3 -m factory build                 --run demo   # build until 5 tasks are packaged
python3 -m factory validate              --run demo   # harbor nop + oracle on every task
python3 -m factory report                --run demo   # runs/demo/REPORT.md + summary.json
python3 -m factory remutate              --run demo   # rerun mutation testing only (no model calls)

# Rebuild or revalidate specific tasks
python3 -m factory build    --run demo --only option-exclusive-with
python3 -m factory validate --run demo --only option-exclusive-with
```

Flags: `--run NAME` picks `runs/NAME` (default: `runs/latest`), `--new` starts a fresh timestamped run, `--only ID ...` restricts to task ids, `--force` rebuilds the baseline image. `all` without `--run` always starts a new run directory, so it proposes a fresh set of ideas.

Settings live in `factory.toml` (repository, commit, number of tasks and candidates, repair rounds, mutation threshold, models).

Run time. In the reference run `dev1`, the proposal call took a few minutes, the 7 task builds ran in parallel in about 2 minutes, and each Harbor nop or oracle pass took about 11 seconds per task. (`llm_calls.json` shows 10,353 s of model time; that number is inflated because the laptop slept during the proposal call.) Reported model cost for the whole run: $5.87 over 22 model calls.

`python3 -m factory remutate --run NAME [--only ID ...]` reruns mutation testing on built tasks and repackages them, without calling a model.

## 3. What it produces

```
tasks/click@8.5.1-cf19179/              # tagged with the starting release and commit
  VALIDATION.md                         # copy of the run's REPORT.md
  <task-id>/
    instruction.md                      # the only file the solver sees
    task.toml                           # [metadata] base_commit, repo, license, category, counts, mutation score
    README.md                           # one-paragraph summary for reviewers
    environment/Dockerfile              # python:3.12-slim + click at the base commit, pytest 9.0.2
    solution/solve.sh                   # git apply /solution/solution.patch
    solution/solution.patch             # reference implementation (src/ only, no tests)
    tests/test.sh                       # verifier entry point
    tests/grade.py                      # reward rule from the guidelines
    tests/harbor_collect.py             # pytest plugin: per-test outcomes to JSON
    tests/feature/test_feature_*.py     # hidden feature tests
    tests/fail_to_pass.json             # feature test node ids
    tests/pass_to_pass.json             # upstream regression node ids

runs/<run>/
  candidates.json, selection.json       # proposed ideas and build order
  tasks/<id>.json, <id>.error.json      # per-task state: attempts, problems, mutation results, review rounds
  llm/NNN-<tag>.prompt.md / .reply.md   # every model prompt and reply
  llm_calls.json                        # model, seconds, cost, turns per call
  harbor-jobs/<task>/{nop,oracle}/      # raw Harbor output and logs
  validation.json                       # rewards, grade details, harbor lint output
  REPORT.md, summary.json               # validation matrix, failure cases, surviving mutants

work/                                   # scratch: click clone, attempt worktrees, venv, baseline json (not part of the submission)
```

## 4. Reproduce the validation matrix by hand

These are the exact commands from the hackathon guidelines. Run them on any generated task:

```bash
TASK=tasks/click@8.5.1-cf19179/<task-id>
OUT=/tmp/harbor-check

harbor run -p "$TASK" -a nop    -k 1 -o "$OUT/nop"    --no-delete -y   # expect reward 0.0
harbor run -p "$TASK" -a oracle -k 1 -o "$OUT/oracle" --no-delete -y   # expect reward 1.0
```

Read the result:

```bash
find "$OUT/nop"    -path '*verifier/reward.txt' -exec cat {} \;   # 0.0
find "$OUT/oracle" -path '*verifier/reward.txt' -exec cat {} \;   # 1.0
find "$OUT/nop"    -path '*verifier/grade.json' -exec cat {} \;   # pass_to_pass.failed must be 0
```

`grade.json` lists totals and the failing node ids for both test sets. For `nop` the expected result is reward 0.0 with `pass_to_pass.failed == 0`: feature tests fail and every regression test passes. `python3 -m factory validate` runs the same two commands for every task and checks both conditions.

To check that the regression tests cannot be gamed, edit any file under `tests/` inside the container before the verifier runs. `test.sh` restores the upstream test files and `pyproject.toml` by the full base-commit hash (with `GIT_NO_REPLACE_OBJECTS=1`), deletes any files the solver added under `tests/`, and removes root `conftest.py`/`pytest.ini`/`tox.ini`/`setup.cfg` that do not exist at the base commit.

## 5. Results (reference run `dev1`)

Full report: `runs/dev1/REPORT.md` (also copied to `tasks/click@8.5.1-cf19179/VALIDATION.md`). Machine-readable: `runs/dev1/summary.json`, `runs/dev1/validation.json`.

Baseline at `cf19179`: 2434 upstream tests pass in both runs, 0 fail, 25 skipped, after excluding the `test_stress_*` cases (docs/TECHNICAL.md, assumption A2).

12 ideas proposed, 7 tasks built, 0 abandoned. All 7 passed Docker verification on the first attempt and all 7 pass the Harbor matrix. The first five rows are the primary set, one per category; the last two are extra samples.

| task id | category | fail_to_pass | pass_to_pass | nop | oracle | mutation score (killed/total) | verify attempts | instruction fair |
|---|---|---|---|---|---|---|---|---|
| `option-exclusive-with` | option-semantics | 21 | 2434 | 0.0 | 1.0 | 1.0 (12/12) | 1 | yes |
| `group-command-sections` | help-and-usage | 13 | 2434 | 0.0 | 1.0 | 0.909 (10/11) | 1 | yes |
| `command-aliases` | command-structure | 13 | 2434 | 0.0 | 1.0 | 0.75 (9/12) | 1 | yes |
| `default-map-key-normalization` | context-and-defaults | 30 | 2434 | 0.0 | 1.0 | 0.917 (11/12) | 1 | yes |
| `prompt-max-attempts` | terminal-ui | 15 | 2434 | 0.0 | 1.0 | 0.917 (11/12) | 1 | yes |
| `bytesize-param-type` | param-type | 93 | 2434 | 0.0 | 1.0 | 0.909 (10/11) | 1 | yes |
| `result-check-exit-code` | testing-utilities | 15 | 2434 | 0.0 | 1.0 | 1.0 (10/10) | 1 | yes |

- Harbor matrix: 7/7 tasks give nop = 0.0 with 0 regression failures and oracle = 1.0. About 11 s per pass.
- Mutation testing: scores 0.75 to 1.0; 7 surviving mutants, listed in REPORT.md.
- Model cost: $5.87 reported by Claude Code for 22 calls (1 propose, 7 implement, 7 instruction, 7 review).
- `harbor lint` exits 1 on every task with one warning, `[shared-verifier]`. We keep `environment_mode = "shared"` on purpose; see docs/TECHNICAL.md section 2.
- Problems found and fixed in the pipeline during the run (none were hand edits to task files): docs/TECHNICAL.md section 9.

## 6. Repository layout

```
factory/            pipeline source (cli, repo, propose, build, mutate, package, harbor_check, report, sandbox, llm)
factory/templates/  Dockerfile, test.sh, grade.py, harbor_collect.py, solve.sh copied into each task
factory.toml        configuration
docs/               TECHNICAL.md, DECK.md, DEMO_SCRIPT.md, architecture.svg/png
tasks/              generated task packages
runs/               run evidence
```

## 7. Declared tools and models

Claude Code CLI (headless) with `claude-opus-5-5` and `claude-sonnet-5-5`; Harbor 0.25.x; Docker; git (worktrees, apply, diff); uv; pytest 9.0.2; Python 3.12 slim image. Claude Code was also used as a coding assistant while writing this pipeline and its documentation. Full list in docs/TECHNICAL.md section 8.

## License

Generated tasks contain code derived from pallets/click (BSD-3-Clause), recorded in each `task.toml`. 
