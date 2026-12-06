#!/bin/bash
# Verifier for a task-factory task. Runs offline: everything it needs is in the
# image or in /tests.
set -u
mkdir -p /logs/verifier
cd /app

# Regression tests are graded against the pristine upstream test suite.
# Use the full commit hash (a solver could move a tag) and ignore git replace refs.
export GIT_NO_REPLACE_OBJECTS=1
BASE_COMMIT=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
# Restore every upstream test file and the pytest config, so edits have no effect.
git checkout "$BASE_COMMIT" -- tests/ pyproject.toml
# Remove files the solver added under tests/ (e.g. a conftest.py that alters collection).
git clean -fdxq -- tests/
# Remove pytest config/plugin files that do not exist at the base commit.
for f in conftest.py pytest.ini tox.ini setup.cfg; do
  git cat-file -e "$BASE_COMMIT:$f" 2>/dev/null || rm -f "$f"
done

# Note: upstream's ~30k parametrized test_stress_* cases are excluded from the
# regression set (hour-long runtime; one hangs in a 2-CPU container).

# Install the hidden feature tests next to the upstream ones.
cp -r /tests/feature/. tests/

PYTHONPATH=/tests HARBOR_RESULTS=/logs/verifier/results.json \
  python -m pytest -p harbor_collect -p no:cacheprovider -q -o addopts="" \
  --continue-on-collection-errors -k "not test_stress_" tests/ > /logs/verifier/pytest.log 2>&1
tail -n 30 /logs/verifier/pytest.log

python /tests/grade.py /tests /logs/verifier/results.json /logs/verifier/reward.txt \
  | tee /logs/verifier/grade.json
