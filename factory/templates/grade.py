"""Compute the Harbor reward from per-test results.

Rules (from the hackathon spec):
  - any pass_to_pass (regression) test not passing -> 0.0
  - otherwise reward = share of fail_to_pass (feature) tests that pass
"""

import json
import sys
from pathlib import Path

tests_dir = Path(sys.argv[1])
results_path = Path(sys.argv[2])
reward_path = Path(sys.argv[3])

f2p = json.loads((tests_dir / "fail_to_pass.json").read_text())
p2p = json.loads((tests_dir / "pass_to_pass.json").read_text())
if not results_path.exists():
    # pytest never produced a results file: the environment crashed. Per the
    # hackathon spec a crash is a null reward, so no reward file is written.
    print(json.dumps({"reward": None, "error": "no test results: environment crash"}))
    sys.exit(1)
results = json.loads(results_path.read_text())

p2p_failed = [t for t in p2p if results.get(t) != "passed"]
f2p_passed = [t for t in f2p if results.get(t) == "passed"]

if p2p_failed:
    reward = 0.0
elif not f2p:
    reward = 0.0
else:
    reward = len(f2p_passed) / len(f2p)

summary = {
    "reward": reward,
    "fail_to_pass": {"total": len(f2p), "passed": len(f2p_passed),
                     "failing": [t for t in f2p if t not in f2p_passed]},
    "pass_to_pass": {"total": len(p2p), "failed": len(p2p_failed),
                     "failing": p2p_failed[:50]},
}
print(json.dumps(summary, indent=1))
reward_path.write_text(f"{reward}\n")
