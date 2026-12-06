You are working in a git checkout of `click` at release 8.5.1. Implement the following feature as a maintainer would for an upstream pull request.

# Feature: Group subcommands under custom help headings with Command(section=...)
Large CLIs with dozens of subcommands become hard to scan as one flat 'Commands' list. Add a `section` attribute to Command so a Group's help page lists subcommands under named headings, such as 'Management Commands', in a deterministic order.

## Behaviour rules
- `Command(..., section: str | None = None)`, stored as `Command.section`. It is accepted by `@group.command(section=...)` via attrs.
- `Group.format_commands` collects visible (non-hidden) commands in `list_commands(ctx)` order, as today.
- Commands whose `section` is None or equals 'Commands' are listed under the existing `Commands` heading, which is written first.
- Every other distinct section name gets its own heading, exactly the section string, written in order of first appearance among the listed commands. Within a section, commands keep `list_commands` order.
- A heading is only written if it has at least one visible command. If every command has a custom section, no `Commands` heading appears.
- Each section is rendered with `formatter.section(name)` and its own `formatter.write_dl(rows)`, so column widths are computed per section. The short-help limit calculation is unchanged and computed once over all visible commands.
- If no command has a custom section, help output is byte-for-byte identical to 8.5.1.
- `Command.to_info_dict()` and `Group.to_info_dict()` output is unchanged.

## Public API
- Command(..., section: str | None = None)
- Command.section: str | None

# What to do
1. Implement the feature in the library source under `src/`. Follow the surrounding code style, type hints and docstrings. Keep the change focused. You may add a CHANGES.md entry under the unreleased/top section and update docs, but that is optional.
2. Write a NEW pytest file `tests/test_feature_group_command_sections.py` with 6-15 focused tests that pin down every rule above, including edge cases and exact error messages. Tests must be deterministic and offline; prefer `click.testing.CliRunner` and direct API calls. Each test must FAIL on the unmodified library and PASS with your implementation.
3. Do NOT modify or delete any existing test file. All existing tests must keep passing.
4. Run tests with this exact interpreter (pytest is installed there):
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_feature_group_command_sections.py`
   and the full suite:
   `PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider -x tests/`
   Iterate until both pass.
5. Do not commit. Finish with a 3-line summary of what you changed.
