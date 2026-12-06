# Idea submission deck: slide text

One section per slide of the official template ("Innodata | IDEA SUBMISSION"), in the same order. Replace the template's draft text completely; it mentions synthetic images and multimodal evaluation, which belong to Track 2. We are Track 1 only.

---

## Slide 1: Title

- **Team Name:** Sev0
- **Team Leader Name:** Naman Gupta
- **Problem Statement:** Track 1, Coding Task Factory. Build a pipeline that reads a real repository at a fixed commit and produces validated feature-development tasks in Harbor format.

---

## Slide 2: Brief about the idea

task-factory turns one repository commit into finished benchmark tasks with no hand editing.

- Input: `pallets/click` at release 8.5.1 (`cf19179`), a config file, and a Claude Code login.
- A model proposes 12 feature ideas across 8 parts of click; the pipeline picks the 5 most distinct.
- A Claude Code agent implements each feature and its tests in an isolated git worktree.
- The pipeline proves each task in Docker: tests fail before, pass after, no regressions, no flakes.
- Mutation testing checks that the tests catch broken implementations.
- Output: Harbor 0.25 packages. Reference run: 7 tasks built, 7/7 pass `nop = 0.0` and `oracle = 1.0`, for $5.87 in model cost.

---

## Slide 3: Opportunity

**How it differs**
- Tasks are new features that do not exist upstream, so they cannot be memorised from the repo's history. The task image holds only the base commit.
- Every task is checked by execution, not by reading: fail-before, pass-after, flake rerun, Harbor nop and oracle.
- Test quality is measured. Deterministic mutants of the reference solution must be caught by the feature tests.

**How it solves the problem**
- One command runs everything: `python3 -m factory all`.
- Failures repair themselves first (failing tests and logs go back to the same agent session), and then the next idea takes the slot.
- A second model audits each instruction against the hidden tests, so tested behaviour is stated in the task text.

**USP**
- Same Dockerfile for pipeline checks and for Harbor, so what we verified is what judges run.
- Regression tests cannot be gamed: the verifier restores upstream tests before grading.
- Every model prompt, reply and dollar is logged per run.

---

## Slide 4: List of features

- 8 variation categories: param types, option semantics, help output, command structure, context and defaults, test utilities, terminal UI, shell completion
- Diversity selection: one category per task, text overlap at most 0.3
- Novelty check against upstream `main` (git grep of new symbols)
- Agentic implementation with automatic repair (up to 2 rounds)
- Measured fail_to_pass and pass_to_pass lists, 2-run flake filter
- Deterministic mutation testing with a 0.6 kill threshold and a tests-only strengthening step
- Instruction writer plus independent fairness reviewer
- Harbor nop and oracle validation, harbor lint
- Run report: validation matrix, failure cases, surviving mutants, model cost

Visual: the 12 proposed ideas, grouped by category (from `runs/dev1/candidates.json`):

| Category | Idea |
|---|---|
| option-semantics | `Option(exclusive_with=...)`, `Option(separator=",")` |
| help-and-usage | `Command(section=...)`, `Command(examples=...)` |
| command-structure | `Command(aliases=[...])`, `Group(allow_prefix_match=True)` |
| context-and-defaults | `default_map` key normalisation |
| terminal-ui | `prompt(max_attempts=...)` |
| param-type | `click.ByteSize`, `click.KeyValue` |
| testing-utilities | `Result.check()` |
| shell-completion | `Choice(choice_help=...)` |

---

## Slide 5: Process flow

Paste `docs/architecture.png`. Caption:

baseline (Docker, suite x2) → propose (12 ideas) → select (5 distinct) → per task: implement → extract patch → verify in Docker → repair loop → mutation test → instruction + fairness review → package → Harbor nop/oracle → report

---

## Slide 6: Wireframes (CLI output and report)

There is no GUI. The interface is the CLI and the generated report. Paste these two blocks as screenshots or monospace text.

Terminal (shape of the real log lines):

