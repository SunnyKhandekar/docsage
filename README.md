# DocSage

DocSage is a multimodal RAG and tool-calling assistant for AWS architecture documentation and user-uploaded PDFs. It pulls relevant passages and diagram context, returns answers with source and page citations, or refuses to answer when the active documentation does not cover the topic.

## Live Demo

**[Launch DocSage on Streamlit Community Cloud](https://docsage-xbnme6oh5664stmyvl8rur.streamlit.app)**

---

## How It Works

```text
AWS Documentation PDFs & Uploaded Session PDFs (<=15 pages, <=15 MB each)
  ├── Text & tables ──▶ chunked with source & page metadata
  └── Diagrams (>100pt) ──▶ captioned via vision-language model with rolling rate limiting
        │
        ▼
  Dual Retrieval Index
  ├── Dense vectors: BAAI/bge-small-en-v1.5 (ChromaDB / in-memory NumPy)
  └── Sparse lexical: BM25Okapi (bm25_index.pkl / session BM25)
        │
        ▼
  Query Execution
  ├── Hybrid retrieval (BM25 + Dense via RRF) + Cross-Encoder reranker (ms-marco-MiniLM-L-6-v2)
  ├── Direct RAG (default) OR LangGraph ReAct Agent (search_documentation, estimate_monthly_cost)
  └── Generation via Groq (openai/gpt-oss-20b) with [source, page X] citations & refusal guardrails