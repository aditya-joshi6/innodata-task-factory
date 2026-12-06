You are working in a git checkout of the Python library `click`. Implement the task below in the library source. The task statement is the complete specification.

You may run the existing test suite and write your own tests with this interpreter:
  PYTHONPATH=src ~/innodata-hack/task-factory/work/venv/bin/python -m pytest -q -p no:cacheprovider tests/
Do not modify or delete existing tests. Do not commit. Finish with a 3-line summary.

--- TASK STATEMENT ---
# Declare mutually exclusive options with `Option(exclusive_with=...)`

Many command line tools have options that must not be combined, such as `--json` and `--yaml`, or `--quiet` and `--verbose`. Click has no built-in way to express this, so authors write the same checks by hand inside their callbacks, with inconsistent error messages. Add an `exclusive_with` argument to `Option` so that Click itself rejects conflicting parameters with a consistent usage error.

## Requirements

### Public API

`click.Option` (in `click.core`) accepts a new keyword argument, which also works through `@click.option(...)`:

```python
exclusive_with: str | collections.abc.Sequence[str] | None = None
```

- The value is stored on the instance as `Option.exclusive_with: tuple[str, ...]`.
  - `None` or an empty sequence becomes `()`.
  - A single string is one name: `"yaml"` becomes `("yaml",)`.
  - Any other sequence becomes a tuple in the same order.
- Values are parameter **names** (Python identifiers such as `"yaml"` or `"as_yaml"`), not flags such as `"--yaml"`.
- The output of `Option.to_info_dict()` is unchanged and does not include `exclusive_with`.

### When parameters conflict

- Two parameters conflict when one is an option that names the other in `exclusive_with` and both were explicitly provided.
- A parameter is explicitly provided when `ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`. This includes environment variables resolved through `auto_envvar_prefix`.
- Values from `DEFAULT`, `DEFAULT_MAP` and `PROMPT` never conflict.
- Only the source matters, not the value. An explicit value equal to the default still counts, so `--no-json` is an explicit use of `--json/--no-json`.
- The relation is symmetric. Declaring it on one option is enough, and the order of use on the command line does not matter.
- The other parameter may be an `Argument`. An omitted optional argument, such as one with `nargs=-1`, is not explicitly provided.
- Names that match no parameter of the command are silently ignored. This includes flag strings such as `"--yaml"`.
- An option's own name in its `exclusive_with` is also ignored.
- Ignored names do not stop the remaining names from being checked.

### When the check runs

- The check runs in `Command.parse_args`, after all parameters have been processed and before the error for unexpected extra arguments is raised. The command callback is never invoked on conflict.
- It applies equally to groups. A conflict between a group's own options is reported before the group callback or any subcommand runs.
- When `ctx.resilient_parsing` is true, the check is skipped and parsing completes normally.

### Error

On conflict, raise a plain `click.UsageError` (not a subclass) with the current context attached and exactly this message:

```text
Option '{a}' cannot be used together with '{b}'.
```

- `{a}` is the first entry of `opts` of the option that **declares** `exclusive_with`, regardless of the order of use.
- `{b}` is the first entry of `opts` of the other parameter if it is an option. If it is an `Argument`, `{b}` is its `human_readable_name`, for example `FILES`, or its `metavar` if one is set.
- "First entry" follows declaration order, not the flag the user typed. An option declared as `"-j", "--json", "as_json"` is reported as `-j`, even when invoked as `--json`.
- If an option's `opts` is empty, use its name instead.

Only the first conflicting pair is reported. Visit options in the command's parameter declaration order, and for each option visit its `exclusive_with` names in the given order.

Several options can share one parameter name, such as `--json` and `--yaml` both storing to `format` through `flag_value`. If `exclusive_with` refers to such a name, `{b}` must be the option the user actually invoked on the command line. If none was invoked there, use the first one declared.

## Example

```python
@click.command()
@click.option("--json", is_flag=True, exclusive_with="yaml")
@click.option("--yaml", is_flag=True)
def export(json, yaml):
    click.echo(f"json={json} yaml={yaml}")
```

Running `export --yaml --json` exits with code 2, and the output ends with:

```text
Error: Option '--json' cannot be used together with '--yaml'.
```

Running `export --json` or `export --yaml` alone works as before.

## Constraints

- Commands that do not use `exclusive_with` must behave exactly as before, and the existing test suite must keep passing.
- Do not rename or remove existing APIs, or change their signatures other than by adding this argument.
- Do not add dependencies.
- Follow the project's conventions: type annotations, translatable user-facing messages, docstrings, and a changelog entry.

