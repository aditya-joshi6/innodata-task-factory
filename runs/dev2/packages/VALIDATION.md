# task-factory run `dev2`

- Repository: https://github.com/pallets/click.git @ `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
- Baseline: 2434 upstream tests pass (2 runs, flaky excluded); 0 failing; 25 skipped
- Candidates proposed: 12; built: 5; failed: 0
- LLM calls: 16; model time 760s; reported cost $4.42

## Validation matrix

| task | category | fail_to_pass | pass_to_pass | nop reward | oracle reward | mutation score | verify attempts | instruction fair | harbor |
|---|---|---|---|---|---|---|---|---|---|
| `duration-param-type` | param-type | 70 | 2434 | 0.0 | 1.0 | 0.727 (8/11) | 1 | yes | PASS |
| `group-default-command` | command-structure | 28 | 2434 | 0.0 | 1.0 | 0.833 (10/12) | 1 | yes | PASS |
| `option-value-separator` | option-semantics | 34 | 2434 | 0.0 | 1.0 | 0.917 (11/12) | 1 | yes | PASS |
| `prompt-max-attempts` | terminal-ui | 18 | 2434 | 0.0 | 1.0 | 1.0 (12/12) | 1 | yes | PASS |
| `strict-default-map` | context-and-defaults | 15 | 2434 | 0.0 | 1.0 | 0.833 (10/12) | 1 | yes | PASS |

Expected: nop = 0.0, oracle = 1.0.

## Failure cases


## Surviving mutants

- `duration-param-type` src/click/types.py:598 [delete-stmt] `pass`
- `duration-param-type` src/click/types.py:596 [delete-stmt] `pass`
- `duration-param-type` src/click/types.py:719 [delete-stmt] `pass`
- `group-default-command` src/click/core.py:2062 [delete-stmt] `pass`
- `group-default-command` src/click/core.py:2126 [delete-stmt] `pass`
- `option-value-separator` src/click/core.py:3610 [delete-stmt] `pass`
- `strict-default-map` src/click/core.py:347 [delete-stmt] `pass`
- `strict-default-map` src/click/core.py:1397 [return-none] `return None`
