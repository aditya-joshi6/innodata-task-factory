"""Run the repository's test suite inside the task's own Docker image.

The image is built from the same Dockerfile template that ships in every task,
so pipeline-side verification sees exactly the environment Harbor will build.
"""

from __future__ import annotations

import json
import subprocess
import shutil
import tempfile
from pathlib import Path

from .config import TEMPLATES, Config
from .util import log, run

PYTEST = ('PYTHONPATH=/harness HARBOR_RESULTS="$OUT" python -m pytest -p harbor_collect '
          '-p no:cacheprovider -q -o addopts="" --continue-on-collection-errors -k "not test_stress_"')


def render_dockerfile(cfg: Config) -> str:
    return (TEMPLATES / "Dockerfile").read_text().format(
        repo_name=cfg.repo["name"], repo_url=cfg.repo["url"], base_ref=cfg.repo["base_ref"],
        base_commit=cfg.base_commit, python_version=cfg.env["python_version"],
        pytest_version=cfg.env["pytest_version"])


def build_base_image(cfg: Config, force: bool = False) -> str:
    if not force and run(["docker", "image", "inspect", cfg.base_image], check=False).returncode == 0:
        return cfg.base_image
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "Dockerfile").write_text(render_dockerfile(cfg))
        log(f"building {cfg.base_image}")
        run(["docker", "build", "-q", "-t", cfg.base_image, d], timeout=1200)
    return cfg.base_image


def _docker(cfg: Config, work: Path, script: str, timeout: float = 900) -> None:
    """Run `script` in a fresh, offline container of the base image.

    Inputs and outputs move with `docker cp` instead of bind mounts, so the
    pipeline also works when it runs inside a container that talks to the
    host's Docker daemon (Docker-out-of-Docker), where host paths differ.
    """
    cid = run(["docker", "create", "--network", "none", cfg.base_image, "bash", "-c", script]).stdout.strip()
    try:
        run(["docker", "cp", f"{work}/.", f"{cid}:/work"])
        run(["docker", "cp", f"{TEMPLATES}/.", f"{cid}:/harness"])
        try:
            run(["docker", "start", "-a", cid], check=False, timeout=timeout)
        except subprocess.TimeoutExpired:
            log(f"container {cid[:12]} timed out after {timeout}s")
            run(["docker", "kill", cid], check=False)
        run(["docker", "cp", f"{cid}:/work/.", str(work)], check=False)
    finally:
        run(["docker", "rm", "-f", cid], check=False)


def run_tests(cfg: Config, patches: list[str] = (), feature_tests: dict[str, str] | None = None,
              targets: str = "tests/") -> tuple[dict, str]:
    """Apply patches + feature test files at the base commit, run pytest, return (results, log)."""
    with tempfile.TemporaryDirectory(prefix="tf-") as d:
        work = Path(d)
        (work / "patches").mkdir()
        for i, p in enumerate(patches):
            (work / "patches" / f"{i:02d}.patch").write_text(p)
        (work / "feature").mkdir()
        for name, body in (feature_tests or {}).items():
            (work / "feature" / name).write_text(body)
        script = f"""
cd /app
for p in /work/patches/*.patch; do [ -e "$p" ] || continue
  git apply --whitespace=nowarn "$p" || {{ echo "PATCH FAILED: $p" > /work/pytest.log; exit 0; }}
done
cp -r /work/feature/. tests/
OUT=/work/results.json {PYTEST} {targets} > /work/pytest.log 2>&1
true
"""
        _docker(cfg, work, script)
        results = json.loads((work / "results.json").read_text()) if (work / "results.json").exists() else {}
        logtxt = (work / "pytest.log").read_text() if (work / "pytest.log").exists() else ""
        return results, logtxt


def run_mutants(cfg: Config, mutants: list[str], feature_tests: dict[str, str],
                targets: str) -> list[dict]:
    """Run feature tests against each mutant patch in one container."""
    with tempfile.TemporaryDirectory(prefix="tf-mut-") as d:
        work = Path(d)
        (work / "mutants").mkdir()
        (work / "feature").mkdir()
        (work / "out").mkdir()
        for i, m in enumerate(mutants):
            (work / "mutants" / f"{i:03d}.patch").write_text(m)
        for name, body in feature_tests.items():
            (work / "feature" / name).write_text(body)
        script = f"""
cd /app
for p in /work/mutants/*.patch; do
  n=$(basename "$p" .patch)
  git checkout -q -f base && git clean -fdq
  if ! git apply --whitespace=nowarn "$p" 2>/dev/null; then echo applyfail > /work/out/$n.status; continue; fi
  cp -r /work/feature/. tests/
  export OUT=/work/out/$n.json; timeout 120 env {PYTEST} {targets} > /work/out/$n.log 2>&1
  rc=$?; [ $rc -eq 124 ] && echo timeout > /work/out/$n.status || echo done > /work/out/$n.status
done
"""
        _docker(cfg, work, script, timeout=3600)
        out = []
        for i in range(len(mutants)):
            n = f"{i:03d}"
            status = (work / "out" / f"{n}.status").read_text().strip() if (work / "out" / f"{n}.status").exists() else "crash"
            res = json.loads((work / "out" / f"{n}.json").read_text()) if (work / "out" / f"{n}.json").exists() else {}
            out.append({"status": status, "results": res})
        return out


def copy_harness(dest: Path) -> None:
    for name in ("harbor_collect.py", "grade.py"):
        shutil.copy(TEMPLATES / name, dest / name)
