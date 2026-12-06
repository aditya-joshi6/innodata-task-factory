You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Support subcommand aliases with Command(aliases=[...])
CLIs commonly offer short aliases such as `rm` for `remove`, but Click only documents a recipe that requires subclassing Group. Add an `aliases` argument to Command that Groups honor when resolving subcommands and show in the commands list of the help page.

## Behaviour rules
- `Command(..., aliases: Sequence[str] | None = None)`, stored as `Command.aliases: tuple[str, ...]` (empty tuple when None). It is accepted via `@group.command(aliases=[...])`.
- `Group.get_command(ctx, cmd_name)` first looks up `cmd_name` among registered command names. If not found, it returns the registered command whose `aliases` contains `cmd_name`. Real command names always take precedence over aliases.
- If two registered commands declare the same alias, the one added last wins.
- Aliases are read from the command objects at lookup time, so adding/removing commands via `add_command` or `commands` dict updates aliases automatically.
- `Group.list_commands` is unchanged (primary names only). Aliases are not offered by shell completion.
- When invoked via an alias, `ctx.info_name` is the primary command name (`resolve_command` already returns `cmd.name`), so `cli rm --help` shows `Usage: cli remove [OPTIONS]`.
- In the group's help `Commands` list, a command with aliases is shown as `name (alias1, alias2)` in the left column, aliases in declaration order. Hidden commands remain hidden.
- `NoSuchCommand` suggestions are unchanged (computed from primary names).
- Token normalization (`token_normalize_func`) applies to alias lookup the same way it applies to names, because it runs before `get_command`.
- `to_info_dict()` output is unchanged.

## Public API
- Command(..., aliases: collections.abc.Sequence[str] | None = None)
- Command.aliases: tuple[str, ...]

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_command_aliases.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_command_aliases.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
