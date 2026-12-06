`Option(exclusive_with=...)` is in. The suite passes (2405 passed) with `tests/test_deprecations.py` excluded, because that file can't be collected here. It raises `PackageNotFoundError` for click's package metadata. I didn't check whether it also fails on the untouched checkout.

I only smoke-tested the feature by hand, not with new tests. That covered the conflict error, `-j` reported as the declared first opt, a conflict with an `Argument` (`FILES`), and an unrelated `--x` name being ignored. I didn't try environment-variable sources, `resilient_parsing`, groups, or several options sharing one name.

- **Code:** `src/click/core.py` gets the new keyword on `Option`, stored as a tuple, plus a `Command._check_exclusive_options` called from `parse_args`. The check runs before the extra-arguments error and is skipped under `resilient_parsing`.
- **Docs:** I added the `:param:` entry and a `versionchanged:: 8.6` note. 8.6 is my guess at the next version.
- **Changelog:** I added an "Unreleased" entry at the top of `CHANGES.md`.