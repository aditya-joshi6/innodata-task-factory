You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Add a ByteSize parameter type that parses human-readable sizes like 10K or 1.5GiB
CLI authors often accept size limits such as cache sizes or upload limits, and each one writes its own parser for strings like '512M' or '2GiB'. Add a built-in `click.ByteSize` type that converts these strings to an integer number of bytes, with an optional binary mode for the unsuffixed-SI units.

## Behaviour rules
- `click.ByteSize(binary=False)` is a ParamType with `name = "bytesize"`, exported from `click` and `click.types`.
- An input string is: optional surrounding whitespace, a non-negative decimal number (digits with an optional fractional part, e.g. '1', '1.5', '.5'), optional whitespace, then an optional unit. Unit matching is case-insensitive.
- Units and multipliers with binary=False: no unit or 'B' -> 1; 'K'/'KB' -> 1000; 'M'/'MB' -> 1000**2; 'G'/'GB' -> 1000**3; 'T'/'TB' -> 1000**4; 'KiB' -> 1024; 'MiB' -> 1024**2; 'GiB' -> 1024**3; 'TiB' -> 1024**4.
- With binary=True, 'K'/'KB', 'M'/'MB', 'G'/'GB', 'T'/'TB' use powers of 1024 instead of 1000. The 'iB' units are always powers of 1024. 'B' and no unit are always 1.
- The result is `int(number * multiplier)`, truncated toward zero: '1.5K' -> 1500, '1.5KiB' -> 1536, '0.0001K' -> 0.
- If the value is already an `int` (not a bool), it is returned unchanged when >= 0. A negative int fails with the same error as an invalid string.
- Any other input fails via `self.fail` with the message `{value!r} is not a valid byte size.`, e.g. `'10X' is not a valid byte size.`. Negative numbers such as '-1K' are invalid. The full CLI error is `Error: Invalid value for '--limit': '10X' is not a valid byte size.`.
- `get_metavar` is not overridden, so an option using the type renders the metavar `BYTESIZE` in help.
- `to_info_dict()` adds the key `"binary"` with the bool value, in addition to the base keys (`param_type`, `name`).

## Public API
- class click.ByteSize(ParamType[int, str | int]): __init__(self, binary: bool = False)

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_bytesize_param_type.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_bytesize_param_type.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
