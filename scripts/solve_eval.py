"""Solve evaluation: can a fresh agent solve each task from instruction.md alone?

For each task: a clean worktree of the repo at the base commit, a new agent
session that sees ONLY instruction.md (no reference patch, no hidden tests),
then the agent's full diff is graded by the task's own tests/test.sh in the
task image, exactly as the Harbor verifier does.

Usage: python3 scripts/solve_eval.py [--model M] [--jobs N] TASK_DIR [...]
Writes docs/solve_eval.json and prints one line per task.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factory.build import _venv  # noqa: E402
from factory.config import Config  # noqa: E402
from factory.llm import LLM  # noqa: E402
from factory.util import git, log  # noqa: E402

PROMPT = """You are working in a git checkout of the Python library `click`. Implement the task \
below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src {python} -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
{instruction}
"""


def grade(cfg: Config, task: Path, patch: str) -> dict:
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "agent.patch").write_text(patch)
        script = """mkdir -p /logs/verifier
cd /app
if [ -s /stage/agent.patch ]; then git apply --whitespace=nowarn /stage/agent.patch || echo APPLY_FAILED; fi
bash /tests/test.sh > /logs/verifier/stdout.txt 2>&1 || true
echo "REWARD=$(cat /logs/verifier/reward.txt 2>/dev/null)"
cat /logs/verifier/grade.json 2>/dev/null
"""
        cid = subprocess.run(["docker", "create", "--network", "none", cfg.base_image, "bash", "-c", script],
                             capture_output=True, text=True, check=True).stdout.strip()
        try:
            subprocess.run(["docker", "cp", f"{task / 'tests'}/.", f"{cid}:/tests"], check=True, capture_output=True)
            subprocess.run(["docker", "cp", f"{d}/.", f"{cid}:/stage"], check=True, capture_output=True)
            out = subprocess.run(["docker", "start", "-a", cid], capture_output=True, text=True, timeout=900).stdout
        finally:
            subprocess.run(["docker", "rm", "-f", cid], capture_output=True)
    reward = None
    for line in out.splitlines():
        if line.startswith("REWARD="):
            try:
                reward = float(line[7:])
            except ValueError:
                reward = None
    info = {}
    if "{" in out:
        try:
            info = json.loads(out[out.index("{"):])
        except json.JSONDecodeError:
            pass
    return {"reward": reward, "apply_failed": "APPLY_FAILED" in out,
            "f2p": info.get("fail_to_pass", {}), "p2p_failed": info.get("pass_to_pass", {}).get("failed")}


def solve_one(cfg: Config, llm: LLM, task: Path, model: str, py: Path) -> dict:
    tid = task.name
    wt = cfg.work / "solve" / tid
    if wt.exists():
        git(cfg.clone_dir, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(wt, ignore_errors=True)
    wt.parent.mkdir(parents=True, exist_ok=True)
    git(cfg.clone_dir, "worktree", "add", "-q", "--detach", str(wt), cfg.base_commit)
    try:
        out = llm.agent(PROMPT.format(python=py, instruction=(task / "instruction.md").read_text()),
                        model, f"solve-{tid}", wt)
        git(wt, "add", "-A", "-N", ".")
        patch = git(wt, "diff", "HEAD")
        res = grade(cfg, task, patch)
        res.update({"task": tid, "model": model, "cost_usd": out.get("total_cost_usd"),
                    "turns": out.get("num_turns"), "patch_lines": patch.count("\n")})
    except Exception as e:  # record and continue
        res = {"task": tid, "model": model, "reward": None, "error": str(e)[:500]}
    finally:
        git(cfg.clone_dir, "worktree", "remove", "--force", str(wt), check=False)
    f2p = res.get("f2p") or {}
    log(f"solve {tid:32s} reward={res.get('reward')} f2p={f2p.get('passed')}/{f2p.get('total')} "
        f"p2p_failed={res.get('p2p_failed')} cost=${(res.get('cost_usd') or 0):.2f}")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="+")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default=str(ROOT / "docs" / "solve_eval.json"))
    args = ap.parse_args()
    cfg = Config.load()
    py = _venv(cfg)
    llm = LLM(ROOT / "runs" / "solve-eval" / "llm")
    with ThreadPoolExecutor(args.jobs) as ex:
        results = list(ex.map(lambda t: solve_one(cfg, llm, Path(t).resolve(), args.model, py), args.tasks))
    solved = sum(1 for r in results if r.get("reward") == 1.0)
    mean = sum((r.get("reward") or 0) for r in results) / len(results)
    summary = {"model": args.model, "tasks": len(results), "fully_solved": solved,
               "mean_reward": round(mean, 3), "cost_usd": llm.total_cost(), "results": results}
    Path(args.out).write_text(json.dumps(summary, indent=2) + "\n")
    log(f"solved {solved}/{len(results)} fully; mean reward {mean:.3f}; cost ${llm.total_cost()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
