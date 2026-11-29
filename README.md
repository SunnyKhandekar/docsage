# DocSage

DocSage is a multimodal RAG and tool-calling assistant for AWS architecture documentation. Ask a question in plain English, and it pulls relevant passages and architecture diagram context, returns answers with source and page citations, or refuses to answer when the indexed docs do not cover the topic.

## Live Demo

**[Launch DocSage on Streamlit Community Cloud](https://docsage-xbhme6oh5664stmyvl8rur.streamlit.app)**[cite: 22]

---

## How It Works

```text
AWS Documentation PDFs
  ├── Text & tables ──▶ chunked with source & page metadata
  └── Diagrams (>100pt) ──▶ captioned via vision model (qwen/qwen3.8-27b)
        │
        ▼
  Dual Retrieval Index
  ├── Dense vectors: BAAI/bge-small-en-v1.5 in ChromaDB
  └── Sparse lexical: BM25Okapi (bm25_index.pkl)
        │
        ▼
  Query Execution
  ├── Hybrid retrieval (BM25 + Dense via RRF) + Cross-Encoder reranker (ms-marco-MiniLM-L-6-v2)
  ├── Direct RAG (default) OR LangGraph ReAct Agent (search_documentation, estimate_monthly_cost)
  └── Generation via Groq (openai/gpt-oss-20b) with page citations & refusal guardrails