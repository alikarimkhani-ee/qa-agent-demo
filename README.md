# QA agent demo — "LLM keeps the judgment, Python takes everything else"

A tiny, runnable illustration of the pattern: move every deterministic step
(fetching, parsing, payload building, report rendering) into plain Python, and
let the model do *only* the part that needs judgment (designing test scenarios,
spotting spec contradictions). The result is cheaper **and** more correct.

The scenario mirrors a real QA flow: turn a Jira story + a Confluence spec into
qTest test cases and a coverage report.

## What it requires

- **Python 3.9+ and nothing else.** The core demo uses only the standard
  library and a deterministic mock model, so it runs offline with no API keys.
- **Optional:** `pip install "anthropic[bedrock]"` + AWS credentials with
  Bedrock access, if you want to swap the mock for a real model (see "Using a
  real model" below).

## Run it

```bash
python run_demo.py        # BEFORE vs AFTER vs AFTER-rerun comparison
python -m unittest -v     # the mechanics are unit-tested (prompts can't be)
```

Expected output: BEFORE costs more, generates a test case for a **deleted**
requirement, and misses a spec contradiction. AFTER is ~28% cheaper, excludes
the deleted requirement, catches the contradiction, and costs **nothing** on an
unchanged re-run.

## Results

### MockLLM (offline, deterministic — what `run_demo.py` prints)

| Run | Credits | Test cases | Deleted req tested? | Contradictions found |
|-----|--------:|-----------:|---------------------|---------------------:|
| BEFORE (LLM does everything) | 188 | 5 | **YES (bug)** | 0 |
| AFTER (judgment + mechanics) | 135 | 8 | no | 1 |
| AFTER re-run (cached)        | 0   | 8 | no | 1 |

28% cheaper per run, 100% cheaper on an unchanged re-run (all 8 requirements
served from the dedup cache — zero model calls).

### Bedrock — Claude Sonnet 4.6 (`anthropic.claude-sonnet-4-6`, eu-west-2)

| Run | Tokens | Test cases | Deleted req tested? | Contradictions found |
|-----|-------:|-----------:|---------------------|---------------------:|
| BEFORE (LLM does everything) | 1,402 | 0 (parse failed) | no | 0 |
| AFTER (judgment + mechanics) | 527   | 8 | no | 1 |
| AFTER re-run (cached)        | 0     | 8 | no | 1 |

The AFTER pipeline behaves identically with a real model: Sonnet 4.6 follows
the compact `SCENARIO | …` format, Python expands the stubs into all 8
payloads, the 8-vs-6 contradiction is caught by arithmetic, and the re-run
costs zero tokens.

The BEFORE row is instructive in a different way: the real model's free-form
output hit the 1,024 `max_tokens` cap and didn't match the exact JSON shape
`before.py`'s crude regex parser expects, so the pipeline extracted **nothing**
from an expensive call. That fragility — hand-parsing whatever a model chooses
to emit — is precisely what the AFTER design eliminates: the model's only job
is a one-line-per-scenario format, and everything structural is built by code.

## Files

| File | Role | Model involved? |
|------|------|-----------------|
| `data/` | Fake Jira story + Confluence spec (the "source systems") | — |
| `mechanics.py` | fetch → parse → cross-check → build payload → render | **No** (deterministic) |
| `llm.py` | `MockLLM` (offline) + `BedrockLLM` seam | this is the only spend |
| `before.py` | "the model does everything" — raw pages into the prompt | Yes, heavily |
| `after.py` | Python mechanics + one judgment call, with a dedup cache | Yes, minimally |
| `run_demo.py` | Runs all three and prints the comparison | — |
| `test_mechanics.py` | Exact `assertEqual`s against the deterministic layer | — |

## The two things planted in the data (and why)

1. **A struck-through requirement** (`<del>…phone number…</del>`).
   - BEFORE: a naive tag-strip flattens it into normal text → the model tests a
     requirement that was *deleted* (a silent quality bug).
   - AFTER: the HTML parser preserves the `<del>` → the requirement is excluded.
2. **A contradiction**: Confluence says password min length **8**, Jira says
   **6**. AFTER extracts both into structured constraints and diffs them with
   plain arithmetic (never wrong). BEFORE buries it in raw text and misses it.

The mock model isn't pretending to be clever — it mimics one real property of
models: **output quality tracks input quality.** Fed raw HTML it does badly;
fed clean, pre-parsed requirements it does well. That asymmetry is the whole
argument for pushing mechanics into code.

## Why the re-run is free

`after.py` hashes each requirement's text and caches the published scenario on
disk. On a re-run, unchanged requirements are served from cache and never sent
to the model. Here *nothing* changed, so the re-run costs 0. In practice a
subset changes, giving a partial saving (the "~50% on re-runs" figure from the
write-up).

## Using a real model (Bedrock)

`llm.py` already contains a `BedrockLLM` class with the same `.invoke(prompt)`
interface, built on the Anthropic SDK's Bedrock client. It defaults to the
Claude Sonnet 4.6 foundation model (`anthropic.claude-sonnet-4-6`) in
`eu-west-2`. To use it, `pip install "anthropic[bedrock]"`, configure AWS
creds, then in `run_demo.py` swap:

```python
from llm import BedrockLLM
llm = BedrockLLM(region="eu-west-2")
```

Everything else is unchanged — the point of the seam is that mechanics and
judgment are decoupled, so the real cost/token numbers just flow through from
the API's `usage` block instead of the estimator.

## The takeaway

Savings scale with the *mechanical share* of a workflow. A judgment-heavy flow
(designing tests) drops modestly; an almost-entirely-mechanical flow (a coverage
report: pull, match, render) drops a lot. And moving logic from prompts to code
moves it from *statistical* assurance (evals) to *deterministic* assurance
(unit tests).
