"""pytest plugin: record the outcome of every test node id as JSON.

Loaded with ``-p harbor_collect``; writes to the path in $HARBOR_RESULTS.
Outcome per node id is one of: passed, failed, skipped.
A failure in any phase (setup, call, teardown) makes the test failed.
"""

import json
import os

_results: dict[str, str] = {}


def pytest_runtest_logreport(report):
    nid = report.nodeid
    if report.failed:
        _results[nid] = "failed"
    elif report.when == "call" and report.passed:
        _results.setdefault(nid, "passed")
    elif report.skipped:
        _results.setdefault(nid, "skipped")


def pytest_collectreport(report):
    # A module that fails to import is recorded so it is visible in the logs.
    if report.failed:
        _results[f"{report.nodeid}::<collection>"] = "failed"


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("HARBOR_RESULTS")
    if path:
        with open(path, "w") as f:
            json.dump(_results, f, indent=1, sort_keys=True)
