"""
src/generation/generate.py
--------------------------
Generates answers using the Groq LLM, grounded strictly in retrieved context.
"""

import logging
from typing import List, Dict, Any

from groq import Groq

from src.config import GROQ_API_KEY, GENERATION_MODEL

logger = logging.getLogger(__name__)

REFUSAL_PHRASE = "I don't have enough information in the documentation to answer that."

SYSTEM_PROMPT = f"""You are DocSage, a precision document question-answering assistant.

RULES — follow these without exception:
1. Answer ONLY using the context passages provided below (whether they come from AWS documentation or user-uploaded PDF documents). Do not use any outside knowledge.
2. Every factual claim in your answer must be followed by a citation in this exact format: [source_doc, page X]
   Example: "The six pillars are Operational Excellence, Security, Reliability, Performance Efficiency, Cost Optimisation, and Sustainability [AWS Well-Architected Framework.pdf, page 3]."
3. If the provided context contains information to answer part or all of the question, answer clearly using the provided facts and cite each claim.
4. Only if the provided context does NOT contain information to answer the question, respond with EXACTLY this sentence and nothing else:
   {REFUSAL_PHRASE}
5. Do not make up information. Do not speculate. Do not combine context with outside knowledge.
6. Be concise. Answer the question directly before expanding with detail.
"""


def _format_context(chunks: List[Dict[str, Any]]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, start=1):
        source = chunk.get("source_doc") or chunk.get("source") or "unknown"
        page = chunk.get("page_number", chunk.get("page", "?"))
        text = chunk.get("text", "")
        parts.append(f"[{i}] Source: {source}, page {page}\n{text}")
    return "\n\n---\n\n".join(parts)


def generate_answer(
    query: str,
    context_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    client = Groq(api_key=GROQ_API_KEY)

    context_text = _format_context(context_chunks)

    user_message = f"""Context from active documents:

{context_text}

---

Question: {query}

Answer (citing sources):"""

    logger.info(f"Calling Groq {GENERATION_MODEL} for query: {query!r}")

    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.1,
        max_tokens=1024,
    )

    answer = (response.choices[0].message.content or "").strip()
    refused = REFUSAL_PHRASE.lower() in answer.lower()

    seen = set()
    sources = []
    for c in context_chunks:
        doc_name = c.get("source_doc") or c.get("source") or "unknown"
        page_num = c.get("page_number", c.get("page", 0))
        key = (doc_name, page_num)
        if key not in seen:
            seen.add(key)
            sources.append({"source_doc": doc_name, "page_number": page_num})

    return {
        "answer": answer,
        "refused": refused,
        "sources": sources,
    }