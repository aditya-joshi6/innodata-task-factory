"""Stage 4: the official validation matrix, run through the Harbor CLI.

  nop    -> expected reward 0.0  (feature tests fail, regression tests pass)
  oracle -> expected reward 1.0  (reference patch applied, everything passes)
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import shutil as _sh

from .util import log, run

HARBOR = _sh.which("harbor") or str(Path.home() / ".local/bin/harbor")

EXPECTED = {"nop": 0.0, "oracle": 1.0}


def _find_reward(out_dir: Path) -> tuple[float | None, dict]:
    rewards = list(out_dir.rglob("verifier/reward.txt"))
    grade = list(out_dir.rglob("verifier/grade.json"))
    info = {}
    if grade:
        try:
            info = json.loads(grade[0].read_text())
        except json.JSONDecodeError:
            pass
    if not rewards:
        return None, info
    try:
        return float(rewards[0].read_text().strip()), info
    except ValueError:
        return None, info


def harbor_run(task_dir: Path, agent: str, out_root: Path) -> dict:
    out = out_root / task_dir.name / agent
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cmd = [HARBOR, "run", "-p", str(task_dir), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    t0 = time.time()
    p = run(cmd, check=False, timeout=3600)
    dt = round(time.time() - t0, 1)
    (out / "harbor.stdout.log").write_text(p.stdout)
    (out / "harbor.stderr.log").write_text(p.stderr)
    reward, grade = _find_reward(out)
    ok = reward is not None and abs(reward - EXPECTED[agent]) < 1e-9
    # nop must fail only on feature tests: regression tests have to pass.
    if agent == "nop" and grade:
        ok = ok and grade.get("pass_to_pass", {}).get("failed", 1) == 0
    log(f"harbor {agent:6s} {task_dir.name}: reward={reward} expected={EXPECTED[agent]} "
        f"{'PASS' if ok else 'FAIL'} ({dt}s)")
    return {"agent": agent, "reward": reward, "expected": EXPECTED[agent], "ok": ok, "seconds": dt,
            "returncode": p.returncode, "grade": grade, "out_dir": str(out)}


def validate(task_dir: Path, out_root: Path) -> dict:
    res = {a: harbor_run(task_dir, a, out_root) for a in ("nop", "oracle")}
    res["ok"] = all(r["ok"] for r in res.values())
    return res


def lint(task_dir: Path) -> dict:
    p = run([HARBOR, "lint", str(task_dir)], check=False)
    return {"returncode": p.returncode, "output": (p.stdout + p.stderr)[-3000:]}
