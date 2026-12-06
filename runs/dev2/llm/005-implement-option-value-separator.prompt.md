You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Split each value of a `multiple` option on a separator
Users often expect `--tag a,b --tag c` to work, but `multiple=True` only supports repeating the option. A `value_separator` parameter on `Option` splits each occurrence into several values, and each value is then converted by the option's type.

## Behaviour rules
- `Option` gains `value_separator: str | None = None`, stored as `self.value_separator`. With None, behaviour is unchanged.
- With `multiple=True, value_separator=","`, the arguments `--tag a,b --tag c` produce `("a", "b", "c")`, preserving command-line order.
- Splitting happens before type conversion, so with `type=int`, `--n 1,2` gives `(1, 2)`, and `--n 1,x` gives the type's usual error for `'x'`.
- Whitespace around each piece is stripped: `"a, b"` gives `("a", "b")`.
- If any piece is empty after stripping, parsing fails with BadParameter for that option and the message `{value!r} contains an empty value.`, where `value` is the whole unsplit string, e.g. `'a,,b' contains an empty value.` This also applies to an empty string given on the command line.
- A value from an environment variable is split on `value_separator` instead of by the type's `split_envvar_value`, with the same stripping and empty-piece rules. An empty environment variable is still treated as unset.
- A plain string from `default_map` is split by the same rules. A list or tuple from `default_map` is used as is, and its items are not split.
- The option's `default` is never split.
- When no explicit `metavar` is given, the automatic metavar gets the suffix `[{sep}...]`, so the help shows `--tag TEXT[,...]`. An explicit `metavar` is shown unchanged.
- Invalid configurations raise TypeError at construction, checked in this order: `'value_separator' must not be empty.`, `'value_separator' requires 'multiple=True'.`, `'value_separator' requires 'nargs=1'.`, `'value_separator' cannot be combined with 'prompt'.`
- `to_info_dict` output is unchanged.

## Public API
- Option(..., value_separator: str | None = None)

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_option_value_separator.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_option_value_separator.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
