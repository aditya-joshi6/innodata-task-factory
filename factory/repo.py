"""Repository preparation, baseline, and repo map for the proposer."""

from __future__ import annotations

import ast
from pathlib import Path

from . import sandbox
from .config import Config
from .util import git, log, read_json, run, write_json


def prepare_clone(cfg: Config) -> Path:
    d = cfg.clone_dir
    if not (d / ".git").exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        log(f"cloning {cfg.repo['url']}")
        run(["git", "clone", "-q", cfg.repo["url"], str(d)])
    else:
        git(d, "fetch", "-q", "origin", "--tags", check=False)
    resolved = git(d, "rev-parse", f"{cfg.repo['base_ref']}^{{commit}}").strip()
    if resolved != cfg.base_commit:
        raise SystemExit(f"base_ref {cfg.repo['base_ref']} resolves to {resolved}, "
                         f"config says {cfg.base_commit}")
    git(d, "checkout", "-q", "--detach", cfg.base_commit)
    return d


def baseline(cfg: Config, force: bool = False) -> dict:
    """Build the base image and prove the upstream suite passes at the base commit.

    Runs the suite twice; only tests that pass both times become regression
    (pass_to_pass) candidates, which screens out flaky tests.
    """
    if not force and (b := read_json(cfg.baseline_file)):
        return b
    prepare_clone(cfg)
    sandbox.build_base_image(cfg, force=force)
    runs = []
    for i in range(2):  # two runs: tests that do not pass both times are excluded as flaky
        log(f"baseline suite run {i + 1}/2")
        res, logtxt = sandbox.run_tests(cfg)
        runs.append(res)
    failed = sorted({t for r in runs for t, o in r.items() if o == "failed"})
    stable = sorted(t for t, o in runs[0].items() if o == "passed" and runs[1].get(t) == "passed")
    data = {
        "base_commit": cfg.base_commit, "base_ref": cfg.repo["base_ref"], "image": cfg.base_image,
        "passed": stable, "failed": failed,
        "skipped": sorted(t for t, o in runs[0].items() if o == "skipped"),
        "last_log_tail": logtxt[-1500:],
    }
    write_json(cfg.baseline_file, data)
    log(f"baseline: {len(stable)} passing, {len(failed)} failing, {len(data['skipped'])} skipped")
    if failed:
        log("WARNING: upstream suite has failures at base commit: " + ", ".join(failed[:10]))
    return data


def _sig(fn: ast.FunctionDef) -> str:
    args = [a.arg for a in fn.args.args if a.arg not in ("self", "cls")]
    if fn.args.vararg:
        args.append("*" + fn.args.vararg.arg)
    args += [a.arg for a in fn.args.kwonlyargs]
    if fn.args.kwarg:
        args.append("**" + fn.args.kwarg.arg)
    return f"{fn.name}({', '.join(args)})"


def repo_map(cfg: Config, max_chars: int = 18000) -> str:
    """Compact outline of the package: modules, classes, public methods/functions."""
    src = cfg.clone_dir / "src" / cfg.repo["name"]
    lines = []
    for f in sorted(src.glob("*.py")):
        tree = ast.parse(f.read_text())
        lines.append(f"## {f.relative_to(cfg.clone_dir)} ({len(f.read_text().splitlines())} lines)")
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                meths = [_sig(n) for n in node.body
                         if isinstance(n, ast.FunctionDef) and (not n.name.startswith("_") or n.name == "__init__")]
                lines.append(f"- class {node.name}: " + "; ".join(meths))
            elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                lines.append(f"- def {_sig(node)}")
    text = "\n".join(lines)
    return text[:max_chars]


def upstream_changes(cfg: Config) -> str:
    """Commits on the upstream branch after the base: features we must not regenerate."""
    d = cfg.clone_dir
    git(d, "fetch", "-q", "origin", cfg.repo["upstream_branch"], check=False)
    return git(d, "log", "--format=- %s", f"{cfg.base_commit}..origin/{cfg.repo['upstream_branch']}",
               check=False)[:6000]


def changelog_head(cfg: Config, n_chars: int = 7000) -> str:
    p = cfg.clone_dir / "CHANGES.md"
    return p.read_text()[:n_chars] if p.exists() else ""


def exists_upstream(cfg: Config, symbols: list[str]) -> list[str]:
    """Return symbols absent at base but present on the upstream branch (=> not novel)."""
    d = cfg.clone_dir
    hits = []
    for s in symbols:
        if not s or len(s) < 4:
            continue
        upstream = git(d, "grep", "-l", "-F", s, f"origin/{cfg.repo['upstream_branch']}", "--", "src", check=False)
        base_has = run(["git", "grep", "-q", "-F", s, cfg.base_commit, "--", "src"], cwd=d, check=False).returncode == 0
        if upstream.strip() and not base_has:
            hits.append(s)
    return hits
