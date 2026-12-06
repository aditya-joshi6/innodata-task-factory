# Run a default subcommand when none is named

Command line tools often want `tool file.txt` to be shorthand for `tool run file.txt`, while still offering other subcommands such as `tool status`. In Click this currently requires a third-party extension or an override of `Group.resolve_command`. Add a `default_command` parameter to `Group` that names the subcommand to use when the user does not name one.

## Requirements

### API

- `click.Group` (in `click.core`) accepts a new keyword parameter `default_command: str | None = None`, stored as `self.default_command`. It also works through `@click.group(default_command="run")`.
- With `None`, behaviour is unchanged.
- The constructor raises `ValueError` for incompatible parameters, with these exact messages:
  - `'default_command' cannot be combined with 'chain=True'.`
  - `'default_command' cannot be combined with 'invoke_without_command=True'.`

### Choosing the subcommand

After the group's own options are parsed:

- **No tokens remain:** the default command is invoked with no arguments. This applies to `cli`, `cli --verbose` (where `--verbose` is a group flag) and `cli --`.
- **The first token is a known subcommand**, after the usual `token_normalize_func` handling: that subcommand is invoked as usual.
- **The first token is not a known subcommand:** the default command is invoked with all remaining tokens, including the first. Tokens are forwarded as the user typed them, not normalized by the group. An empty string or `-` counts as an ordinary unknown token.

Only the first remaining token is checked against subcommand names, so `cli a status` passes both `a` and `status` to the default command.

### Options and `--`

- Options before the first positional token belong to the group. One the group does not know gives the usual no such option error and is not forwarded.
- The group consumes the first `--`, and the remaining tokens follow the rules above, even if the first one looks like an option:
  - `cli -- file.txt` behaves like `cli run file.txt`.
  - `cli -- status` invokes `status`.
  - `cli -- --upper a` behaves like `cli run --upper a`.
  - `cli -- -- --upper` behaves like `cli run -- --upper`.

### Invocation

- The group callback runs before the default command, as for any subcommand, and `ctx.invoked_subcommand` is the default command's name.
- The group's result callback processes the default command's return value as usual.
- The default command's context uses the `default_command` name as its `info_name`, so its usage line starts with `Usage: cli run`.

### Lookup

- The default command is looked up with `get_command` at invocation, so it may be registered after the group is created or provided by an overridden `get_command`.
- If it is needed but does not exist, `RuntimeError` is raised with the message `Default command {name!r} is not registered.`, for example `Default command 'nope' is not registered.` This happens before the group callback runs.
- A missing default command has no effect when the user names a known subcommand.

### Help and introspection

- When `no_args_is_help` is not given, it is `False` if `default_command` is set.
- With an explicit `no_args_is_help=True`, running the group with no arguments at all shows the group help, with Click's existing output and exit code for that case. `cli --verbose` still invokes the default command.
- When `subcommand_metavar` is not given and `default_command` is set, the usage line shows `[COMMAND] [ARGS]...`. An explicit `subcommand_metavar` is used unchanged.
- `cli --help` shows the group help.
- `to_info_dict` output is unchanged; it does not include `default_command`.

### Shell completion

- Completing the first token after `cli` still offers the group's subcommands.
- After an unknown first token, completion is for the default command: `cli file.txt --u` offers the `--upper` option of `run`.
- If the default command is not registered, completion does not raise. It falls back to the group's own completions, so `cli file.txt --v` offers the group's `--verbose`.

## Constraints

- Keep existing behaviour and existing tests passing.
- Do not rename or remove existing APIs, or change their signatures beyond adding the new parameter.
- Do not add dependencies.

## Example

```python
import click

@click.group(default_command="run")
@click.option("--verbose", is_flag=True)
def cli(verbose):
    pass

@cli.command()
@click.argument("files", nargs=-1)
@click.option("--upper", is_flag=True)
def run(files, upper):
    click.echo(f"run {list(files)} upper={upper}")

@cli.command()
def status():
    click.echo("status")
```

```console
$ cli
run [] upper=False
$ cli file.txt --upper
run ['file.txt'] upper=True
$ cli status
status
$ cli run status
run ['status'] upper=False
```
