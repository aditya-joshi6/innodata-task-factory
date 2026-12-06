"""Thin wrapper over headless Claude Code (`claude -p`).

Two modes:
  ask()   - single-shot text/JSON answer, no tools.
  agent() - agentic run inside a working directory with file + shell tools.
Every call is logged (prompt, reply, cost) to the run's llm/ folder.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from .util import log, run

AGENT_TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash"]


@dataclass
class LLM:
    log_dir: Path
    calls: list = field(default_factory=list)

    def _invoke(self, prompt: str, model: str, cwd: Path, tools: list[str] | None,
                tag: str, resume: str | None = None, timeout: float = 1800) -> dict:
        cmd = ["claude", "-p", "--output-format", "json", "--model", model]
        if tools:
            cmd += ["--permission-mode", "acceptEdits", "--allowedTools", *tools]
        else:
            cmd += ["--tools", ""]
        if resume:
            cmd += ["--resume", resume]
        env_note = "ANTHROPIC_API_KEY" if os.environ.get("ANTHROPIC_API_KEY") else "claude login"
        t0 = time.time()
        log(f"llm[{tag}] model={model} tools={'yes' if tools else 'no'} auth={env_note}")
        p = run(cmd, cwd=cwd, input=prompt, check=False, timeout=timeout)
        dt = time.time() - t0
        try:
            out = json.loads(p.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(f"claude CLI failed (rc={p.returncode}): {p.stdout[-2000:]} {p.stderr[-2000:]}")
        if out.get("is_error"):
            raise RuntimeError(f"claude CLI error: {out.get('result')}")
        rec = {"tag": tag, "model": model, "seconds": round(dt, 1),
               "cost_usd": out.get("total_cost_usd"), "turns": out.get("num_turns"),
               "session_id": out.get("session_id")}
        self.calls.append(rec)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        n = len(self.calls)
        (self.log_dir / f"{n:03d}-{tag}.prompt.md").write_text(prompt)
        (self.log_dir / f"{n:03d}-{tag}.reply.md").write_text(out.get("result") or "")
        log(f"llm[{tag}] done in {dt:.0f}s cost=${(out.get('total_cost_usd') or 0):.2f}")
        return out

    def ask(self, prompt: str, model: str, tag: str, cwd: Path) -> str:
        return self._invoke(prompt, model, cwd, None, tag)["result"]

    def agent(self, prompt: str, model: str, tag: str, cwd: Path,
              resume: str | None = None) -> dict:
        return self._invoke(prompt, model, cwd, AGENT_TOOLS, tag, resume=resume)

    def total_cost(self) -> float:
        return round(sum(c["cost_usd"] or 0 for c in self.calls), 2)
