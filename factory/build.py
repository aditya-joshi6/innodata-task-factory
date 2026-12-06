"""Stage 2: turn one feature idea into a verified task.

implement (agent) -> extract patch + tests -> verify in Docker -> repair loop
-> write instruction -> fairness review -> mutation test (-> strengthen tests)
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import mutate, sandbox
from .config import Config
from .llm import LLM
from .util import extract_json, git, log, run, write_json

IMPLEMENT = """You are working in a git checkout of `{name}` at release {base_ref}. Implement the \
following feature as a maintainer would for an upstream pull request.

# Feature: {title}
{summary}

## Behaviour rules
{rules}

## Public API
{api}

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, \
type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the \
unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/{test_file}` with {n_tests} focused tests that pin down every rule \
above, including edge cases and exact error messages. Tests must be deterministic and offline; \
prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified \
library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src {python} -m pytest -q -p no:cacheprovider tests/{test_file}`
   and the full suite:
   `PYTHONPATH=src {python} -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
"""

REPAIR = """The independent Docker verification of your change failed. Fix it.

{problems}

Remember: do not modify existing tests; feature tests go in `tests/{test_file}` and must fail on the \
unmodified library and pass with your change. Re-run the tests, then summarise in 3 lines."""

STRENGTHEN = """Mutation testing shows your feature tests miss some deliberately broken versions of \
your implementation. Each line below was changed in the library and ALL feature tests still passed:

{survivors}

Add or tighten tests in `tests/{test_file}` so these broken versions would be caught (unless a \
mutant is truly behaviour-equivalent; then ignore it). Do NOT change the library code. Run the \
feature tests again, then summarise in 3 lines."""

INSTRUCTION = """Write `instruction.md` for a coding task. A capable engineer (or AI agent) will \
receive ONLY this document plus the repository `{name}` checked out at {base_ref}. They must \
implement the feature so that hidden tests pass. They will not see the reference patch or tests.

Requirements for the document:
- Start with a `# <title>` heading and a short motivation paragraph (the user problem).
- Then a precise "Requirements" section: every public name, parameter, signature, default, \
behaviour rule, edge case, and the EXACT text of every error/output message that the tests check.
- A "Constraints" section: keep existing behaviour and tests passing; do not rename existing APIs.
- Optionally 1-2 short usage examples.
- Do NOT mention the hidden tests, test file names, the reference solution, or how grading works. \
Do NOT include implementation code or tell them which lines to change (naming the module where \
the API lives is fine).
- Be complete but concise (roughly 300-700 words).

# Feature idea
{idea}

# Reference implementation (diff)
```diff
{patch}
```

# Hidden tests (for coverage only; do not copy them)
```python
{tests}
```

Return ONLY the markdown document."""

REVIEW = """You are auditing a coding task for fairness. Below is the task statement given to the \
solver, and the hidden tests used to grade it. List every behaviour a test asserts that a careful \
solver could NOT derive from the statement (e.g. a name, signature, default, message text, ordering, \
or edge case that is missing or contradicts the statement). Ignore test helper details.

# Statement
{instruction}

# Hidden tests
```python
{tests}
```

Return ONLY JSON: {{"fair": true|false, "gaps": ["..."]}}"""

REVISE = """Revise this task statement so that it fully specifies the following gaps found by a \
reviewer, without mentioning tests or giving implementation code. Return ONLY the full revised markdown.

# Gaps
{gaps}

