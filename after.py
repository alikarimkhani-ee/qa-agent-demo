"""
after.py  -  "LLM for judgment, Python for mechanics".

Python fetches, parses (preserving strikethrough), cross-checks constraints,
builds payloads and renders the report. The model only designs scenarios for
the ACTIVE requirements. A tiny on-disk cache means unchanged requirements
are not re-sent to the model on a re-run (deterministic dedup).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from mechanics import (
    fetch_page, parse_jira, parse_confluence, find_contradictions,
    build_qtest_payload, render_report, ROOT,
)
from llm import MockLLM

CACHE_FILE = ROOT / ".cache" / "published.json"


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text())
    return {}


def _save_cache(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, indent=2))


def run(llm=None, use_cache=False) -> dict:
    llm = llm or MockLLM()
    cache = _load_cache() if use_cache else {}

    # --- MECHANICS (free, deterministic) ---------------------------------
    jira = parse_jira(fetch_page("jira_PROJ-101.json"))
    conf = parse_confluence(fetch_page("confluence_login_spec.html"))

    active = [r for r in (jira + conf) if r.active]
    removed = [r.text for r in (jira + conf) if not r.active]
    contradictions = find_contradictions(jira, conf)          # pure arithmetic

    # Deduplicate identical requirement texts across the two sources.
    unique, seen = [], set()
    for r in active:
        h = hashlib.sha1(r.text.encode()).hexdigest()[:10]
        if h not in seen:
            seen.add(h)
            unique.append((h, r))

    # --- JUDGMENT (the only model spend) ---------------------------------
    # Deterministic dedup decides what the model even sees. Anything already
    # published (unchanged hash) is reused from disk -> zero model tokens.
    scenarios = []
    reused = 0
    to_design = []
    for h, r in unique:
        if use_cache and h in cache:            # unchanged -> skip the model
            scenarios.append(cache[h])
            reused += 1
        else:
            to_design.append((h, r))

    total_tokens = 0
    if to_design:                               # ONE batched call, not N calls
        req_block = "\n".join(f"- REQUIREMENT: {r.text}" for _, r in to_design)
        prompt = (
            "Design one test scenario per requirement below. "
            "Respond one line each as 'SCENARIO | <title> | <detail>'.\n"
            f"{req_block}"
        )
        out = llm.invoke(prompt)
        total_tokens = out.usage.total
        titles = [ln.split("|")[1].strip() for ln in out.text.splitlines() if "|" in ln]
        for (h, r), title in zip(to_design, titles or [r.text for _, r in to_design]):
            stub = {
                "title": title,
                "requirement": r.text,
                "action": "Submit valid input for this requirement",
                "expected": "Requirement is satisfied",
            }
            scenarios.append(stub)
            cache[h] = stub

    if use_cache:
        _save_cache(cache)

    # --- MECHANICS again: build payload + report (free) ------------------
    payload = build_qtest_payload(scenarios)
    _ = render_report(payload, contradictions, removed)   # rendered, never re-typed

    return {
        "label": "AFTER (judgment + mechanics)" + (" [re-run]" if reused else ""),
        "tokens": total_tokens,
        "test_cases": len(payload),
        "tested_deleted_requirement": any("phone number" in p["name"].lower() for p in payload),
        "contradictions_found": len(contradictions),
        "requirements_reused_from_cache": reused,
    }


if __name__ == "__main__":
    from pprint import pprint
    pprint(run())