```
$ python3 -m factory build --run dev1
[..] run dir: runs/dev1
[..] === building option-exclusive-with [option-semantics]
[..] llm[implement-option-exclusive-with] model=claude-opus-5-5 tools=yes
[..] [option-exclusive-with] verify attempt 1: OK
[..] [option-exclusive-with] mutation score 1.0 (12/12)
[..] llm[review] model=claude-sonnet-5-5 tools=no
[..] packaged tasks/click@8.5.1-cf19179/option-exclusive-with
$ python3 -m factory validate
[..] harbor nop    option-exclusive-with: reward=0.0 expected=0.0 PASS
[..] harbor oracle option-exclusive-with: reward=1.0 expected=1.0 PASS
```

Lines follow the real log format (`runs/dev1/build-logs/`). If verification fails, the log shows `verify attempt 1: FAIL (...)`, a `repair-<id>` model call, and the next attempt.

REPORT.md (one row per task):

```
| task                          | category             | f2p | p2p  | nop | oracle | mutation     |
| option-exclusive-with         | option-semantics     | 21  | 2434 | 0.0 | 1.0    | 1.0 (12/12)  |
| group-command-sections        | help-and-usage       | 13  | 2434 | 0.0 | 1.0    | 0.909 (10/11)|
| command-aliases               | command-structure    | 13  | 2434 | 0.0 | 1.0    | 0.75 (9/12)  |
| default-map-key-normalization | context-and-defaults | 30  | 2434 | 0.0 | 1.0    | 0.917 (11/12)|
| prompt-max-attempts           | terminal-ui          | 15  | 2434 | 0.0 | 1.0    | 0.917 (11/12)|
| bytesize-param-type (extra)   | param-type           | 93  | 2434 | 0.0 | 1.0    | 0.909 (10/11)|
| result-check-exit-code (extra)| testing-utilities    | 15  | 2434 | 0.0 | 1.0    | 1.0 (10/10)  |
```

---

## Slide 7: Architecture

Paste `docs/architecture.png` (or the right half: the task package box). Three layers:

- **Orchestrator:** Python CLI (`factory/`), standard library only, config in `factory.toml`
- **Generator:** Claude Code CLI, headless. Opus for proposing, implementing and writing; Sonnet for review
- **Execution:** Docker image of click at the base commit, shared by pipeline checks and Harbor; Harbor 0.25 runs nop and oracle

Task package: `instruction.md`, `task.toml` (with `base_commit`), `environment/Dockerfile`, `solution/solution.patch`, `tests/` (feature tests, fail_to_pass.json, pass_to_pass.json, test.sh, grade.py).

---

## Slide 8: Technologies

- Python 3.11+ (pipeline), Python 3.12 slim image (tasks)
- pytest 9.0.2, plus a 30-line result-collector plugin
- Docker, git worktrees, git apply/diff
- Harbor 0.25.x
- Claude Code CLI: `claude-opus-5-5`, `claude-sonnet-5-5`
- uv

---

## Slide 9: Estimated cost

- Actual run `dev1`: $5.87 total for 7 tasks, 22 model calls (Claude Code's reported cost)
- Proposal: one call, $1.29
- Per task: about $0.65 (implement + instruction + review)
- Wall clock: proposal a few minutes; 7 builds in parallel about 2 minutes; Harbor about 11 s per nop or oracle pass
- Compute: one laptop or VM with Docker, 2 CPUs and 4 GB per task container
- No paid services besides model usage

---

## Slide 10: Deliverables

- Runnable source: `factory/`, `factory.toml`, README with setup and run steps
- Sample outputs: 7 Harbor task packages in `tasks/click@8.5.1-cf19179/` (5 primary, one per category, plus 2 extra)
- Validation evidence: `runs/dev1/REPORT.md`, Harbor job logs, model logs, mutation results, 4 documented pipeline fixes
- Technical explanation: `docs/TECHNICAL.md`
- Walkthrough video: <<FILL: video link>>
- Results: 7/7 tasks pass nop = 0.0 and oracle = 1.0; mutation scores 0.75 to 1.0; all passed verification on the first attempt

---

## Slide 11: Thank you

Keep the template slide as is.
