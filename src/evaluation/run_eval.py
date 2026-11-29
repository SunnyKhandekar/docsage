"""
src/evaluation/run_eval.py
--------------------------
Runs the DocSage evaluation harness.

For each question in eval_set.json, this script:
  1. Runs the full retrieval pipeline (hybrid search → rerank)
  2. Generates an answer using the Groq LLM
  3. Scores the answer using Groq-based metric prompts (no ragas dependency)
  4. Reports RAGAS-equivalent metrics + latency statistics

WHY NO RAGAS:
  ragas 0.4.x unconditionally imports langchain_community.chat_models.vertexai
  at module load time. That module was removed from langchain-community in the
  0.3.x line, making ragas unimportable regardless of version pinning.
  Rather than chase that dependency chain, we implement the four metrics
  directly using Groq — the same approach ragas uses internally, just without
  the broken import chain.

METRICS (RAGAS-equivalent definitions):
  Faithfulness:        Are all claims in the answer supported by the retrieved
                       context? Score 0.0-1.0.
  Answer Relevancy:    Does the answer actually address the question asked?
                       Score 0.0-1.0.
  Context Precision:   What fraction of the retrieved chunks were actually
                       useful for answering the question? Score 0.0-1.0.
  Context Recall:      Does the answer cover the key points in the ground
                       truth? Score 0.0-1.0.
"""

import json
import time
import logging
import statistics
import re
from pathlib import Path

from groq import Groq

from src.config import GROQ_API_KEY, GENERATION_MODEL
from src.retrieval.search import search_documents
from src.generation.generate import generate_answer

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

EVAL_SET_PATH = Path(__file__).parent / "eval_set.json"

_groq_client = Groq(api_key=GROQ_API_KEY)
JUDGE_MODEL = "openai/gpt-oss-120b"
# ---------------------------------------------------------------------------
# Metric scorers — each returns a float 0.0 to 1.0
# ---------------------------------------------------------------------------

def _score(prompt: str) -> float:
    """Call Groq and parse a 0.0-1.0 score from the response."""
    try:
        resp = _groq_client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=128,
            reasoning_effort="low",
        )
        raw = (resp.choices[0].message.content or "").strip()
        matches = re.findall(r"\b(?:1(?:\.0+)?|0(?:\.\d+)?)\b", raw)
        if matches:
            return max(0.0, min(1.0, float(matches[-1])))
        return 0.0
    except Exception as e:
        logger.warning(f"Judge scoring failed: {e}")
        return 0.0


def score_faithfulness(answer: str, context_texts: list[str]) -> float:
    """Are all claims in the answer supported by the retrieved context?"""
    if not answer or not context_texts:
        return 0.0
    context_block = "\n\n".join(context_texts[:3])  # top 3 chunks to fit context window
    prompt = f"""You are evaluating an AI answer for faithfulness.

CONTEXT (retrieved documentation):
{context_block}

ANSWER:
{answer}

Task: What fraction of factual claims in the ANSWER are directly supported by the CONTEXT?
- 1.0 = every claim is supported
- 0.5 = about half the claims are supported
- 0.0 = no claims are supported, or the answer was a refusal

Respond with ONLY a single decimal number between 0.0 and 1.0. Nothing else."""
    return _score(prompt)


def score_answer_relevancy(question: str, answer: str) -> float:
    """Does the answer actually address the question asked?"""
    if not answer:
        return 0.0
    prompt = f"""You are evaluating whether an AI answer is relevant to a question.

QUESTION: {question}

ANSWER: {answer}

Task: How well does the ANSWER address the QUESTION?
- 1.0 = directly and completely addresses the question
- 0.5 = partially addresses the question
- 0.0 = does not address the question, or is a refusal/deflection

Respond with ONLY a single decimal number between 0.0 and 1.0. Nothing else."""
    return _score(prompt)


def score_context_precision(question: str, context_texts: list[str]) -> float:
    """What fraction of retrieved chunks were actually useful?"""
    if not context_texts:
        return 0.0
    context_block = "\n\n---\n\n".join(
        f"[Chunk {i+1}]: {t[:300]}" for i, t in enumerate(context_texts)
    )
    prompt = f"""You are evaluating retrieval quality.

QUESTION: {question}

RETRIEVED CHUNKS:
{context_block}

Task: What fraction of the retrieved chunks contain information useful for answering the question?
- 1.0 = all chunks are relevant
- 0.5 = about half are relevant
- 0.0 = none are relevant

Respond with ONLY a single decimal number between 0.0 and 1.0. Nothing else."""
    return _score(prompt)


