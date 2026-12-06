# Split each value of a `multiple` option on a separator

Users often expect `--tag a,b --tag c` to work, but an option with `multiple=True` only accepts several values when the option itself is repeated. Developers work around this with custom types or callbacks, which then behave inconsistently across the command line, environment variables and configuration defaults. Add a `value_separator` parameter to `click.Option` that splits each supplied string into several values, each of which is then converted by the option's type.

## Requirements

### API

- `Option` (in `click.core`) accepts a new keyword parameter `value_separator: str | None = None`, stored as `self.value_separator`. It also works through `@click.option(...)`.
- With `None`, behaviour is unchanged.
- The separator may be longer than one character, e.g. `"::"`.

### Splitting rules

- Split the string on the exact separator, then strip whitespace around each piece: `" a, b c "` gives `("a", "b c")`.
- Splitting happens before type conversion. With `type=int`, `1, 2` gives `(1, 2)`, and `1,x` gives the type's usual error for the piece: `'x' is not a valid integer.`
- If any piece is empty after stripping, raise `BadParameter` associated with that option (its `param` is the option), with this exact message:

  ```
  {value!r} contains an empty value.
  ```

  `value` is the whole original string, unsplit and unstripped, e.g. `'a,,b' contains an empty value.` The strings `",a"`, `"a,"`, `"a, ,b"`, `","`, `" "` and `""` are all errors too.
- During resilient parsing (`ctx.resilient_parsing`, used for shell completion), empty pieces must not raise. Drop them instead.

### Value sources

- **Command line:** each occurrence is split, and the results are flattened in command-line order. `--tag a,b --tag c` gives `("a", "b", "c")`. An empty string given explicitly is an error, as above. If the option is not given and has no default, the result is still `()`.
- **Optional value:** with `is_flag=False, flag_value="x,y"`, the `flag_value` used when the option is given without a value is never split. `--tag a,b --tag` gives `("a", "b", "x,y")`.
- **Environment variable:** for both an explicit `envvar` and one derived from `auto_envvar_prefix`, the value is split on `value_separator` instead of by the type's `split_envvar_value`, whatever the type (including `click.Path`). The same stripping and empty-piece rules apply. An empty environment variable is still treated as unset, but a whitespace-only one such as `" "` is an error.
- **`default_map`:** a string is split by the same rules, including when it is returned by a callable in the map. An empty string is an error. A list or tuple is used as is, and its items are not split, stripped or checked for emptiness. This must also hold when `Context.invoke` fills in a command's missing parameters from `default_map`.
- **`default`:** the option's own `default` is never split. `default=["a, b", ""]` gives `("a, b", "")`.

### Help output

- When no explicit `metavar` is given, append `[{sep}...]` to the automatic metavar:
  - `--tag TEXT[,...]`
  - `--tag INTEGER[::...]` for `type=int` and separator `"::"`
  - `--tag [a|b][,...]` for a `Choice` type
- An explicit `metavar` is shown unchanged.
- The output of `to_info_dict` is unchanged: it has no new key for this parameter.

### Invalid configurations

When `value_separator` is not `None`, constructing the option raises `TypeError` with these exact messages. Check them in this order, so that the first matching problem is reported:

1. The separator is an empty string: `'value_separator' must not be empty.`
2. `multiple` is not enabled: `'value_separator' requires 'multiple=True'.`
3. `nargs` is not 1, including when it is implied by a tuple type such as `type=(str, int)`: `'value_separator' requires 'nargs=1'.`
4. A prompt is configured: `'value_separator' cannot be combined with 'prompt'.`

## Example

```python
@click.command()
@click.option("--tag", multiple=True, value_separator=",", envvar="TAG")
def build(tag):
    click.echo(repr(tag))
```

```console
$ build --tag a,b --tag c
('a', 'b', 'c')
$ TAG="a b, c" build
('a b', 'c')
$ build --tag a,,b
Usage: build [OPTIONS]
Try 'build --help' for help.

Error: Invalid value for '--tag': 'a,,b' contains an empty value.
```

## Constraints

- Keep all existing behaviour and existing tests passing. Options that do not set `value_separator` must be unaffected.
- Do not rename or remove existing APIs, or change the meaning of existing parameters.
- Do not add third-party dependencies.
- Document the new parameter in the `Option` docstring and the options documentation, and add a changelog entry.
