"""task-factory CLI.

  python -m factory all                 # full pipeline: baseline -> propose -> build -> validate -> report
  python -m factory baseline
  python -m factory propose
  python -m factory build [--only ID ...]
  python -m factory validate [--only ID ...]
  python -m factory report
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from . import build, harbor_check, package, propose, repo
from .config import Config
from .llm import LLM
from .util import log, read_json, write_json


def _run_dir(cfg: Config, name: str | None, new: bool) -> Path:
    runs = cfg.root / "runs"
    latest = runs / "latest"
    if name:
        d = runs / name
    elif new or not latest.exists():
        d = runs / time.strftime("%Y%m%d-%H%M%S")
    else:
        d = latest.resolve()
    d.mkdir(parents=True, exist_ok=True)
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    latest.symlink_to(d.name)
    return d


def _llm(run: Path) -> LLM:
    return LLM(run / "llm")


def cmd_baseline(cfg, run, args):
    b = repo.baseline(cfg, force=args.force)
    log(f"baseline ok: {len(b['passed'])} regression tests at {cfg.base_commit}")
    return b


def cmd_propose(cfg, run, args):
    repo.prepare_clone(cfg)
    llm = _llm(run)
    ideas = propose.propose(cfg, llm, cfg.gen["n_candidates"])
    ordered = propose.select(ideas, cfg.gen["n_tasks"])
    write_json(run / "candidates.json", ideas)
    write_json(run / "selection.json", [i["id"] for i in ordered])
    log(f"{len(ideas)} ideas; build order: {', '.join(i['id'] for i in ordered)}")
    _save_costs(run, llm)


def cmd_build(cfg, run, args):
    """Build tasks in preference order until n_tasks are packaged.

    Up to --jobs ideas build at once, each in its own git worktree. When an idea
    fails it is recorded and the next idea in the order takes its slot.
    """
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

    baseline = repo.baseline(cfg)
    build._venv(cfg)  # create the shared test venv once, before workers start
    ideas = {i["id"]: i for i in read_json(run / "candidates.json", [])}
    order = args.only or read_json(run / "selection.json", [])
    if not order:
        sys.exit("no candidates: run `propose` first")
    llm = _llm(run)
    state_dir = run / "tasks"
    built = [p.stem for p in state_dir.glob("*.json") if read_json(p, {}).get("status") == "built"] if state_dir.exists() else []
    target = len(args.only) if args.only else cfg.gen["n_tasks"]
    if args.only:
        built = [b for b in built if b in args.only]
    queue = [t for t in order if t not in built]

    def one(tid: str) -> bool:
        idea = ideas[tid]
        log(f"=== building {tid} [{idea['category']}]")
        try:
            st = build.build_task(cfg, llm, idea, baseline, state_dir)
        except Exception as e:  # keep the factory running; the failure is recorded
            log(f"!!! {tid} failed: {e}")
            write_json(state_dir / f"{tid}.error.json", {"id": tid, "error": str(e)[:4000]})
            return False
        log(f"packaged {package.write_task(cfg, st)}")
        return True

    running = {}
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        while queue or running:
            while queue and len(running) < args.jobs and len(built) + len(running) < target:
                tid = queue.pop(0)
                running[ex.submit(one, tid)] = tid
            if not running:
                break
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for f in done:
                tid = running.pop(f)
                if f.result():
                    built.append(tid)
    log(f"built {len(built)}/{target} tasks")
    _save_costs(run, llm)


def cmd_remutate(cfg, run, args):
    """Re-run mutation testing for already-built tasks and repackage them."""
    from . import mutate
    from .build import _worktree
    from .util import git as _git
    for p in sorted((run / "tasks").glob("*.json")):
        st = read_json(p, {})
        if st.get("status") != "built" or (args.only and st["id"] not in args.only):
            continue
        wt = _worktree(cfg, st["id"] + "-mut")
        (wt / "solution.patch").write_text(st["patch"])
        _git(wt, "apply", "--whitespace=nowarn", "solution.patch")
        (wt / "solution.patch").unlink()
        mt = mutate.mutation_test(cfg, wt, st["patch"], {st["test_file"]: st["tests_src"]},
                                  st["fail_to_pass"], seed=st["id"])
        st["mutation"] = mt
        write_json(p, st)
        package.write_task(cfg, st)
        log(f"[{st['id']}] mutation score {mt.get('score')} ({mt.get('killed')}/{mt.get('total')})")
        _git(cfg.clone_dir, "worktree", "remove", "--force", str(wt), check=False)


def cmd_validate(cfg, run, args):
    out_root = run / "harbor-jobs"
    results = read_json(run / "validation.json", {})
    for d in sorted(p for p in cfg.tasks_dir.iterdir() if (p / "task.toml").exists()):
        if args.only and d.name not in args.only:
            continue
        results[d.name] = harbor_check.validate(d, out_root)
        results[d.name]["lint"] = harbor_check.lint(d)
        write_json(run / "validation.json", results)
    ok = sum(1 for r in results.values() if r["ok"])
    log(f"validation: {ok}/{len(results)} tasks pass nop=0.0 and oracle=1.0")


def _save_costs(run: Path, llm: LLM):
    import fcntl
    with open(run / ".llm_calls.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        prev = read_json(run / "llm_calls.json", [])
        write_json(run / "llm_calls.json", prev + llm.calls)
    llm.calls = []


def cmd_report(cfg, run, args):
    from .report import write_report
    p = write_report(cfg, run)
    log(f"report: {p}")


def cmd_all(cfg, run, args):
    cmd_baseline(cfg, run, args)
    if not (run / "candidates.json").exists():
        cmd_propose(cfg, run, args)
    cmd_build(cfg, run, args)
    cmd_validate(cfg, run, args)
    cmd_report(cfg, run, args)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="factory")
    ap.add_argument("command", choices=["all", "baseline", "propose", "build", "remutate", "validate", "report"])
    ap.add_argument("--config", type=Path)
    ap.add_argument("--run", help="run directory name under runs/ (default: latest)")
    ap.add_argument("--new", action="store_true", help="start a new run directory")
    ap.add_argument("--only", nargs="*", help="restrict to these task ids")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--jobs", type=int, default=3, help="ideas built in parallel (default 3)")
    ap.add_argument("--tasks-dir", help="write task packages here instead of tasks/<repo>@<ref>-<sha>/")
    args = ap.parse_args(argv)
    if shutil.which("harbor") is None:
        os.environ["PATH"] = f"{Path.home() / '.local/bin'}:{os.environ['PATH']}"
    cfg = Config.load(args.config)
    if args.tasks_dir:
        cfg.raw.setdefault("output", {})["tasks_dir"] = args.tasks_dir
    run = _run_dir(cfg, args.run, args.new or args.command in ("all",) and not args.run)
    log(f"run dir: {run}")
    globals()[f"cmd_{args.command}"](cfg, run, args)


if __name__ == "__main__":
    main()
