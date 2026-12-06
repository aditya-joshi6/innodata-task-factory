You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Group subcommands under custom help headings with `Command(section=...)`

Large command line applications can have dozens of subcommands, and a group's help page lists them all in one flat `Commands` list that is hard to scan. Authors want to organize subcommands under named headings, such as `Management Commands`, without overriding the help formatting themselves. Add a `section` attribute to `Command` that a parent `Group` uses to list its subcommands under separate headings in a deterministic order.

## Requirements

### `Command.section`

- `click.Command` (in `click.core`) accepts a new optional parameter, `section: str | None = None`, and stores it unchanged as the public attribute `Command.section`.
- It also works for `click.Group(..., section=...)`, and through the decorators, such as `@group.command(section="...")` and `@group.group(section="...")`.
- A command's `section` controls where that command appears in its *parent's* help page. It does not affect the command's own help page.

### Grouping in `Group.format_commands`

- Visible commands are collected in `list_commands(ctx)` order, as today. Hidden commands are ignored entirely: they don't create a heading, influence the order of headings, or count toward any width or limit calculation.
- Commands whose `section` is `None` or exactly `"Commands"` are listed together under the existing default `Commands` heading, which is always written first.
- Every other distinct `section` value gets its own heading. These headings are written after the default one, in order of first appearance among the visible commands.
- Within each heading, commands keep their `list_commands` order. This applies equally to groups that override `list_commands`.
- A heading is only written if it has at least one visible command. If every visible command has a custom section, no `Commands` heading appears. If there are no visible commands, nothing is written.
- `CommandCollection` follows the same rules. Commands from different sources that have the same section are listed under one heading.

### Section names

- Names are used exactly as given, with no stripping, case folding, or other normalization. For example, `"commands"` and `"Commands "` are custom sections, distinct from `"Commands"` and from each other.
- The empty string is also a custom section, not equivalent to `None`. Its heading line is rendered as `:`.
- Only the default `Commands` heading is translated with gettext, as today. Custom names are never translated. Whether a command belongs to the default heading is decided by comparing with the untranslated string `"Commands"`, regardless of locale.

### Layout

- Each heading is rendered as its own formatter section with its own definition list, using `formatter.section(name)` and `formatter.write_dl(rows)`. Column widths are therefore computed separately for each section.
- The limit passed to `get_short_help_str` is calculated as it is today, once, from the longest name among *all* visible commands. The same limit is used for every command in every section.

### Unchanged output

- If no command has a custom section, help output is byte-for-byte identical to 8.5.1.
- The output of `Command.to_info_dict()` and `Group.to_info_dict()` is unchanged. `section` is not included.

## Constraints

- Keep all existing behaviour and tests passing.
- Do not rename or remove existing APIs, or change the meaning or order of existing parameters.
- Do not add new dependencies.

## Example

```python
import click

@click.group()
def cli():
    """Manage containers."""

@cli.command(section="Management Commands")
def image():
    """Manage images."""

@cli.command()
def run():
    """Run a container."""

@cli.group(section="Management Commands")
def volume():
    """Manage volumes."""
```

`cli --help` prints:

```text
Usage: cli [OPTIONS] COMMAND [ARGS]...

  Manage containers.

Options:
  --help  Show this message and exit.

Commands:
  run  Run a container.

Management Commands:
  image   Manage images.
  volume  Manage volumes.
```

