"""Evaluation CLI.

Usage:
    python eval/run_eval.py                        # full run, all 25 questions
    python eval/run_eval.py --limit 5              # first 5 questions only
    python eval/run_eval.py --no-ragas             # skip RAGAS (faster, no LLM cost)
    python eval/run_eval.py --no-deepeval          # skip DeepEval
    python eval/run_eval.py --out results.json     # custom output path
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger("eval")
logger.setLevel(logging.INFO)

DATASET_PATH = Path(__file__).parent / "dataset.json"
DEFAULT_OUT   = Path(__file__).parent / "eval_results.json"


async def main(limit: int | None, run_ragas: bool, run_deepeval: bool, out: Path) -> None:
    from eval.evaluator import run_single
    from eval.metrics import compute_all, compute_deepeval_metrics, compute_execution_metrics, compute_ragas_metrics

    dataset = json.loads(DATASET_PATH.read_text())
    if limit:
        dataset = dataset[:limit]

    print(f"Running eval on {len(dataset)} questions...\n")

    results = []
    for i, item in enumerate(dataset, 1):
        print(f"  [{i:02d}/{len(dataset)}] {item['question'][:70]}...")
        result = await run_single(item["question"], item["expected_answer"], item["key_facts"])
        status = "✓" if result.sql_executed else "✗"
        print(f"         {status}  confidence={result.confidence:.2f}  "
              f"rows={len(result.query_result)}  tokens={result.total_tokens}  error={result.error or '-'}")
        results.append(result)

    print()

    # Always compute execution metrics
    exec_metrics = compute_execution_metrics(results)

    ragas_metrics  = await compute_ragas_metrics(results)  if run_ragas    else {"faithfulness": None, "answer_relevancy": None}
    deepeval_metrics = await compute_deepeval_metrics(results) if run_deepeval else {"correctness": None}

    from eval.metrics import MetricSummary
    summary = MetricSummary(
        **exec_metrics,
        **ragas_metrics,
        **deepeval_metrics,
    )
    print(summary)

    # Save full results
    output = {
        "summary": {
            "sql_execution_rate": summary.sql_execution_rate,
            "has_results_rate": summary.has_results_rate,
            "mean_confidence": summary.mean_confidence,
            "total_tokens": summary.total_tokens,
            "faithfulness": summary.faithfulness,
            "answer_relevancy": summary.answer_relevancy,
            "correctness": summary.correctness,
        },
        "results": [
            {
                "question": r.question,
                "expected_answer": r.expected_answer,
                "generated_sql": r.generated_sql,
                "narrative": r.narrative,
                "confidence": r.confidence,
                "sql_executed": r.sql_executed,
                "row_count": len(r.query_result),
                "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens,
                "total_tokens": r.total_tokens,
                "error": r.error,
            }
            for r in results
        ],
    }
    out.write_text(json.dumps(output, indent=2))
    print(f"\nFull results saved to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Lens eval suite")
    parser.add_argument("--limit", type=int, default=None, help="Number of questions to evaluate")
    parser.add_argument("--no-ragas", action="store_true", help="Skip RAGAS metrics")
    parser.add_argument("--no-deepeval", action="store_true", help="Skip DeepEval metrics")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JSON path")
    args = parser.parse_args()

    asyncio.run(main(
        limit=args.limit,
        run_ragas=not args.no_ragas,
        run_deepeval=not args.no_deepeval,
        out=args.out,
    ))
