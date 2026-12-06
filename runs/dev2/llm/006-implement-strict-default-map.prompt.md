You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Reject unknown keys in `default_map`
When `default_map` is loaded from a configuration file, a misspelled key is silently ignored and the user never learns that the setting had no effect. A `strict_default_map` context setting turns unknown keys into a usage error.

## Behaviour rules
- `Context` gains `strict_default_map: bool | None = None`, which can be set through `context_settings`. None inherits the parent context's value, or False for a root context. The resolved boolean is available as `ctx.strict_default_map`.
- With False, behaviour is unchanged.
- With True, each command checks the top-level keys of its own `ctx.default_map` while parsing.
- A key is known if it equals the name of any parameter returned by `get_params(ctx)`, including hidden parameters and those with `expose_value=False`.
- For a `Group`, a key is also known if `get_command(ctx, key)` returns a command. This lookup is made only for keys that are not parameter names.
- The contents of a subcommand's section are checked only when that subcommand is invoked, against that subcommand's own parameters.
- One unknown key raises UsageError with `Unknown default_map key {key!r}.` Several raise a single UsageError with `Unknown default_map keys {keys}.`, where `keys` is the repr of each unknown key, joined by `, ` in mapping order.
- The check runs after all parameters are processed, so it also covers a `default_map` assigned by an eager option callback such as `--config`, and errors from individual parameters are reported first. It runs before the check for unexpected extra arguments.
- For a group, the check runs before the group callback and before any subcommand is parsed.
- A `default_map` that is None or empty always passes.
- The check is skipped with `resilient_parsing=True`, and `--help` works even with unknown keys.
- A child can opt out of an inherited True with `context_settings={"strict_default_map": False}`.

## Public API
- Context(..., strict_default_map: bool | None = None)
- Context.strict_default_map: bool

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_strict_default_map.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_strict_default_map.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
