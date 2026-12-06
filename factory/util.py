from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def run(cmd: list[str], cwd: Path | None = None, check: bool = True,
        input: str | None = None, timeout: float | None = None) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, input=input, timeout=timeout)
    if check and p.returncode != 0:
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(cmd)}\n{p.stdout[-3000:]}\n{p.stderr[-3000:]}")
    return p


def git(repo: Path, *args: str, check: bool = True) -> str:
    return run(["git", *args], cwd=repo, check=check).stdout


def read_json(p: Path, default=None):
    return json.loads(p.read_text()) if p.exists() else default


def write_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n")


def extract_json(text: str):
    """Pull the first JSON object/array out of an LLM reply (tolerates ``` fences)."""
    s = text.strip()
    if "```" in s:
        parts = s.split("```")
        for part in parts[1::2]:
            part = part.split("\n", 1)[1] if part.startswith(("json", "JSON")) else part
            try:
                return json.loads(part)
            except json.JSONDecodeError:
                continue
    pairs = sorted((("[", "]"), ("{", "}")), key=lambda oc: (s.find(oc[0]) == -1, s.find(oc[0])))
    for opener, closer in pairs:
        i, j = s.find(opener), s.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(s[i:j + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError(f"no JSON found in model reply: {s[:500]}")