def score_context_recall(answer: str, ground_truth: str) -> float:
    """Does the answer cover the key points in the ground truth?"""
    if not answer or not ground_truth:
        return 0.0
    # Skip the out-of-scope question (last in eval set)
    if "out of scope" in ground_truth.lower():
        return 1.0 if "don't have enough information" in answer.lower() else 0.0
    prompt = f"""You are evaluating how completely an AI answer covers the expected answer.

EXPECTED ANSWER (ground truth):
{ground_truth}

ACTUAL ANSWER:
{answer}

Task: What fraction of the key points in the EXPECTED ANSWER appear (directly or paraphrased) in the ACTUAL ANSWER?
- 1.0 = all key points are covered
- 0.5 = about half the key points are covered
- 0.0 = no key points are covered, or the answer was a refusal

Respond with ONLY a single decimal number between 0.0 and 1.0. Nothing else."""
    return _score(prompt)


# ---------------------------------------------------------------------------
# Main evaluation loop
# ---------------------------------------------------------------------------

def run_evaluation():
    """Run the full evaluation pipeline and print results."""

    with open(EVAL_SET_PATH) as f:
        eval_items = json.load(f)

    print(f"\nRunning DocSage evaluation on {len(eval_items)} questions ...\n")

    results = []
    latencies = []

    for i, item in enumerate(eval_items, start=1):
        question = item["question"]
        ground_truth = item["ground_truth"]

        print(f"[{i}/{len(eval_items)}] {question[:75]}...")

        start = time.perf_counter()

        chunks = search_documents(question)
        context_texts = [c["text"] for c in chunks[:3]]
        result = generate_answer(question, chunks[:3])
        answer = result["answer"]

        elapsed = time.perf_counter() - start
        latencies.append(elapsed)

        # Score with Groq (4 separate calls per question)
        faith = score_faithfulness(answer, context_texts)
        relev = score_answer_relevancy(question, answer)
        prec  = score_context_precision(question, context_texts)
        recal = score_context_recall(answer, ground_truth)

        results.append({
            "question": question,
            "answer": answer,
            "refused": result["refused"],
            "faithfulness": faith,
            "answer_relevancy": relev,
            "context_precision": prec,
            "context_recall": recal,
            "latency_s": elapsed,
        })

        print(
            f"    latency={elapsed:.2f}s | refused={result['refused']} | "
            f"faith={faith:.2f} relev={relev:.2f} prec={prec:.2f} rec={recal:.2f}"
        )

# Aggregate over answerable questions (exclude intentional out-of-scope refusals)
    answerable = [r for r in results if not r["refused"]]
    def avg(key):
        return sum(r[key] for r in answerable) / len(answerable) if answerable else 0.0

    p50 = statistics.median(latencies)
    latencies_sorted = sorted(latencies)
    p95_idx = min(int(len(latencies_sorted) * 0.95), len(latencies_sorted) - 1)
    p95 = latencies_sorted[p95_idx]

    print("\n" + "=" * 60)
    print("DOCSAGE EVALUATION REPORT")
    print("=" * 60)
    print(f"\nRAGAS-equivalent Metrics (n={len(answerable)} answerable):")
    print(f"  Faithfulness:       {avg('faithfulness'):.4f}")
    print(f"  Answer Relevancy:   {avg('answer_relevancy'):.4f}")
    print(f"  Context Precision:  {avg('context_precision'):.4f}")
    print(f"  Context Recall:     {avg('context_recall'):.4f}")
    refused_count = sum(1 for r in results if r["refused"])
    print(f"\n  Refused answers:    {refused_count}/{len(results)}")
    print(f"\nLatency (n={len(latencies)}):")
    print(f"  p50 (median): {p50:.2f}s")
    print(f"  p95:          {p95:.2f}s")
    print(f"  min:          {min(latencies):.2f}s")
    print(f"  max:          {max(latencies):.2f}s")
    print("=" * 60)

    # Save full results to disk for review
    out_path = EVAL_SET_PATH.parent / "eval_results.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to {out_path}")

    return results


if __name__ == "__main__":
    run_evaluation()