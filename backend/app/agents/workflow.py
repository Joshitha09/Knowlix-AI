import logging
from langgraph.graph import StateGraph, START, END
from app.agents.state import AgentState
from app.agents.nodes import (
    query_understanding_agent,
    planner_agent,
    retriever_agent,
    reranker_agent,
    reasoning_agent,
    validation_agent,
    response_agent
)

logger = logging.getLogger("knowlix.workflow")

# ── Compatibility shim ────────────────────────────────────────────────────────
# LangGraph 0.2.x references langchain.debug which was removed in langchain>=1.0.
# Patch it at import time so the workflow compiles without errors.
try:
    import langchain as _lc
    if not hasattr(_lc, "debug"):
        _lc.debug = False
    if not hasattr(_lc, "verbose"):
        _lc.verbose = False
except Exception:
    pass
# ─────────────────────────────────────────────────────────────────────────────

def build_multi_agent_workflow():
    """
    Constructs the 7-node LangGraph Multi-Agent RAG graph.
    """
    workflow = StateGraph(AgentState)

    # Add agent nodes
    workflow.add_node("query_understanding", query_understanding_agent)
    workflow.add_node("planner", planner_agent)
    workflow.add_node("retriever", retriever_agent)
    workflow.add_node("reranker", reranker_agent)
    workflow.add_node("reasoning", reasoning_agent)
    workflow.add_node("validation", validation_agent)
    workflow.add_node("response", response_agent)

    # Connect DAG flow
    workflow.add_edge(START, "query_understanding")
    workflow.add_edge("query_understanding", "planner")
    workflow.add_edge("planner", "retriever")
    workflow.add_edge("retriever", "reranker")
    workflow.add_edge("reranker", "reasoning")
    workflow.add_edge("reasoning", "validation")
    workflow.add_edge("validation", "response")
    workflow.add_edge("response", END)

    app = workflow.compile()
    logger.info("Compiled 7-node LangGraph Multi-Agent Workflow successfully.")
    return app

rag_workflow_app = build_multi_agent_workflow()

def run_rag_pipeline(query: str, user_id: str, conversation_id: str = None) -> AgentState:
    """
    Executes the multi-agent graph with initial state and returns final state.
    """
    initial_state: AgentState = {
        "query": query,
        "user_id": user_id,
        "conversation_id": conversation_id,
        "agent_steps": []
    }

    final_state = rag_workflow_app.invoke(initial_state)
    return final_state
