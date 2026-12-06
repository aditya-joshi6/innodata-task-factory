"""Validation evidence report (markdown + json) for a run."""

from __future__ import annotations

from pathlib import Path

from .config import Config
from .util import read_json, write_json


def write_report(cfg: Config, run: Path) -> Path:
    base = read_json(cfg.baseline_file, {})
    val = read_json(run / "validation.json", {})
    calls = read_json(run / "llm_calls.json", [])
    states = {p.stem: read_json(p) for p in (run / "tasks").glob("*.json") if not p.stem.endswith(".error")}
    errors = {p.stem.removesuffix(".error"): read_json(p) for p in (run / "tasks").glob("*.error.json")}
    cands = read_json(run / "candidates.json", [])

    rows, summary = [], []
    for tid, st in sorted(states.items()):
        if st.get("status") != "built":
            continue
        v = val.get(tid, {})
        mt = st.get("mutation", {})
        rows.append(
            f"| `{tid}` | {st['idea']['category']} | {len(st['fail_to_pass'])} | {len(st['pass_to_pass'])} "
            f"| {v.get('nop', {}).get('reward')} | {v.get('oracle', {}).get('reward')} "
            f"| {mt.get('score')} ({mt.get('killed')}/{mt.get('total')}) | {len(st['attempts'])} "
            f"| {'yes' if st['review'].get('final_fair') else 'no'} | {'PASS' if v.get('ok') else '—'} |")
        summary.append({"id": tid, "category": st["idea"]["category"], "f2p": len(st["fail_to_pass"]),
                        "p2p": len(st["pass_to_pass"]), "nop": v.get("nop", {}).get("reward"),
                        "oracle": v.get("oracle", {}).get("reward"), "mutation": mt.get("score"),
                        "verify_attempts": len(st["attempts"]), "fair": st["review"].get("final_fair"),
                        "harbor_ok": v.get("ok")})

    cost = round(sum(c.get("cost_usd") or 0 for c in calls), 2)
    secs = round(sum(c.get("seconds") or 0 for c in calls))
    md = [
        f"# task-factory run `{run.name}`",
        "",
        f"- Repository: {cfg.repo['url']} @ `{cfg.repo['base_ref']}` (`{cfg.base_commit}`)",
        f"- Baseline: {len(base.get('passed', []))} upstream tests pass (2 runs, flaky excluded); "
        f"{len(base.get('failed', []))} failing; {len(base.get('skipped', []))} skipped",
        f"- Candidates proposed: {len(cands)}; built: {len(rows)}; failed: {len(errors)}",
        f"- LLM calls: {len(calls)}; model time {secs}s; reported cost ${cost}",
        "",
        "## Validation matrix",
        "",
        "| task | category | fail_to_pass | pass_to_pass | nop reward | oracle reward | mutation score | verify attempts | instruction fair | harbor |",
        "|---|---|---|---|---|---|---|---|---|---|",
        *rows,
        "",
        "Expected: nop = 0.0, oracle = 1.0.",
        "",
        "## Failure cases",
        "",
    ]
    for tid, st in sorted(states.items()):
        for i, a in enumerate(st.get("attempts", [])):
            if not a.get("ok"):
                first = (a.get("problems") or ["?"])[0].splitlines()[0][:200]
                md.append(f"- `{tid}` verify attempt {i + 1} failed: {first} → repaired automatically"
                          if st.get("status") == "built" else f"- `{tid}` attempt {i + 1}: {first}")
    for tid, e in sorted(errors.items()):
        md.append(f"- `{tid}` abandoned: {e['error'].splitlines()[0][:200]}")
    for c in cands:
        if c.get("rejected"):
            md.append(f"- idea `{c['id']}` rejected before build: {c['rejected']}")
    md += ["", "## Surviving mutants", ""]
    for tid, st in sorted(states.items()):
        for m in st.get("mutation", {}).get("mutants", []):
            if m.get("killed") is False:
                md.append(f"- `{tid}` {m['file']}:{m['line']} [{m['op']}] `{m['new'].strip()[:100]}`")
    p = run / "REPORT.md"
    p.write_text("\n".join(md) + "\n")
    write_json(run / "summary.json", {"run": run.name, "cost_usd": cost, "tasks": summary})
    (cfg.tasks_dir / "VALIDATION.md").write_text("\n".join(md) + "\n") if cfg.tasks_dir.exists() else None
    return p
