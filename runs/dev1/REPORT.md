# task-factory run `dev1`

- Repository: https://github.com/pallets/click.git @ `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
- Baseline: 2434 upstream tests pass (2 runs, flaky excluded); 0 failing; 25 skipped
- Candidates proposed: 12; built: 7; failed: 0
- LLM calls: 22; model time 10353s; reported cost $5.87

## Validation matrix

| task | category | fail_to_pass | pass_to_pass | nop reward | oracle reward | mutation score | verify attempts | instruction fair | harbor |
|---|---|---|---|---|---|---|---|---|---|
| `bytesize-param-type` | param-type | 93 | 2434 | 0.0 | 1.0 | 0.909 (10/11) | 1 | yes | PASS |
| `command-aliases` | command-structure | 13 | 2434 | 0.0 | 1.0 | 0.75 (9/12) | 1 | yes | PASS |
| `default-map-key-normalization` | context-and-defaults | 30 | 2434 | 0.0 | 1.0 | 0.917 (11/12) | 1 | yes | PASS |
| `group-command-sections` | help-and-usage | 13 | 2434 | 0.0 | 1.0 | 0.909 (10/11) | 1 | yes | PASS |
| `option-exclusive-with` | option-semantics | 21 | 2434 | 0.0 | 1.0 | 1.0 (12/12) | 1 | yes | PASS |
| `prompt-max-attempts` | terminal-ui | 15 | 2434 | 0.0 | 1.0 | 0.917 (11/12) | 1 | yes | PASS |
| `result-check-exit-code` | testing-utilities | 15 | 2434 | 0.0 | 1.0 | 1.0 (10/10) | 1 | yes | PASS |

Expected: nop = 0.0, oracle = 1.0.

## Failure cases


## Surviving mutants

- `bytesize-param-type` src/click/types.py:821 [delete-stmt] `pass`
- `command-aliases` src/click/core.py:2233 [is-isnot] `if rv is None and cmd_name in self.commands:`
- `command-aliases` src/click/core.py:2167 [return-none] `return None`
- `command-aliases` src/click/core.py:2013 [return-none] `return None`
- `default-map-key-normalization` src/click/core.py:826 [return-none] `return None`
- `group-command-sections` src/click/core.py:1041 [delete-stmt] `pass`
- `prompt-max-attempts` src/click/core.py:2975 [delete-stmt] `pass`
