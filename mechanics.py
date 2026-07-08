"""
mechanics.py  -  the deterministic half.

Everything here is plain Python: fetching, parsing, payload construction,
report rendering. No model involved, so it is free, exact, and unit-testable.
This is the `fetch_*.py` / `publish_*.py` layer from the diagram.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CACHE = ROOT / ".cache"          # "pulled to disk" lives here


# --------------------------------------------------------------------------- #
# 1. FETCH  -  pull remote pages to local disk (scripts, not the model)
# --------------------------------------------------------------------------- #
def fetch_page(source_name: str) -> Path:
    """Simulate pulling a remote page to disk. In real life: MCP/HTTP call."""
    CACHE.mkdir(exist_ok=True)
    src = DATA / source_name
    dst = CACHE / source_name
    shutil.copyfile(src, dst)
    return dst


# --------------------------------------------------------------------------- #
# 2. PARSE  -  structured extraction that PRESERVES semantics (strikethrough!)
# --------------------------------------------------------------------------- #
@dataclass
class Requirement:
    text: str
    active: bool = True                 # False if struck through (deleted)
    constraints: dict = field(default_factory=dict)


class _SpecParser(HTMLParser):
    """Extracts <li> requirements and marks anything inside <del>/<s> as removed."""
    def __init__(self):
        super().__init__()
        self._in_li = False
        self._struck_depth = 0
        self._li_struck = False          # did ANY struck text appear in this <li>?
        self._buf = []
        self.requirements: list[Requirement] = []

    def handle_starttag(self, tag, attrs):
        if tag == "li":
            self._in_li, self._buf, self._li_struck = True, [], False
        if tag in ("del", "s", "strike"):
            self._struck_depth += 1
            if self._in_li:
                self._li_struck = True

    def handle_endtag(self, tag):
        if tag == "li" and self._in_li:
            text = "".join(self._buf).strip()
            if text:
                self.requirements.append(
                    Requirement(text=text, active=(not self._li_struck))
                )
            self._in_li = False
        if tag in ("del", "s", "strike") and self._struck_depth:
            self._struck_depth -= 1

    def handle_data(self, data):
        if self._in_li:
            self._buf.append(data)


def _extract_constraints(text: str) -> dict:
    """Pull machine-comparable facts out of prose so we can diff sources later."""
    c = {}
    m = re.search(r"(?:at least|minimum(?: length)?(?: is)?)\s+(\d+)\s*characters?", text, re.I)
    if m:
        c["password_min_length"] = int(m.group(1))
    m = re.search(r"locked?\s+after\s+(\d+)\s+(?:consecutive\s+)?failed", text, re.I)
    if m:
        c["lockout_attempts"] = int(m.group(1))
    m = re.search(r"expires?\s+after\s+(\d+)\s+minutes", text, re.I)
    if m:
        c["session_timeout_min"] = int(m.group(1))
    return c


def parse_confluence(path: Path) -> list[Requirement]:
    p = _SpecParser()
    p.feed(path.read_text())
    for r in p.requirements:
        r.constraints = _extract_constraints(r.text)
    return p.requirements


def parse_jira(path: Path) -> list[Requirement]:
    story = json.loads(path.read_text())
    reqs = []
    for ac in story["acceptance_criteria"]:
        reqs.append(Requirement(text=ac, active=True, constraints=_extract_constraints(ac)))
    return reqs


# --------------------------------------------------------------------------- #
# 3. CROSS-CHECK  -  deterministic contradiction detection between sources
# --------------------------------------------------------------------------- #
def find_contradictions(jira: list[Requirement], conf: list[Requirement]) -> list[str]:
    """Compare the same constraint key across sources. Pure arithmetic, never wrong."""
    def collect(reqs):
        out = {}
        for r in reqs:
            if r.active:
                out.update(r.constraints)
        return out

    j, c = collect(jira), collect(conf)
    issues = []
    for key in set(j) & set(c):
        if j[key] != c[key]:
            issues.append(
                f"'{key}': Jira says {j[key]}, Confluence says {c[key]}"
            )
    return issues


# --------------------------------------------------------------------------- #
# 4. BUILD PAYLOAD  -  turn scenario stubs into full qTest JSON (no model)
# --------------------------------------------------------------------------- #
def build_qtest_payload(scenarios: list[dict]) -> list[dict]:
    """Expand compact {title, requirement} stubs into full qTest test-case objects."""
    payload = []
    for i, s in enumerate(scenarios, start=1):
        payload.append({
            "id": f"TC-{i:03d}",
            "name": s["title"],
            "covers_requirement": s["requirement"],
            "steps": [
                {"step": 1, "action": "Navigate to the login page", "expected": "Login form is shown"},
                {"step": 2, "action": s["action"], "expected": s["expected"]},
            ],
            "status": "Draft",
        })
    return payload


# --------------------------------------------------------------------------- #
# 5. RENDER REPORT  -  deterministic template fill (no model)
# --------------------------------------------------------------------------- #
def render_report(payload: list[dict], contradictions: list[str], removed: list[str]) -> str:
    lines = ["# Test Coverage Report\n", f"Generated {len(payload)} test cases.\n"]
    lines.append("## Test cases")
    for tc in payload:
        lines.append(f"- {tc['id']}  {tc['name']}  (covers: {tc['covers_requirement']})")
    lines.append("\n## Excluded (deleted) requirements")
    lines += [f"- SKIPPED: {r}" for r in removed] or ["- none"]
    lines.append("\n## Spec contradictions")
    lines += [f"- ⚠ {c}" for c in contradictions] or ["- none"]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# helper: rough token estimate (so both pipelines are measured the same way)
# --------------------------------------------------------------------------- #
def est_tokens(text: str) -> int:
    return max(1, len(text) // 4)
