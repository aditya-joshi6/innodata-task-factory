"""Stage 1: propose feature ideas from the repository, then select a varied set."""

from __future__ import annotations

import re

from . import repo
from .config import Config
from .llm import LLM
from .util import extract_json, log

# Variation axes. Each selected task must come from a different axis, so tasks
# differ in which part of the library they change and how it is exercised.
CATEGORIES = {
    "param-type": "a new or extended ParamType: how a raw string is converted and validated",
    "option-semantics": "how an Option/Argument gathers, combines, or constrains its values",
    "help-and-usage": "what help pages, usage lines, or error messages render",
    "command-structure": "groups, subcommand lookup/aliasing/chaining, invocation flow",
    "context-and-defaults": "Context settings, default_map, envvar resolution, value sources",
    "testing-utilities": "CliRunner / Result capabilities for testing CLIs",
    "terminal-ui": "prompt/confirm/echo/style/progress behaviour (termui, utils)",
    "shell-completion": "shell completion candidates and behaviour",
}

PROMPT = """You are designing realistic feature-development tasks for the Python library `{name}` \
(a toolkit for building command-line interfaces), at release {base_ref} (commit {base_commit}).

A coding agent will later receive ONLY a written requirement and must implement the feature in the \
repository; hidden pytest tests will check it. Your job now is to propose {n} candidate features.

# Hard constraints for every feature
1. It is NEW functionality or a deliberate change of behaviour, never a bug fix.
2. It does not exist in the code at {base_ref}, and it is not one of the upstream changes listed below.
3. It is opt-in or backward compatible: every existing test in the repository must still pass unchanged.
4. It is fully testable offline and deterministically (CliRunner, direct API calls). No network, \
no real terminals, no timing, no OS-specific behaviour.
5. Size: {size_rule}
6. It reads like a plausible upstream feature request: it solves a real CLI-author problem and fits \
the library's existing design and naming.
7. Behaviour is pinned down precisely: exact parameter names, defaults, edge cases, and the exact text \
of any new error message, so tests can assert on it without guessing.

# Variation
Spread the proposals across these categories (use the category keys exactly), at least one per \
category where sensible:
{categories}

# Repository outline (public API at {base_ref})
{repo_map}

# Recent changelog (style reference; these already exist)
{changelog}

# Upstream changes after {base_ref} (do NOT propose these)
{upstream}

# Output
Return ONLY a JSON array of {n} objects with these keys:
- "id": short kebab-case slug, e.g. "option-mutually-exclusive"
- "title": one line
- "category": one of the category keys
- "summary": 2-3 sentences: the user problem and the feature
- "rules": array of precise behavioural rules (inputs -> outputs/errors, defaults, edge cases, exact messages)
- "public_api": array of new/changed public names with signatures, e.g. "Option(..., exclusive_with: str | list[str] | None = None)"
- "symbols": array of 1-4 distinctive new identifiers (parameter/class/function names) introduced
- "files": array of source files likely touched, e.g. "src/click/core.py"
- "test_plan": array of 5-10 concrete test scenarios
- "difficulty": "easy" | "medium" | "hard"
"""


def propose(cfg: Config, llm: LLM, n: int) -> list[dict]:
    prompt = PROMPT.format(
        name=cfg.repo["name"], base_ref=cfg.repo["base_ref"], base_commit=cfg.base_commit, n=n,
        size_rule=cfg.gen.get("size_rule", "a focused change of roughly 40-250 lines of library code, touching 1-3 source files."),
        categories="\n".join(f"- {k}: {v}" for k, v in CATEGORIES.items()),
        repo_map=repo.repo_map(cfg), changelog=repo.changelog_head(cfg),
        upstream=repo.upstream_changes(cfg) or "(none)")
    required = {"id", "title", "category", "summary", "rules"}
    ideas = []
    for attempt in range(3):
        reply = llm.ask(prompt, cfg.llm["propose_model"], "propose", cwd=cfg.clone_dir)
        try:
            parsed = extract_json(reply)
        except ValueError:
            parsed = []
        ideas = [i for i in parsed if isinstance(i, dict) and required <= i.keys()] if isinstance(parsed, list) else []
        if len(ideas) >= max(3, n // 2):
            break
        log(f"propose attempt {attempt + 1}: reply had {len(ideas)} well-formed ideas; retrying")
        prompt += ("\n\nIMPORTANT: you have no tools in this step. Do not write tool calls. Use the outline above "
                   "and reply with ONLY the JSON array of feature objects.")
    if not ideas:
        raise RuntimeError("proposer returned no well-formed ideas after 3 attempts")
    out = []
    for idea in ideas:
        idea["id"] = re.sub(r"[^a-z0-9-]+", "-", idea["id"].lower()).strip("-")[:48]
        if idea.get("category") not in CATEGORIES:
            log(f"drop {idea['id']}: unknown category {idea.get('category')}")
            continue
        clash = repo.exists_upstream(cfg, idea.get("symbols", []))
        if clash:
            log(f"drop {idea['id']}: symbols already upstream: {clash}")
            idea["rejected"] = f"exists upstream: {clash}"
        out.append(idea)
    return out


def _tokens(idea: dict) -> set[str]:
    text = " ".join([idea["title"], idea["summary"], *idea.get("rules", [])]).lower()
    return set(re.findall(r"[a-z_]{4,}", text))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / max(1, len(a | b))


def select(ideas: list[dict], k: int, max_sim: float = 0.3) -> list[dict]:
    """Greedy diverse ordering: distinct category, distinct primary file, low text overlap.

    Returns ALL eligible ideas ordered by preference; the build stage takes them in order
    until k tasks validate, so a failed idea is replaced by the next most-distinct one.
    """
    pool = [i for i in ideas if not i.get("rejected")]
    rank = {"medium": 0, "hard": 1, "easy": 2}
    pool.sort(key=lambda i: rank.get(i.get("difficulty"), 3))
    chosen: list[dict] = []
    for strict in (True, False):
        for idea in pool:
            if idea in chosen:
                continue
            cats = {c["category"] for c in chosen}
            if strict and idea["category"] in cats:
                continue
            if any(jaccard(_tokens(idea), _tokens(c)) > max_sim for c in chosen):
                continue
            chosen.append(idea)
    for idea in pool:
        if idea not in chosen:
            chosen.append(idea)
    return chosen
