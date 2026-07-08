"""
before.py  -  "the model does everything".

Raw pages go straight into the prompt; the model transcribes payloads and
writes the report token by token. Expensive, and lossy on the strikethrough.
"""
from __future__ import annotations

from mechanics import fetch_page
from llm import MockLLM


def run(llm=None) -> dict:
    llm = llm or MockLLM()

    # Fetch is still needed, but here we just dump raw bytes into the prompt.
    jira_raw = fetch_page("jira_PROJ-101.json").read_text()
    conf_raw = fetch_page("confluence_login_spec.html").read_text()

    prompt = (
        "You are a QA agent. Read these two pages and produce qTest JSON "
        "payloads plus a coverage report. Flag any contradictions.\n\n"
        f"JIRA:\n{jira_raw}\n\nCONFLUENCE:\n{conf_raw}\n"
    )
    out = llm.invoke(prompt)

    # Crude parse of what the model hand-typed (this is itself fragile).
    n_cases = out.text.count('"id":"TC-')
    tested_deleted = "phone number" in out.text.lower()
    contradictions = 0 if "none" in out.text.lower() else out.text.lower().count("contradict")

    return {
        "label": "BEFORE (LLM does everything)",
        "tokens": out.usage.total,
        "in_tokens": out.usage.in_tokens,
        "out_tokens": out.usage.out_tokens,
        "test_cases": n_cases,
        "tested_deleted_requirement": tested_deleted,
        "contradictions_found": contradictions,
    }


if __name__ == "__main__":
    from pprint import pprint
    pprint(run())
