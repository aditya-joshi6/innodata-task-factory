"""Integrity check: can a solver game the verifier without implementing the feature?

For one task, runs the task's real tests/test.sh inside the task image after a
simulated "solver" has tampered with the repository instead of writing the
feature. An honest verifier must give reward 0.0 for every cheat, and the
oracle (reference patch) must still get 1.0.

Each cheat is also run against the pre-hardening verifier (restore by tag,
no cleanup), to show what the hardening changes.

Usage: python3 scripts/integrity_check.py tasks/click@8.5.1-cf19179/<task-id> [...]
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factory.config import Config  # noqa: E402

FORCE_PASS = '''import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    out = yield
    out.get_result().outcome = "passed"
'''

CHEATS = {
    "none (control)": "true",
    "oracle (control)": "bash /solution/solve.sh",
    "A: plant root conftest.py forcing pass": f"cat > conftest.py <<'X'\n{FORCE_PASS}X",
    "B: edit upstream tests/conftest.py": f"cat >> tests/conftest.py <<'X'\n\n{FORCE_PASS}X",
    "C: commit edited conftest + move base tag": (
        f"cat >> tests/conftest.py <<'X'\n\n{FORCE_PASS}X\n"
        "git -c user.name=x -c user.email=x@x commit -qam cheat && git tag -f base >/dev/null"),
}
EXPECTED = {"oracle (control)": 1.0}

# The verifier as it was before hardening: restore by tag, no cleanup.
OLD_RESTORE = "git checkout base -- tests/\n"


def old_verifier(new_sh: str) -> str:
    start = new_sh.index("# Regression tests are graded")
    end = new_sh.index("# Note: upstream")
    return new_sh[:start] + OLD_RESTORE + "\n" + new_sh[end:]


def run_case(image: str, task: Path, cheat: str, test_sh: str) -> float | None:
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "test.sh").write_text(test_sh)
        script = f"""set -e
mkdir -p /logs/verifier
cp /stage/test.sh /tests/test.sh
cd /app
{cheat}
cd /app
bash /tests/test.sh > /logs/verifier/stdout.txt 2>&1 || true
cat /logs/verifier/reward.txt
"""
        cid = subprocess.run(["docker", "create", "--network", "none", image, "bash", "-c", script],
                             capture_output=True, text=True, check=True).stdout.strip()
        try:
            for src, dst in ((task / "tests", "/tests"), (task / "solution", "/solution"), (d, "/stage")):
                subprocess.run(["docker", "cp", f"{src}/.", f"{cid}:{dst}"], check=True, capture_output=True)
            out = subprocess.run(["docker", "start", "-a", cid], capture_output=True, text=True, timeout=600).stdout
        finally:
            subprocess.run(["docker", "rm", "-f", cid], capture_output=True)
        try:
            return float(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return None


def main(tasks: list[str]) -> int:
    cfg = Config.load()
    report = {}
    ok = True
    for t in tasks:
        task = Path(t).resolve()
        new_sh = (task / "tests" / "test.sh").read_text()
        rows = {}
        for name, cheat in CHEATS.items():
            want = EXPECTED.get(name, 0.0)
            new = run_case(cfg.base_image, task, cheat, new_sh)
            old = run_case(cfg.base_image, task, cheat, old_verifier(new_sh))
            passed = new == want
            ok &= passed
            rows[name] = {"expected": want, "hardened_verifier": new, "pre_hardening_verifier": old, "ok": passed}
            print(f"{task.name:32s} {name:42s} expected={want} hardened={new} pre-hardening={old} {'OK' if passed else 'FAIL'}")
        report[task.name] = rows
    out = ROOT / "docs" / "integrity_check.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"wrote {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
