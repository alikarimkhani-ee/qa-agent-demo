"""
llm.py  -  the judgment half (the only part that costs model tokens).

MockLLM is deterministic so the demo runs offline with no credentials.
It is NOT pretending to be smart - it is a stand-in that mimics one real
property of models: quality depends entirely on the quality of the input.
  - Fed raw HTML  -> naive strip, loses <del> semantics, misses contradictions.
  - Fed clean structured requirements -> respects them, catches the conflict.
That asymmetry is the whole point of the "let Python do the mechanics" argument.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from mechanics import est_tokens


@dataclass
class Usage:
    in_tokens: int
    out_tokens: int

    @property
    def total(self) -> int:
        return self.in_tokens + self.out_tokens


@dataclass
class Completion:
    text: str
    usage: Usage


class MockLLM:
    """Offline stand-in. Same interface a real client would expose: invoke(prompt)."""

    def invoke(self, prompt: str) -> Completion:
        out = self._respond(prompt)
        return Completion(text=out, usage=Usage(est_tokens(prompt), est_tokens(out)))

    # -- the "reasoning" -----------------------------------------------------
    def _respond(self, prompt: str) -> str:
        if "<html" in prompt.lower() or "<li>" in prompt.lower():
            return self._everything_from_raw(prompt)      # BEFORE path
        return self._design_from_clean(prompt)            # AFTER path

    def _everything_from_raw(self, prompt: str) -> str:
        """
        BEFORE: the model is handed raw pages and told to do everything.
        A naive tag-strip flattens <del>...</del> into normal text, so the
        deleted 'phone number' requirement survives and gets a test case.
        No structured comparison happens, so the 8-vs-6 conflict is missed.
        The model also hand-types the full JSON payload (lots of output tokens).
        """
        plain = re.sub(r"<[^>]+>", " ", prompt)           # <-- the lossy step
        bullets = re.findall(r"log in|password|locked|phone number|session", plain, re.I)
        # It transcribes one case per matched phrase, including the deleted one.
        cases = []
        seen = set()
        for i, b in enumerate(bullets, 1):
            key = b.lower()
            if key in seen:
                continue
            seen.add(key)
            cases.append(
                '{"id":"TC-%03d","name":"Verify %s","steps":['
                '{"step":1,"action":"go to login","expected":"form shown"},'
                '{"step":2,"action":"exercise %s","expected":"works"}],"status":"Draft"}'
                % (i, b, b)
            )
        report = ("# Test Coverage Report\nGenerated %d test cases.\n"
                  "Contradictions: none found.\n" % len(cases))
        return "PAYLOAD=[" + ",".join(cases) + "]\n" + report

    def _design_from_clean(self, prompt: str) -> str:
        """
        AFTER: the model receives only clean, active requirements (Python already
        dropped the struck-through one and flagged conflicts). It just designs
        compact scenario stubs; Python expands them into payloads afterwards.
        Output is tiny compared to BEFORE.
        """
        stubs = []
        for line in prompt.splitlines():
            line = line.strip("- ").strip()
            if not line or ":" in line and line.endswith(":"):
                continue
            if "REQUIREMENT" in line:
                req = line.split("REQUIREMENT:", 1)[1].strip()
                stubs.append(f"SCENARIO | {req[:60]} | {req}")
        return "\n".join(stubs)


# --------------------------------------------------------------------------- #
# Real Bedrock seam - drop-in replacement, same .invoke(prompt) interface.
# Requires: pip install boto3  + AWS credentials with Bedrock access.
# --------------------------------------------------------------------------- #
class BedrockLLM:  # pragma: no cover  (not exercised in the offline demo)
    def __init__(self, model_id="anthropic.claude-sonnet-4-6", region="eu-west-2"):
        import boto3
        self.model_id = model_id
        self.client = boto3.client("bedrock-runtime", region_name=region)

    def invoke(self, prompt: str) -> Completion:
        import json
        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": prompt}],
        })
        resp = self.client.invoke_model(modelId=self.model_id, body=body)
        data = json.loads(resp["body"].read())
        text = "".join(b.get("text", "") for b in data.get("content", []))
        u = data.get("usage", {})
        return Completion(text=text, usage=Usage(u.get("input_tokens", 0), u.get("output_tokens", 0)))
