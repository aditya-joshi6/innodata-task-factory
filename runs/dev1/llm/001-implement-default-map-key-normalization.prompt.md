You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Match default_map keys written with dashes or underscores via Context(normalize_default_map_keys=True)
Config files (TOML/YAML) commonly spell keys as `dry-run` while Click parameter names are `dry_run`, and command names are `run-tests` while authors may store them as `run_tests`. Add an opt-in Context setting so default_map lookups accept either spelling.

## Behaviour rules
- `Context(..., normalize_default_map_keys: bool | None = None)`. When None it inherits the parent's value, or False at the root. Stored as `Context.normalize_default_map_keys: bool`. It is settable via `context_settings`.
- In `Context.lookup_default(name, call)`, when the setting is True: if `name` is a key in `default_map`, use it. Otherwise, if `name.replace('_', '-')` is a key, use that value. An exact key wins when both exist.
- When a child Context derives its `default_map` from `parent.default_map` using `info_name`, with the setting True on the child: try `info_name`, then `info_name.replace('-', '_')`, then `info_name.replace('_', '-')`. The first present key is used.
- The effective setting for the child derivation is the child's resolved value (explicit or inherited).
- When the setting is False, behaviour is identical to 8.5.1.
- A value found through a normalized key reports `ParameterSource.DEFAULT_MAP` from `ctx.get_parameter_source(name)`.
- Callable values found via a normalized key are invoked exactly as for exact keys (respecting `call`).
- Environment variable resolution is not affected.

## Public API
- Context(..., normalize_default_map_keys: bool | None = None)
- Context.normalize_default_map_keys: bool

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_default_map_key_normalization.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_default_map_key_normalization.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
