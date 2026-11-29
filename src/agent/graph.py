import logging
from contextvars import ContextVar
from functools import lru_cache
from typing import Optional

from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent

from src.config import GENERATION_MODEL, GROQ_API_KEY
from src.ingestion.session_doc import SessionDocIndex, search_session_index
from src.retrieval.search import search_documents

logger = logging.getLogger(__name__)

_active_session_doc: ContextVar[Optional[SessionDocIndex]] = ContextVar(
    "_active_session_doc", default=None
)

AGENT_SYSTEM_PROMPT = """You are DocSage, a precision AI assistant for active documentation (either user-uploaded PDFs or indexed AWS technical documentation).

You have access to two tools:
- search_documentation: search the active document(s)
- estimate_monthly_cost: calculate an exact monthly/annual cost from an hourly rate

Decision rules:
1. For any question about the active documents -> call search_documentation (up to 2 focused queries if comparing multiple topics/documents), then immediately synthesize your final answer from the returned passages.
2. For cost/pricing questions involving arithmetic -> call estimate_monthly_cost once.
3. For greetings or meta questions about yourself -> answer directly without tools.
4. Base your answer ONLY on the returned tool context. Do not use outside knowledge to answer document questions.
5. If the returned passages do not contain the answer, respond strictly with: "I don't have enough information in the documentation to answer that."
6. Always cite sources as [source_doc, page X] when answering from documentation.
"""


@tool
def search_documentation(query: str) -> str:
    """Search the active document(s) (uploaded PDFs if present, otherwise default AWS docs)."""
    session_doc = _active_session_doc.get()
    chunks = (
        search_session_index(session_doc, query, top_k=4)
        if session_doc is not None
        else search_documents(query, top_k=4)
    )
    if not chunks:
        return "NO_RELEVANT_PASSAGES"
    return "\n\n---\n\n".join(
        f"[{c.get('source_doc') or c.get('source', 'doc')}, page {c.get('page_number', c.get('page', '?'))}]\n{c.get('text', '')}"
        for c in chunks
    )


@tool
def estimate_monthly_cost(hourly_rate: float, hours_per_month: int = 730) -> str:
    """Calculate exact monthly and annual cost from an hourly rate."""
    monthly = round(hourly_rate * hours_per_month, 2)
    annual = round(monthly * 12, 2)
    return (
        f"Hourly: ${hourly_rate:.4f} | "
        f"Monthly ({hours_per_month}h): ${monthly:.2f} | "
        f"Annual: ${annual:.2f}"
    )


@lru_cache(maxsize=1)
def get_agent():
    """Build and return the compiled LangGraph ReAct agent."""
    logger.info("Initialising DocSage agent ...")

    llm = ChatGroq(
        api_key=GROQ_API_KEY,
        model=GENERATION_MODEL,
        temperature=0.1,
        max_tokens=768,
        max_retries=1,
        reasoning_effort="low",
    )

    tools = [search_documentation, estimate_monthly_cost]
    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=AGENT_SYSTEM_PROMPT,
    )

    logger.info("DocSage agent ready.")
    return agent


def run_agent(question: str, session_doc: Optional[SessionDocIndex] = None) -> str:
    """Run the agent on a question, optionally scoped to uploaded session PDFs."""
    token = _active_session_doc.set(session_doc)
    try:
        agent = get_agent()
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 8},
        )
        return (result["messages"][-1].content or "").strip()
    except Exception as exc:
        logger.warning(f"Agent execution fallback triggered: {exc}")
        return "I don't have enough information in the documentation to answer that."
    finally:
        _active_session_doc.reset(token)