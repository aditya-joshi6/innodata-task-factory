You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Accept dashes or underscores in `default_map` keys

Configuration files (TOML, YAML, and similar) commonly spell keys with dashes, such as `dry-run`, while the matching Click parameter is named `dry_run`. Likewise, a command may be named `run-tests` while its config section is stored as `run_tests`. Today these entries are silently ignored when the loaded config is passed as `default_map`, so every application has to rewrite its keys first. Add an opt-in `Context` setting that makes `default_map` lookups accept either spelling.

## Requirements

### The setting

- `click.Context` (in `click.core`) accepts a new optional keyword parameter: `normalize_default_map_keys: bool | None = None`.
- The resolved value is stored as the public attribute `Context.normalize_default_map_keys`, which is always a `bool`:
  - An explicit `True` or `False` is used as given, overriding the parent's value.
  - `None` inherits the parent context's value, or becomes `False` if there is no parent.
- It can be set through a command's or group's `context_settings`, and subcommands inherit it.

### Parameter lookup

When the setting is `True`, `Context.lookup_default(name, call=True)` resolves the key as follows:

1. If `name` is a key in `default_map`, use its value.
2. Otherwise, if `name.replace("_", "-")` is a key, use its value.
3. Otherwise, the result is the same as for any missing key today (`None`).

Details:

- Matching depends on key presence, not on the value. If the exact key is present, it wins even if its value is `None`, `False`, `0`, or `""`.
- Only the full underscore-to-dash replacement is tried. Looking up `"dry-run"` does not match a `dry_run` key, and looking up `"a_b_c"` does not match an `a-b_c` key.
- Callable values found through a dashed key behave exactly as for exact keys: they are invoked when `call=True` and returned uncalled when `call=False`.
- A `default_map` of `None` continues to work, with lookups returning `None`.
- The user's `default_map` must not be modified.

### Subcommand lookup

When a child context derives its `default_map` from `parent.default_map` using `info_name`, and the child's setting is `True`, the following keys are tried in order, and the first one present is used:

1. `info_name`
2. `info_name.replace("-", "_")`
3. `info_name.replace("_", "-")`

Details:

- Again, presence decides. If the first present key holds `{}` or `None`, that value is used and the search stops.
- The child's `default_map` is the same object stored in the parent's map, not a copy or a merge of several spellings.
- The child's own resolved setting (explicit or inherited) controls this step, not the parent's. A child with `True` under a parent with `False` normalizes, and a child with `False` under a parent with `True` does not.
- A `default_map` passed explicitly to the child is still used instead of one derived from the parent.

### Integration with parameter processing

A value found through a normalized key must be treated like any other `default_map` value everywhere:

- `ctx.get_parameter_source(name)` reports `ParameterSource.DEFAULT_MAP`.
- It overrides the parameter's own `default`, even if the value found is `None`.
- It is shown as the default in help output when `show_default` is enabled, for example `[default: 5]`.
- It goes through normal type conversion and validation, with the existing error messages unchanged.
- Precedence is unchanged: command line values and environment variables still take priority over `default_map`.
- Environment variable names and their resolution are not affected by the setting.

## Constraints

- When the setting is `False` (the default), behaviour must be identical to 8.5.1.
- Keep all existing tests passing, and do not rename or remove existing APIs or change existing signatures beyond adding the new parameter.
- Do not add new dependencies.
- Document the new parameter in the `Context` docstring and add a changelog entry.

## Example

```python
import click

@click.group(context_settings={"normalize_default_map_keys": True})
def cli():
    pass

@cli.command("run-tests")
@click.option("--dry-run", is_flag=True)
def run_tests(dry_run):
    click.echo(dry_run)

cli(default_map={"run_tests": {"dry-run": True}})
```

Invoking `run-tests` with no options prints `True`. Without the setting, it prints `False`.

