"""Mutation testing: do the feature tests catch deliberately broken solutions?

Mutants are generated deterministically (no LLM) from the lines the reference
solution ADDS to the library. A mutant is killed when at least one
fail_to_pass test stops passing.
"""

from __future__ import annotations

import random
import re
from pathlib import Path

from . import sandbox
from .config import Config
from .util import git

OPERATORS: list[tuple[str, str, str]] = [
    ("cmp-eq", r" == ", " != "),
    ("cmp-ne", r" != ", " == "),
    ("cmp-le", r" <= ", " > "),
    ("cmp-ge", r" >= ", " < "),
    ("cmp-lt", r" < ", " >= "),
    ("cmp-gt", r" > ", " <= "),
    ("bool-and", r" and ", " or "),
    ("bool-or", r" or ", " and "),
    ("const-true", r"\bTrue\b", "False"),
    ("const-false", r"\bFalse\b", "True"),
    ("in-notin", r" not in ", " in "),
    ("is-isnot", r" is not ", " is "),
]
SKIP = re.compile(r"^\s*(#|@|def |class |else:|try:|finally:|except\b|\"\"\"|'''|$|\)|\]|\})")


def added_lines(patch: str) -> list[tuple[str, int, str]]:
    """(file, new_lineno, text) for '+' lines in src/*.py of a unified diff."""
    out, f, ln = [], None, 0
    for line in patch.splitlines():
        if line.startswith("+++ "):
            f = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            ln = int(re.search(r"\+(\d+)", line).group(1))
        elif f and f.endswith(".py") and f.startswith("src/"):
            if line.startswith("+"):
                out.append((f, ln, line[1:]))
                ln += 1
            elif not line.startswith("-"):
                ln += 1
    return out


def _in_docstring_lines(text: str) -> set[int]:
    inside, lines = False, set()
    for i, line in enumerate(text.splitlines(), 1):
        n = line.count('"""') + line.count("'''")
        if inside or n:
            lines.add(i)
        if n % 2 == 1:
            inside = not inside
    return lines


def candidates(worktree: Path, patch: str) -> list[dict]:
    muts = []
    doc_cache: dict[str, set[int]] = {}
    for f, ln, text in added_lines(patch):
        if SKIP.match(text):
            continue
        doc = doc_cache.setdefault(f, _in_docstring_lines((worktree / f).read_text()))
        if ln in doc:
            continue
        indent = text[: len(text) - len(text.lstrip())]
        stripped = text.strip()
        for name, pat, rep in OPERATORS:
            if re.search(pat, text):
                muts.append({"file": f, "line": ln, "op": name, "new": re.sub(pat, rep, text, count=1)})
        m = re.match(r"(\s*)(if|elif|while) (.+):\s*$", text)
        if m:
            muts.append({"file": f, "line": ln, "op": "negate-cond",
                         "new": f"{m.group(1)}{m.group(2)} not ({m.group(3)}):"})
        m = re.match(r"(\s*)return (.+)$", text)
        if m and m.group(2).strip() not in ("None",):
            muts.append({"file": f, "line": ln, "op": "return-none", "new": f"{m.group(1)}return None"})
        if not stripped.endswith((":", ",", "(", "[", "{", "\\")) and not stripped.startswith(("return", "raise", "yield")):
            muts.append({"file": f, "line": ln, "op": "delete-stmt", "new": f"{indent}pass"})
        if stripped.startswith("raise "):
            muts.append({"file": f, "line": ln, "op": "drop-raise", "new": f"{indent}pass"})
    return muts


def _render(worktree: Path, mut: dict) -> str | None:
    """Apply one mutant to the worktree, return full patch vs base, then restore."""
    p = worktree / mut["file"]
    orig = p.read_text()
    lines = orig.splitlines(keepends=True)
    i = mut["line"] - 1
    nl = "\n" if lines[i].endswith("\n") else ""
    lines[i] = mut["new"] + nl
    new = "".join(lines)
    try:
        compile(new, str(p), "exec")
    except SyntaxError:
        return None
    p.write_text(new)
    try:
        git(worktree, "add", "-N", "src")  # include new (untracked) source files in the diff
        return git(worktree, "diff", "HEAD", "--", "src")
    finally:
        p.write_text(orig)


def mutation_test(cfg: Config, worktree: Path, patch: str, feature_tests: dict[str, str],
                  f2p: list[str], seed: str) -> dict:
    """worktree must have the solution applied (unstaged) on top of the base commit."""
    rng = random.Random(seed)
    muts = candidates(worktree, patch)
    rng.shuffle(muts)
    picked, patches = [], []
    for m in muts:
        if len(picked) >= cfg.gen["max_mutants"]:
            break
        rendered = _render(worktree, m)
        if rendered:
            picked.append(m)
            patches.append(rendered)
    if not picked:
        return {"score": None, "mutants": [], "note": "no mutable lines"}
    targets = " ".join(f"tests/{n}" for n in feature_tests)
    outs = sandbox.run_mutants(cfg, patches, feature_tests, targets)
    killed, valid = 0, []
    for m, o in zip(picked, outs):
        res = o["results"]
        if o["status"] == "applyfail" or (o["status"] == "done" and not res):
            m["killed"] = None  # mutant did not run (patch/pytest error): excluded, never counted as killed
            continue
        failing = [t for t in f2p if res.get(t) != "passed"]
        m["killed"] = bool(failing) or o["status"] == "timeout"
        m["killed_by"] = failing[:3]
        killed += m["killed"]
        valid.append(m)
    if not valid:
        return {"score": None, "mutants": [], "note": "no applicable mutants"}
    return {"score": round(killed / len(valid), 3), "killed": killed, "total": len(valid), "mutants": valid}
