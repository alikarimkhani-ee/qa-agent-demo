# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

A minimal demo of one pattern: **LLM for judgment, Python for mechanics.**
The scenario is a QA flow that turns a Jira story + Confluence spec into qTest
test cases and a coverage report. Everything deterministic (fetch, parse,
payload construction, report rendering) lives in plain Python; the model does
only what needs judgment (designing test scenarios, spotting spec
contradictions). It is a teaching/illustration project, not production code —
keep it small and readable.

## Layout

- `mechanics.py`  — deterministic layer: fetch → parse → cross-check → build payload → render. No model calls. This is where correctness lives.
- `llm.py`        — the judgment layer. `MockLLM` (offline, deterministic) and a `BedrockLLM` seam sharing one `.invoke(prompt)` interface.
- `before.py`     — "model does everything" baseline (raw pages into the prompt).
- `after.py`      — Python mechanics + one batched judgment call, with an on-disk dedup cache.
- `run_demo.py`   — runs before / after / after-rerun and prints the comparison.
- `test_mechanics.py` — unit tests for the deterministic layer.
- `data/`         — fake Jira + Confluence source files.

## Commands

- Run the demo: `python run_demo.py`
- Run tests: `python -m unittest -v`
- No dependencies for the default run — standard library only, Python 3.9+.

## Working principles

- The core argument is that quality tracks input quality. The same mock model
  does badly on raw HTML and well on clean parsed input — do not "fix" the mock
  to be smart on raw input; that asymmetry is the point.
- Anything deterministic belongs in `mechanics.py` and must be unit-tested.
  Anything requiring judgment belongs behind `llm.invoke()`. Keep that boundary
  clean — don't leak parsing/formatting into prompts or judgment into scripts.
- Two things are deliberately planted in `data/`: a struck-through (deleted)
  requirement and a password-length contradiction (8 vs 6). Tests and the demo
  depend on both — don't remove them.
- Prefer stdlib. Only add a dependency (e.g. `anthropic[bedrock]` for real
  Bedrock) when a task genuinely needs it, and say so.

## Swapping in a real model

`llm.py` has `BedrockLLM` with the same interface as `MockLLM` — it uses the
Anthropic SDK's Bedrock client and defaults to the Claude Sonnet 4.6
foundation model (`anthropic.claude-sonnet-4-6`). To use it:
`pip install "anthropic[bedrock]"`, configure AWS creds, then in `run_demo.py`
swap `MockLLM()` for `BedrockLLM(region="eu-west-2")`. Real token counts then
flow through from the API's `usage` block instead of the estimator.

## Style

- British English. Detailed, technically precise explanations.
- Prefer official documentation as the primary source; check for current info on
  anything tech-related rather than relying on memory.