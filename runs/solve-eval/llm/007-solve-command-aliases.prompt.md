You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Support subcommand aliases with `Command(aliases=[...])`

Command line tools commonly offer short alternative names for subcommands, such as `rm` for `remove`. Click currently has no built-in support for this, so users have to subclass `Group` and override its lookup methods. Add an `aliases` argument to `Command` that groups honor when resolving subcommands and display in their help output.

## Requirements

All of the affected APIs live in `click.core`.

### `Command`

- `Command.__init__` accepts a new keyword parameter, `aliases: collections.abc.Sequence[str] | None = None`.
- The value is stored as `Command.aliases: tuple[str, ...]`, in declaration order. It is an empty tuple when `aliases` is omitted or `None`. Mutating the original sequence afterwards must not affect the command.
- It also works for `Group(..., aliases=[...])` and through the decorators, e.g. `@group.command(aliases=["rm"])`.

### Lookup: `Group.get_command(ctx, cmd_name)`

- Registered command names are checked first. Only if none matches is the registered command whose `aliases` contains `cmd_name` returned. A real name always takes precedence over an alias, regardless of registration order.
- If several registered commands declare the same alias, the one added last wins.
- If nothing matches, `None` is returned as before.
- Aliases are read from the command objects at lookup time. Changes made through `add_command`, direct mutation of the `commands` dict, or reassignment of a command's `aliases` take effect immediately.

### Invocation

- When a command is invoked via an alias, it is known by its primary name, not the alias. This applies to `ctx.info_name`, the parent's `ctx.invoked_subcommand` (for non-chained groups), and usage output. For example, `cli rm --help` shows `Usage: cli remove [OPTIONS]`.
- The primary name is the name the command is **registered as** in the group, which can differ from `cmd.name`. After `cli.add_command(remove_cmd, name="erase")`, invoking through the alias `rm` gives an `info_name` of `erase`.
- Invoking a command by its registered name behaves exactly as before.
- Aliases work for nested groups (including aliases on the groups themselves) and for groups with `chain=True`.
- `token_normalize_func` applies to aliases the same way it applies to names: the typed token is normalized before lookup. Without it, matching is case-sensitive.
- Hidden commands can be invoked by their aliases.

### `CommandCollection`

- Aliases work for commands registered on the collection itself and for those in its sources.
- A real name in the collection or any source takes precedence over an alias anywhere, including an alias on the collection's own commands or in an earlier source.
- If only aliases match, the collection's own commands are preferred, then the first matching source in source order. Within a single group, the last added command still wins.
- Invocation via an alias reports the primary name, and help shows aliases, as for a regular group.

### Help output

- In the `Commands` list, a command with aliases is shown in the left column as `name (alias1, alias2)`, with aliases in declaration order. Column alignment accounts for the full text.
- Commands without aliases are displayed as before. Hidden commands remain hidden.

### Unchanged behavior

- `list_commands` returns primary names only.
- Shell completion does not offer aliases as command names. Completing after an alias must still work, so `cli rm --f` completes the options of `remove`.
- `NoSuchCommand` suggestions are computed from primary names only, and messages keep their current format:
  - `No such command 'delet'.` when only an alias such as `delete` is similar.
  - `No such command 'remov'. Did you mean 'remove'?` when a primary name is similar.
- `to_info_dict()` output does not change: it has no `aliases` key and no extra entries for aliases.

## Example

```python
import click

@click.group()
def cli():
    pass

@cli.command()
def add():
    """Add a file."""

@cli.command(aliases=["rm", "del"])
def remove():
    """Remove a file."""
    click.echo("Removed.")
```

```console
$ cli --help
Usage: cli [OPTIONS] COMMAND [ARGS]...

Options:
  --help  Show this message and exit.

Commands:
  add               Add a file.
  remove (rm, del)  Remove a file.

$ cli rm
Removed.
```

## Constraints

- Keep all existing behavior and existing tests passing. Commands that declare no aliases must behave exactly as they do now.
- Do not rename or remove existing public APIs, or change their existing parameters.
- Existing `Group` subclasses that override `get_command`, `list_commands`, or `resolve_command` must continue to work.
- Do not add dependencies.
- Document the new parameter in the `Command` docstring and add a changelog entry.

