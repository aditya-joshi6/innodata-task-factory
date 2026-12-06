The feature works and its tests pass, but your exact full-suite command still fails, with or without my change. It stops while collecting `tests/test_deprecations.py` because click isn't installed in that venv. With temporary package metadata supplied from outside the repo, the full suite passes (2448 passed, 25 skipped, 1 xfailed); `pip install -e .` in the venv should fix it for good. I couldn't run ruff because it isn't in the venv.

One result of following the traceback rule literally: if a command exits 0 and you call `check(1)`, the message includes a `SystemExit: 0` traceback. In that case Click leaves `exception` as `None` but still sets `exc_info`. I kept this and pinned it in a test; checking `exc_info[1]` instead would remove it.

1. **Source:** added `Result.check(exit_code=0)` in `src/click/testing.py`, with type hints and a docstring.
2. **Tests:** added `tests/test_feature_result_check_exit_code.py` with 12 test functions (15 cases); all fail on the original source and pass now.
3. **Docs:** added a short `docs/testing.md` example and a `CHANGES.md` entry under a new "Version 8.6.0 / Unreleased" section, since 8.5.1 is already released; nothing is committed.