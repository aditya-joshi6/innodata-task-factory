```json
{"fair": true, "gaps": []}
```

Every behaviour the hidden tests assert is stated in, or follows directly from, the task statement. That covers:

- the parsing rules and unit ordering
- the `default_unit` handling
- the exact error messages
- the canonical form, including dropped sub-millisecond fractions and the `-` prefix
- the `to_info_dict` keys
- the constructor errors
- the "same object" return for `timedelta` inputs
- the `DURATION` metavar and the CLI error output