"""
src/evaluation/run_eval.py
--------------------------
Runs the DocSage evaluation harness on a 12-question benchmark (eval_set.json).

For each question in eval_set.json, this script:
1. Runs the retrieval pipeline (hybrid BM25 + dense RRF -> cross-encoder rerank)
2. Generates an answer using the Groq LLM
3. Scores answers and retrieval using Groq-based RAGAS-style LLM-judge prompts
4. Reports metrics and latency statistics
"""

import json
import logging
import re
import statistics
import time
from pathlib import Path

from groq import Groq

from src.config import GROQ_API_KEY
from src.generation.generate import generate_answer
from src.retrieval.search import search_documents

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

EVAL_SET_PATH = Path(__file__).parent / "eval_set.json"

_groq_client = Groq(api_key=GROQ_API_KEY)
JUDGE_MODEL = "openai/gpt-oss-120b"
INTER_CALL_SLEEP_S = 1.5


def _call_judge(prompt: str) -> str:
    """Call the judge model with enough tokens for reasoning + final score."""
    time.sleep(INTER_CALL_SLEEP_S)
    try:
        resp = _groq_client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=512,
            reasoning_effort="low",
        )
        return (resp.choices[0].message.content or "").strip()
    except TypeError:
        resp = _groq_client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=512,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as exc:
        logger.warning(f"Judge call failed: {exc}")
        return ""


def _parse_score(raw: str) -> float:
    """Parse a float in [0.0, 1.0] from judge output."""
    if not raw:
        return 0.0
    matches = re.findall(r"\b(?:1(?:\.0+)?|0(?:\.\d+)?)\b", raw)
    if matches:
        return max(0.0, min(1.0, float(matches[-1])))
    return 0.0


def score_faithfulness(answer: str, context_texts: list[str]) -> float:
    """Fraction of factual claims in the answer supported by retrieved context."""
    if not answer or not context_texts:
        return 0.0
    context_block = "\n\n---\n\n".join(context_texts[:3])
    prompt = f"""Score how faithful the ANSWER is to the CONTEXT on a scale from 0.0 to 1.0.
1.0 = all claims in the answer are supported by the context.
0.5 = roughly half of the claims are supported.
0.0 = claims contradict or are unsupported by the context, or the answer is a refusal.

CONTEXT:
{context_block}

ANSWER:
{answer}

Return only a single number between 0.0 and 1.0."""
    return _parse_score(_call_judge(prompt))


def score_answer_relevancy(question: str, answer: str) -> float:
    """Degree to which the answer addresses the question."""
    if not answer:
        return 0.0
    prompt = f"""Score how well the ANSWER addresses the QUESTION on a scale from 0.0 to 1.0.
1.0 = directly and clearly addresses the question.
0.5 = partially addresses the question.
0.0 = fails to address the question or refuses/deflects.

QUESTION: {question}
ANSWER: {answer}

Return only a single number between 0.0 and 1.0."""
    return _parse_score(_call_judge(prompt))


def score_context_precision(question: str, context_texts: list[str]) -> float:
    """Fraction of retrieved chunks useful for answering the question."""
    if not context_texts:
        return 0.0
    context_block = "\n\n---\n\n".join(
        f"[Chunk {i + 1}]: {t[:400]}" for i, t in enumerate(context_texts)
    )
    prompt = f"""Score what fraction of the RETRIEVED CHUNKS are useful for answering the QUESTION on a scale from 0.0 to 1.0.
1.0 = all chunks are relevant.
0.5 = roughly half are relevant.
0.0 = none are relevant.

QUESTION: {question}

RETRIEVED CHUNKS:
{context_block}

Return only a single number between 0.0 and 1.0."""
    return _parse_score(_call_judge(prompt))


def score_context_recall(answer: str, ground_truth: str) -> float:
    """Coverage of key points from ground truth in the answer."""
    if not answer or not ground_truth:
        return 0.0
    if "out of scope" in ground_truth.lower():
        return 1.0 if "don't have enough information" in answer.lower() else 0.0
    prompt = f"""Score what fraction of the key points in EXPECTED ANSWER are covered in ACTUAL ANSWER on a scale from 0.0 to 1.0.
1.0 = all key points are covered.
0.5 = roughly half of the key points are covered.
0.0 = key points are missing or the answer refused.

EXPECTED ANSWER:
{ground_truth}

ACTUAL ANSWER:
{answer}

Return only a single number between 0.0 and 1.0."""
    return _parse_score(_call_judge(prompt))


def run_evaluation():
    """Run the 12-question evaluation benchmark and report metrics."""
    with open(EVAL_SET_PATH, encoding="utf-8") as f:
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

        faith = score_faithfulness(answer, context_texts)
        relev = score_answer_relevancy(question, answer)
        prec = score_context_precision(question, context_texts)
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

    answerable = [r for r in results if not r["refused"]]

    def avg(key: str) -> float:
        return sum(r[key] for r in answerable) / len(answerable) if answerable else 0.0

    p50 = statistics.median(latencies)
    warm_latencies = latencies[1:] if len(latencies) > 1 else latencies
    warm_median = statistics.median(warm_latencies) if warm_latencies else p50

    print("\n" + "=" * 60)
    print("DOCSAGE EVALUATION REPORT (12-QUESTION BENCHMARK)")
    print("=" * 60)
    print(f"\nRAGAS-style LLM-Judge Metrics (n={len(answerable)} answered in-scope):")
    print(f"  Faithfulness:       {avg('faithfulness'):.4f}")
    print(f"  Answer Relevancy:   {avg('answer_relevancy'):.4f}")
    print(f"  Context Precision:  {avg('context_precision'):.4f}")
    print(f"  Context Recall:     {avg('context_recall'):.4f}")
    refused_count = sum(1 for r in results if r["refused"])
    print(f"\n  Refused answers:    {refused_count}/{len(results)}")
    print(f"\nLatency (n={len(latencies)}):")
    print(f"  p50 (all {len(latencies)} runs):  {p50:.2f}s")
    print(f"  warm median (n={len(warm_latencies)}): {warm_median:.2f}s")
    print(f"  min:                {min(latencies):.2f}s")
    print("=" * 60)

    out_path = EVAL_SET_PATH.parent / "eval_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to {out_path}")

    return results


if __name__ == "__main__":
    run_evaluation()