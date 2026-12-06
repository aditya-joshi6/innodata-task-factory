You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Add a `Duration` parameter type that converts strings like `1h30m` to `timedelta`
CLI authors who need timeouts, intervals or TTLs have to write their own parser or accept only plain seconds. A built-in `click.Duration` type parses compact duration strings into `datetime.timedelta` and can enforce inclusive bounds.

## Behaviour rules
- `click.Duration(min=None, max=None, default_unit="s")` is a ParamType with `name = "duration"`, so its automatic option metavar is `DURATION`. It is exported from the top-level `click` package.
- Supported units, case-sensitive: `d` (days), `h` (hours), `m` (minutes), `s` (seconds), `ms` (milliseconds).
- A value is one or more `<number><unit>` components with no whitespace between them. Units must go from largest to smallest and each may appear at most once: `1d2h`, `1h30m` and `2s500ms` are valid, while `30m1h` and `1h1h` are invalid.
- A number is ASCII digits with an optional fractional part that has digits on both sides of the dot: `1.5h` is 90 minutes, while `.5h` and `1.h` are invalid. Signs are not accepted.
- Numbers are not capped by the next larger unit: `90m` equals `timedelta(minutes=90)`.
- A string that is only a number uses `default_unit`: `Duration().convert("45", None, None)` is `timedelta(seconds=45)`, and with `default_unit="m"` it is `timedelta(minutes=45)`. A number without a unit is invalid when other components are present (`1h30`).
- Leading and trailing whitespace is stripped before parsing. An empty or whitespace-only string is invalid.
- Invalid strings, and values too large for `timedelta`, fail with BadParameter and the message `{value!r} is not a valid duration.`, where `value` is the original unstripped input, e.g. `'abc' is not a valid duration.`
- A `timedelta` input is returned unchanged if it is within the bounds.
- `min` and `max` are `timedelta` or None and are inclusive. They apply to both string and `timedelta` inputs. Violations fail with `{value} is shorter than the minimum of {min}.` or `{value} is longer than the maximum of {max}.`
- Durations in bound messages use a canonical form: non-zero components from largest to smallest using d, h, m, s, ms, with no separators, e.g. `1h30m` for 90 minutes. Zero is `0s`, fractions of a millisecond are dropped, and a negative `timedelta` is `-` followed by the form of its absolute value.
- The constructor raises ValueError with `'min' must not be greater than 'max'.` if both bounds are given and `min > max`, and with `'default_unit' must be one of 'd', 'h', 'm', 's', 'ms'.` for an unknown unit.

## Public API
- click.Duration(min: datetime.timedelta | None = None, max: datetime.timedelta | None = None, default_unit: str = "s")

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_duration_param_type.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_duration_param_type.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
