You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Run a default subcommand when none is named
Tools often want `tool file.txt` to mean `tool run file.txt`, which currently requires a third-party extension or an override of `resolve_command`. A `default_command` parameter on `Group` names the subcommand to use when the user does not name one.

## Behaviour rules
- `Group` gains `default_command: str | None = None`, stored as `self.default_command`. With None, behaviour is unchanged.
- If no arguments remain after the group's own options are parsed, the default command is invoked with no arguments. Both `cli` and `cli --verbose` do this, where `--verbose` is a flag of the group.
- If the first remaining token is not a known subcommand, the default command is invoked with all remaining tokens, including the first: `cli file.txt --upper` behaves like `cli run file.txt --upper`.
- If the first remaining token is a known subcommand, after the usual `token_normalize_func` handling, that subcommand is invoked as usual.
- Options before the first positional token still belong to the group. An option the group does not know gives the usual no such option error and is not forwarded. After `--`, remaining tokens follow the rules above, so `cli -- file.txt` invokes the default command with `file.txt`.
- The group callback runs before the default command as for any subcommand, and `ctx.invoked_subcommand` is the default command's name.
- The default command's context uses its name as `info_name`, so its usage line is `Usage: cli run ...`.
- When `no_args_is_help` is not given, it is False if `default_command` is set. With an explicit `no_args_is_help=True`, running the group with no arguments at all shows the group help instead of the default command.
- When `subcommand_metavar` is not given and `default_command` is set, the usage line shows `[COMMAND] [ARGS]...`. An explicit `subcommand_metavar` is used unchanged.
- `cli --help` shows the group help.
- The default command is looked up with `get_command` at invocation, so it may be registered after the group is created. If it is needed but does not exist, RuntimeError is raised with `Default command {name!r} is not registered.`
- The constructor raises ValueError with `'default_command' cannot be combined with 'chain=True'.` or `'default_command' cannot be combined with 'invoke_without_command=True'.`
- `to_info_dict` output is unchanged.

## Public API
- Group(..., default_command: str | None = None)

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_group_default_command.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_group_default_command.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
