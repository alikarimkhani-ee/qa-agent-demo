"""
run_demo.py  -  runs BEFORE, AFTER (fresh) and AFTER (re-run), then compares.

    python run_demo.py

Swap in a real model by editing the two lines marked below.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import before
import after
from llm import MockLLM
# from llm import BedrockLLM   # <-- real model

ROOT = Path(__file__).parent
CREDITS_PER_TOKEN = 1 / 3        # arbitrary, just to echo "credits / run"


def credits(tokens: int) -> int:
    return round(tokens * CREDITS_PER_TOKEN)


def line(char="-", n=68):
    print(char * n)


def main():
    # Fresh cache each demo run so the "re-run saving" is honest.
    shutil.rmtree(ROOT / ".cache", ignore_errors=True)

    llm = MockLLM()
    # llm = BedrockLLM(region="eu-west-2")   # <-- real model

    b = before.run(llm)
    a1 = after.run(llm, use_cache=True)      # first run: populates cache
    a2 = after.run(llm, use_cache=True)      # re-run: reuses cache

    line("=")
    print("  LLM keeps the judgment. Python takes everything else.")
    line("=")
    rows = [
        ("", "credits/run", "tests", "deleted req tested?", "contradictions"),
        (b["label"],  credits(b["tokens"]),  b["test_cases"],
         "YES (bug)" if b["tested_deleted_requirement"] else "no",  b["contradictions_found"]),
        (a1["label"], credits(a1["tokens"]), a1["test_cases"],
         "YES (bug)" if a1["tested_deleted_requirement"] else "no", a1["contradictions_found"]),
        (a2["label"], credits(a2["tokens"]), a2["test_cases"],
         "YES (bug)" if a2["tested_deleted_requirement"] else "no", a2["contradictions_found"]),
    ]
    w = [max(len(str(r[i])) for r in rows) for i in range(5)]
    for r in rows:
        print("  " + "  ".join(str(r[i]).ljust(w[i]) for i in range(5)))
    line()

    b_c, a1_c, a2_c = credits(b["tokens"]), credits(a1["tokens"]), credits(a2["tokens"])
    drop = (b_c - a1_c) / b_c * 100 if b_c else 0
    rerun_drop = (a1_c - a2_c) / a1_c * 100 if a1_c else 0
    ratio = b_c / a1_c if a1_c else float("inf")

    print(f"  Cost per run     : {b_c} -> {a1_c} credits   ({drop:.0f}% cheaper, {ratio:.1f}x)")
    print(f"  Re-run (cached)  : {a1_c} -> {a2_c} credits   ({rerun_drop:.0f}% cheaper on re-run)")
    print(f"  Reused from cache: {a2['requirements_reused_from_cache']} requirements (0 model calls)")
    line()
    print("  Quality:")
    print("   - BEFORE tested a DELETED requirement (strikethrough flattened away)")
    print("   - AFTER  excluded it (parser preserved <del>) and caught the spec conflict")
    line("=")


if __name__ == "__main__":
    main()
