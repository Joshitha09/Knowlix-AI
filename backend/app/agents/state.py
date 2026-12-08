from typing import List, Dict, Any, Optional, TypedDict


class AgentState(TypedDict, total=False):
    # Input
    query:            str
    user_id:          str
    conversation_id:  Optional[str]

    # Query understanding
    query_intent:       str
    keywords:           List[str]
    requires_multi_doc: bool
    extracted_ids:      List[str]   # roll numbers / IDs detected in the query
    is_lookup_query:    bool        # True when query is for specific records by ID

    # Planning
    retrieval_plan: str

    # Retrieval
    retrieved_chunks: List[Dict[str, Any]]

    # Re-ranking
    selected_evidence: List[Dict[str, Any]]

    # Reasoning
    reasoning_synthesis: str
    draft_answer:        str

    # Validation
    validation_result: Dict[str, Any]

    # Response
    citations:    List[Dict[str, Any]]
    final_answer: str
    agent_steps:  List[str]
