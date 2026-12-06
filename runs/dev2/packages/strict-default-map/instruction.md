# Reject unknown keys in `default_map`

Applications often load `Context.default_map` from a configuration file. If a user misspells a key in that file, Click silently ignores it, and the user never learns that the setting had no effect. Add an opt-in context setting, `strict_default_map`, that reports unknown keys as a usage error.

## Requirements

### The setting

- `click.Context` (in `click.core`) accepts a new keyword parameter `strict_default_map: bool | None = None`. Like other context parameters, it can be given through a command's `context_settings` or as an extra keyword argument to `make_context()` or `main()`.
- The resolved value is available as the attribute `ctx.strict_default_map`, which is always a `bool`:
  - `True` or `False` is used as given.
  - `None` inherits the parent context's resolved value, or is `False` for a root context.
- A child command can opt out of an inherited `True` with `context_settings={"strict_default_map": False}`. Its own children then inherit `False`.
- When the value is `False`, behaviour is unchanged.

### Which keys are known

When the value is `True`, each command checks the top-level keys of its own `ctx.default_map` while parsing its arguments.

- A key is known if it equals the `name` of any parameter returned by the command's `get_params(ctx)`. This includes arguments, hidden parameters, and parameters with `expose_value=False`. Option strings do not count: for `--long-name` declared with the name `renamed`, only `renamed` is known, not `long_name` or `--long-name`.
- For a `Group`, a key is also known if `get_command(ctx, key)` returns a command. Use `get_command` rather than `list_commands`, so that lazily loaded commands are recognized. Call it only for keys that are not parameter names.
- A subcommand's section is checked only when that subcommand is invoked, and only against that subcommand's own parameters (and its own subcommands, if it is a group). Parameter names of the parent are not known to the subcommand.
- A `default_map` that is `None` or empty always passes.
- If a group has a parameter with the same name as one of its subcommands, the subcommand's inherited `default_map` may be a plain value such as a string, not a mapping. In that case there are no keys to check, and the check passes.

### The error

Unknown keys raise a plain `click.UsageError` (not a subclass) attached to the context of the command being checked, so it exits with code 2 and shows that command's usage. The messages are exactly:

- One unknown key: `Unknown default_map key {key!r}.`
- Several unknown keys, reported in a single error: `Unknown default_map keys {keys}.`, where `{keys}` is the `repr()` of each unknown key, joined by `, ` in mapping order.

For example:

```
Unknown default_map key 'nmae'.
Unknown default_map keys 'z', "it's", 'a'.
```

Keys that are not strings are formatted the same way, for example `Unknown default_map key 1.`

### When the check runs

- It runs after all of the command's parameters have been processed. It therefore also covers a `default_map` assigned by a parameter callback, such as an eager `--config` option, and errors from individual parameters are reported first.
- It runs before the check for unexpected extra arguments, so unknown keys are reported in preference to that error.
- For a group, it runs before the group callback is invoked and before any subcommand is parsed.
- It is skipped when `resilient_parsing=True`. `ctx.strict_default_map` still holds its resolved value in that case.
- `--help` still works when there are unknown keys.

## Example

```python
import click

@click.group(context_settings={"strict_default_map": True})
@click.option("--debug/--no-debug")
def cli(debug):
    pass

@cli.command()
@click.option("--port", default=8000)
def runserver(port):
    click.echo(f"Serving on port {port}")

cli(default_map={"debug": True, "runserver": {"prot": 5000}})
```

Running `cli runserver` fails with:

```
Usage: cli runserver [OPTIONS]
Try 'cli runserver --help' for help.

Error: Unknown default_map key 'prot'.
```

## Constraints

- Existing behaviour must not change unless `strict_default_map` is enabled, and the existing test suite must keep passing.
- Do not rename or remove existing APIs, or change existing signatures other than adding the new `Context` parameter.
- Do not add new dependencies.
- Follow the conventions of the codebase: type annotations, translatable user-facing messages, docstrings for the new parameter and attribute, and a changelog entry.
