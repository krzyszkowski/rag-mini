"""Evaluate retrieval against a fixed set of questions.

Each question in eval/questions.json names the chunk (file + heading) that
search should find. Off-topic questions have source null: for those, nothing
should score above MIN_SCORE.

Uses the embedding model only (no LLM). Run from the rag-mini folder:
    python -m rag.evaluate                # top-k from answer.py
    python -m rag.evaluate --k 5          # try another top-k
    python -m rag.evaluate --min 0.9      # exit with code 1 below a 90% hit rate (for CI)
"""

import argparse
import json
import sys

from rag.answer import MIN_SCORE, TOP_K
from rag.ingest import PROJECT_DIR
from rag.search import search

QUESTIONS_FILE = PROJECT_DIR / "eval" / "questions.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate retrieval hit rate.")
    parser.add_argument("--k", type=int, default=TOP_K, help="how many chunks to retrieve")
    parser.add_argument("--min", type=float, default=0.0, help="fail if the hit rate is below this (0-1)")
    args = parser.parse_args()
    k = args.k

    cases = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))

    passed = 0
    for case in cases:
        hits = [h for h in search(case["question"], k) if h.score >= MIN_SCORE]

        if case["source"] is None:
            # Off-topic: pass if nothing relevant was found.
            ok = len(hits) == 0
            detail = "nothing found" if ok else f"found {hits[0].chunk.source} > {hits[0].chunk.heading}"
        else:
            # Find the rank of the expected chunk (1 = best), if it was found at all.
            rank = None
            for n, hit in enumerate(hits, start=1):
                if hit.chunk.source == case["source"] and hit.chunk.heading == case["heading"]:
                    rank = n
                    break
            ok = rank is not None
            if ok:
                detail = f"rank {rank}"
            else:
                found = ", ".join(h.chunk.heading for h in hits) or "nothing"
                detail = f"expected '{case['heading']}', got: {found}"

        if ok:
            passed += 1
        print(f"{'PASS' if ok else 'FAIL'}  {case['question']}\n      {detail}")

    hit_rate = passed / len(cases)
    print(f"\nHit rate @{k}: {passed}/{len(cases)} ({hit_rate:.0%})")

    # A non-zero exit code is what makes a CI step fail.
    if hit_rate < args.min:
        print(f"FAILED: below the minimum of {args.min:.0%}")
        sys.exit(1)
