# Walkthrough video script (3 to 4 minutes)

Goal: show the pipeline end to end using outputs that already exist, plus one live Harbor nop and oracle run. Record in one take with a screen recorder (QuickTime: File > New Screen Recording). Budget about 20 minutes including setup and one retake.

## Before recording (5 minutes)

1. Pick the run and one validated task. Set these in the terminal you will record:

   ```bash
   cd ~/innodata-hack/task-factory
   RUN=dev1
   T=tasks/click@8.5.1-cf19179/option-exclusive-with
   ```

2. Warm the Docker cache so the live Harbor runs take seconds, not minutes. Run both commands from section 5 once, off camera. Then delete the output: `rm -rf /tmp/demo`.
3. Terminal font size 18 or larger, dark-on-light or light-on-dark, window at least 120 columns. Close notifications.
4. Open `docs/architecture.png` in Preview, ready to switch to.

Do not run `python3 -m factory propose` or `build` live. They call models for many minutes. Show their saved logs instead.

## Script

### 1. What it is (0:00 to 0:25)

Show: `docs/architecture.png`.

Say: "This is task-factory, our Track 1 entry. It takes pallets/click at release 8.5.1 and produces Harbor feature tasks automatically. One command runs baseline, proposal, build, validation and report. Orange boxes are model steps using Claude Code, blue boxes are plain Python, green boxes run in Docker."

### 2. Config and baseline (0:25 to 0:50)

```bash
cat factory.toml
python3 -m factory baseline --run $RUN
```

`baseline` returns from cache immediately and prints the regression test count.

Say: "The config pins the release tag and its full commit hash. The pipeline refuses to run if the tag resolves to anything else. Baseline builds the task image and runs click's suite twice in Docker. 2434 tests pass both times; those become the regression set. We exclude about 31,000 generated stress cases, one of which hangs on 2 CPUs, and we add the `less` pager to the image because 24 pager tests need it. Both are documented."

### 3. Proposal and selection (0:50 to 1:25)

```bash
head -40 runs/$RUN/llm/001-propose.prompt.md
python3 -c "import json; [print(f\"{i['category']:22} {i['id']}\") for i in json.load(open('runs/$RUN/candidates.json'))]"
cat runs/$RUN/selection.json
```

Say: "Opus gets a map of click's public API, the changelog and the list of upstream commits after our base, and proposes 12 features across 8 categories. Each idea names new symbols; we grep upstream main for them so we never generate a feature that already exists. Selection takes one idea per category with low text overlap. The list is ordered, so if a build fails, the next idea takes its place."

### 4. Build evidence (1:25 to 2:10)

```bash
ls runs/$RUN/llm/ | head -30
python3 -c "import json; s=json.load(open('runs/$RUN/tasks/option-exclusive-with.json')); print([a['ok'] for a in s['attempts']]); print('mutation', s['mutation']['score'], s['mutation']['killed'], '/', s['mutation']['total']); print('review', s['review']['rounds'])"
```

Say: "For each idea a Claude Code agent implements the feature and writes a new test file in its own git worktree. The pipeline takes the diff itself, reverts any edits to existing tests, and verifies in Docker: feature tests must fail at base, the full suite must pass with the change, and the feature tests are run twice to catch flakes. Failures go back to the same agent session. Here you can see the verify attempts. Then mutation testing: we break the solution line by line and the feature tests must catch it. Finally Opus writes the instruction and Sonnet checks it against the hidden tests."

All 7 tasks passed on the first attempt in this run, so the list prints `[True]`. Mention that the repair loop exists but did not need to fire.

### 5. The task package and a live Harbor run (2:10 to 3:15)

```bash
find $T -type f | sort
grep -A4 '\[metadata\]' $T/task.toml
head -30 $T/instruction.md
cat $T/tests/test.sh
```

Say: "This is one task. instruction.md is the only thing the solver sees. task.toml records the full base commit. The verifier restores the upstream tests from the base commit first, so a solver cannot edit them, then runs everything and grades per test."

```bash
harbor run -p $T -a nop    -k 1 -o /tmp/demo/nop    --no-delete -y
find /tmp/demo/nop -path '*verifier/reward.txt' -exec cat {} \;
harbor run -p $T -a oracle -k 1 -o /tmp/demo/oracle --no-delete -y
find /tmp/demo/oracle -path '*verifier/reward.txt' -exec cat {} \;
```

Say: "These are the exact commands from the guidelines. nop leaves the repo untouched: reward zero, and all regression tests still pass. oracle applies our reference patch: reward one."

### 6. Report (3:15 to 3:45)

```bash
cat runs/$RUN/REPORT.md
```

Say: "The report has the full validation matrix for all five tasks, every failure and repair, the surviving mutants, and the model cost. We built seven tasks, five primary ones in different categories and two extras. All seven pass nop zero and oracle one, mutation scores are between 0.75 and 1.0, and the whole run cost five dollars eighty-seven in model usage. We also document the pipeline bugs we hit, like a mutation-runner bug that produced fake perfect scores, and how we fixed them. Every prompt and reply is in the run folder. Thanks."

## After recording

- Trim dead time at the start and end. Keep it under 4 minutes.
- Upload <<FILL: where, e.g. YouTube unlisted or Google Drive with link sharing on>> and put the link in DECK.md slide 10 and the portal.