# Current statement
{instruction}"""


class BuildError(Exception):
    pass


def _venv(cfg: Config) -> Path:
    v = cfg.work / "venv"
    py = v / "bin" / "python"
    if not py.exists():
        run(["uv", "venv", "-q", "--python", cfg.env["python_version"], str(v)])
        run(["uv", "pip", "install", "-q", "--python", str(py), f"pytest=={cfg.env['pytest_version']}"])
    return py


def _worktree(cfg: Config, task_id: str) -> Path:
    wt = cfg.work / "attempts" / task_id
    if wt.exists():
        git(cfg.clone_dir, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(wt, ignore_errors=True)
    wt.parent.mkdir(parents=True, exist_ok=True)
    git(cfg.clone_dir, "worktree", "add", "-q", "--detach", str(wt), cfg.base_commit)
    return wt


def _extract(wt: Path, test_file: str) -> tuple[str, str]:
    """Return (solution patch excluding tests/, feature test source). Reverts edits to existing tests."""
    git(wt, "checkout", "HEAD", "--", "tests/")          # undo any edits to upstream tests
    for p in git(wt, "ls-files", "--others", "--exclude-standard", "tests/").split():
        if Path(p).name != test_file:
            (wt / p).unlink()
    tf = wt / "tests" / test_file
    if not tf.exists():
        raise BuildError(f"agent did not create tests/{test_file}")
    git(wt, "add", "-A", "-N", ".")                      # intent-to-add so new src files show in diff
    patch = git(wt, "diff", "HEAD", "--", ".", ":(exclude)tests")
    git(wt, "reset", "-q")
    if "src/" not in patch:
        raise BuildError("solution patch does not touch src/")
    return patch, tf.read_text()


def verify(cfg: Config, baseline: dict, patch: str, test_file: str, tests_src: str) -> dict:
    feature = {test_file: tests_src}
    base_res, base_log = sandbox.run_tests(cfg, [], feature, targets=f"tests/{test_file}")
    sol_res, sol_log = sandbox.run_tests(cfg, [patch], feature)
    sol_res2, _ = sandbox.run_tests(cfg, [patch], feature, targets=f"tests/{test_file}")
    prefix = f"tests/{test_file}::"
    feature_ids = sorted(t for t in sol_res if t.startswith(prefix) and not t.endswith("<collection>"))
    problems = []
    if "PATCH FAILED" in sol_log:
        problems.append("The solution patch does not apply cleanly to the base commit.")
    broken = [t for t in baseline["passed"] if sol_res.get(t) != "passed"]
    if broken:
        problems.append(f"{len(broken)} existing tests fail with your change, e.g.:\n" + "\n".join(broken[:15]))
    feat_fail = [t for t in feature_ids if sol_res.get(t) != "passed" or sol_res2.get(t) != "passed"]
    if feat_fail:
        problems.append("Feature tests that do not pass (or are flaky) with your change:\n" + "\n".join(feat_fail[:15]))
    f2p = [t for t in feature_ids if t not in feat_fail and base_res.get(t) != "passed"]
    already = [t for t in feature_ids if base_res.get(t) == "passed"]
    if len(f2p) < cfg.gen["min_fail_to_pass"]:
        problems.append(f"Only {len(f2p)} feature tests fail on the unmodified library; need at least "
                        f"{cfg.gen['min_fail_to_pass']}. Tests already passing before the change: {already[:10]}")
    if problems:
        tail = sol_log[-2500:]
        problems.append(f"pytest output tail:\n```\n{tail}\n```")
    p2p = sorted(set(baseline["passed"]) | set(already))
    return {"ok": not problems, "problems": problems, "fail_to_pass": f2p, "pass_to_pass": p2p,
            "already_passing": already, "n_feature_tests": len(feature_ids)}


def write_instruction(cfg: Config, llm: LLM, idea: dict, patch: str, tests_src: str, cwd: Path) -> tuple[str, dict]:
    idea_txt = json.dumps({k: idea[k] for k in ("title", "summary", "rules", "public_api") if k in idea}, indent=1)
    instr = llm.ask(INSTRUCTION.format(name=cfg.repo["name"], base_ref=cfg.repo["base_ref"], idea=idea_txt,
                                       patch=patch, tests=tests_src), cfg.llm["propose_model"], "instruction", cwd)
    review = {"rounds": []}
    for _ in range(2):
        r = extract_json(llm.ask(REVIEW.format(instruction=instr, tests=tests_src),
                                 cfg.llm["review_model"], "review", cwd))
        review["rounds"].append(r)
        if r.get("fair") or not r.get("gaps"):
            break
        instr = llm.ask(REVISE.format(gaps="\n".join(f"- {g}" for g in r["gaps"]), instruction=instr),
                        cfg.llm["propose_model"], "revise", cwd)
    review["final_fair"] = bool(review["rounds"][-1].get("fair") or not review["rounds"][-1].get("gaps"))
    return instr.strip() + "\n", review


def build_task(cfg: Config, llm: LLM, idea: dict, baseline: dict, state_dir: Path) -> dict:
    tid = idea["id"]
    test_file = f"test_feature_{tid.replace('-', '_')}.py"
    wt = _worktree(cfg, tid)
    py = _venv(cfg)
    state = {"id": tid, "idea": idea, "test_file": test_file, "attempts": []}

    out = llm.agent(IMPLEMENT.format(
        name=cfg.repo["name"], base_ref=cfg.repo["base_ref"], title=idea["title"], summary=idea["summary"],
        rules="\n".join(f"- {r}" for r in idea["rules"]), api="\n".join(f"- {a}" for a in idea.get("public_api", [])),
        test_file=test_file, python=py, n_tests=cfg.gen.get("n_tests", "6-15")), cfg.llm["implement_model"], f"implement-{tid}", wt)
    session = out["session_id"]

    v = None
    for attempt in range(cfg.gen["max_repair_rounds"] + 1):
        try:
            patch, tests_src = _extract(wt, test_file)
            v = verify(cfg, baseline, patch, test_file, tests_src)
        except BuildError as e:
            v = {"ok": False, "problems": [str(e)]}
        state["attempts"].append({k: v[k] for k in ("ok", "problems") if k in v})
        log(f"[{tid}] verify attempt {attempt + 1}: {'OK' if v['ok'] else 'FAIL'}"
            + ("" if v["ok"] else f" ({v['problems'][0][:120]})"))
        if v["ok"]:
            break
        if attempt == cfg.gen["max_repair_rounds"]:
            state["status"] = "failed-verify"
            write_json(state_dir / f"{tid}.json", state)
            raise BuildError(f"{tid}: verification failed after repairs")
        out = llm.agent(REPAIR.format(problems="\n\n".join(v["problems"]), test_file=test_file),
                        cfg.llm["implement_model"], f"repair-{tid}", wt, resume=session)
        session = out["session_id"]

    # Mutation testing on the solution (worktree has the solution applied).
    mt = mutate.mutation_test(cfg, wt, patch, {test_file: tests_src}, v["fail_to_pass"], seed=tid)
    state["mutation"] = mt
    log(f"[{tid}] mutation score {mt.get('score')} ({mt.get('killed')}/{mt.get('total')})")
    if mt.get("score") is not None and mt["score"] < cfg.gen["min_mutation_score"]:
        survivors = [m for m in mt["mutants"] if not m["killed"]]
        desc = "\n".join(f"- {m['file']}:{m['line']} [{m['op']}] -> `{m['new'].strip()}`" for m in survivors)
        llm.agent(STRENGTHEN.format(survivors=desc, test_file=test_file),
                  cfg.llm["implement_model"], f"strengthen-{tid}", wt, resume=session)
        patch2, tests2 = _extract(wt, test_file)
        v2 = verify(cfg, baseline, patch2, test_file, tests2)
        if v2["ok"] and patch2 == patch:
            mt2 = mutate.mutation_test(cfg, wt, patch2, {test_file: tests2}, v2["fail_to_pass"], seed=tid)
            log(f"[{tid}] mutation score after strengthening {mt2.get('score')}")
            if (mt2.get("score") or 0) >= (mt.get("score") or 0):
                state["mutation_before_strengthen"] = mt.get("score")
                tests_src, v, mt = tests2, v2, mt2
                state["mutation"] = mt
        else:
            log(f"[{tid}] strengthening rejected (verify ok={v2['ok']}, solution changed={patch2 != patch})")
        git(wt, "checkout", "HEAD", "--", "tests/")  # keep worktree clean of strays

    instruction, review = write_instruction(cfg, llm, idea, patch, tests_src, wt)
    state.update({
        "status": "built", "patch": patch, "tests_src": tests_src, "instruction": instruction,
        "review": review, "fail_to_pass": v["fail_to_pass"], "pass_to_pass": v["pass_to_pass"],
        "n_feature_tests": v["n_feature_tests"], "already_passing": v["already_passing"],
    })
    write_json(state_dir / f"{tid}.json", state)
    return state
