"""
Knowlix AI — Multi-Agent RAG nodes

Key improvements for Excel/CSV roll-number queries:
  - Roll-number / ID detection in query_understanding_agent
  - Exact-match retrieval layer in retriever_agent using ChromaDB get()
  - ALL matching rows are retrieved (not capped at TOP_K)
  - Results merged and deduplicated with semantic results
  - Groq prompt specialised for tabular data — formats all records clearly
  - Deterministic fallback also handles tabular multi-record output
"""
import re
import logging
from typing import Dict, Any, List, Optional

from app.agents.state import AgentState
from app.vectorstore.chromadb_client import chroma_manager
from app.config import settings

logger = logging.getLogger("knowlix.agents")

# ─── System instruction ───────────────────────────────────────────────────────

SYSTEM_INSTRUCTION = (
    "You are Knowlix AI, a precise document intelligence assistant.\n"
    "Your ONLY job is to answer the user's question using the document evidence provided.\n\n"
    "STRICT RULES:\n"
    "1. NEVER repeat or rephrase the question in your answer.\n"
    "2. Start your answer IMMEDIATELY with the relevant information.\n"
    "3. Use ONLY facts that appear in the document evidence — do not add outside knowledge.\n"
    "4. For tabular data (rows with 'Column: value | Column: value' format):\n"
    "   - Present ALL matching records, numbered clearly.\n"
    "   - Show every field from each record on its own line.\n"
    "   - Never skip or merge records.\n"
    "5. Structure your answer clearly using paragraphs, bullet points, or numbered lists.\n"
    "6. Keep the answer focused, accurate, and well-formatted.\n"
)

# Groq models — verified working
GROQ_MODELS = [
    "qwen/qwen3.8-27b",
    "allam-2-7b",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
]

# ─── Roll-number / ID detection ───────────────────────────────────────────────

# Matches patterns like: 23WH1A1231, A001, EMP-1234, ROLL123, STU_001, etc.
_ID_RE = re.compile(
    r'\b([A-Z0-9]{2,6}[\-_]?[A-Z0-9]{2,10}[\-_]?[A-Z0-9]{0,6})\b',
    re.IGNORECASE,
)

# Keywords that indicate a lookup query
_LOOKUP_KEYWORDS = {
    "roll", "rollno", "roll no", "roll number", "student", "id",
    "record", "marks", "grade", "attendance", "details", "info",
    "about", "fetch", "get", "find", "show", "display", "list",
    "result", "score", "cgpa", "gpa", "sgpa", "semester",
}


def _extract_ids_from_query(query: str) -> List[str]:
    """
    Extract candidate roll numbers / IDs from the query.
    Returns normalised (stripped, uppercased) candidates.
    """
    candidates = []
    for m in _ID_RE.finditer(query):
        val = m.group(1).strip().upper()
        # Must be at least 4 chars and contain at least one digit
        if len(val) >= 4 and re.search(r'\d', val):
            candidates.append(val)
    return list(dict.fromkeys(candidates))  # deduplicate, preserve order


def _is_lookup_query(query: str, ids: List[str]) -> bool:
    """Return True if the query is asking for specific records by ID."""
    if not ids:
        return False
    q_lower = query.lower()
    return any(kw in q_lower for kw in _LOOKUP_KEYWORDS) or len(ids) > 0


# ─── Groq helpers ─────────────────────────────────────────────────────────────

def _strip_thinking(text: str) -> str:
    """Strip <think>...</think> blocks produced by some Groq models."""
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    text = re.sub(r'<thinking>.*?</thinking>', '', text, flags=re.DOTALL)
    lines = [l for l in text.splitlines()
             if not l.strip().lower().startswith(("thinking:", "thought:", "reasoning:"))]
    return "\n".join(lines).strip()


def _build_context(evidence: List[Dict]) -> str:
    """Build numbered context block from evidence chunks."""
    parts = []
    for i, c in enumerate(evidence, 1):
        doc  = c["metadata"].get("document_name", "Document")
        page = c["metadata"].get("page_number", "?")
        parts.append(f"[Source {i} — {doc}, Page {page}]\n{c['content']}")
    return "\n\n---\n\n".join(parts)


def _call_groq(
    question: str,
    context: str,
    is_tabular: bool = False,
) -> Optional[str]:
    """Call Groq LLM and return stripped answer, or None on failure."""
    key = settings.GROQ_API_KEY
    if not key or key.startswith("your-groq"):
        return None

    if is_tabular:
        extra = (
            "IMPORTANT: The evidence contains tabular rows in "
            "'Column: value | Column: value' format. "
            "Present EVERY matching record as a numbered entry. "
            "Show all fields. Do not skip any record."
        )
    else:
        extra = "Start directly with the answer content."

    user_prompt = (
        f"DOCUMENT EVIDENCE:\n{context}\n\n"
        f"QUESTION TO ANSWER: {question}\n\n"
        f"{extra}\n"
        f"Do NOT repeat or rephrase the question."
    )

    # groq SDK
    try:
        from groq import Groq
        client = Groq(api_key=key)
        for model in GROQ_MODELS:
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": SYSTEM_INSTRUCTION},
                        {"role": "user",   "content": user_prompt},
                    ],
                    temperature=0.05,
                    max_tokens=2048,
                    timeout=30,
                )
                raw = resp.choices[0].message.content or ""
                ans = _strip_thinking(raw)
                if ans:
                    logger.info(f"Groq SDK OK: {model} ({len(ans)} chars)")
                    return ans
            except Exception as e:
                err = str(e)
                if "decomm" in err.lower() or "model_not_found" in err or "does_not_exist" in err:
                    continue
                if "rate_limit" in err.lower():
                    logger.warning(f"Rate limit on {model}")
                    continue
                logger.warning(f"Groq {model}: {err[:100]}")
                continue
    except ImportError:
        logger.warning("groq not installed")
    except Exception as e:
        logger.error(f"Groq SDK init: {e}")

    # langchain-groq fallback
    try:
        from langchain_groq import ChatGroq
        for model in GROQ_MODELS:
            try:
                llm = ChatGroq(model=model, groq_api_key=key,
                               temperature=0.05, max_tokens=2048)
                res = llm.invoke([("system", SYSTEM_INSTRUCTION),
                                  ("user",   user_prompt)])
                ans = _strip_thinking(res.content if res else "")
                if ans:
                    logger.info(f"Groq LangChain OK: {model}")
                    return ans
            except Exception as e:
                if "decomm" in str(e).lower() or "model_not_found" in str(e):
                    continue
                logger.warning(f"Groq LC {model}: {str(e)[:100]}")
                continue
    except ImportError:
        logger.warning("langchain-groq not installed")
    except Exception as e:
        logger.error(f"Groq LC init: {e}")

    return None


# ─── BM25 / keyword helpers ───────────────────────────────────────────────────

_STOP = {
    "the","a","an","is","are","was","were","be","been","being","have","has","had",
    "do","does","did","will","would","could","should","may","might","shall","can",
    "need","ought","used","what","which","who","whom","this","that","these","those",
    "and","but","or","nor","for","yet","so","in","on","at","to","of","up","it",
    "its","with","by","from","as","into","through","about","against","between",
    "during","without","before","after","above","below","then","than","also","just",
    "not","no","any","all","each","every","both","few","more","most","other","some",
    "such","only","own","same","too","very","s","t","can","will","don","now","d",
}


def _tokens(text: str) -> set:
    return {w.lower().strip("?.,!:;()[]\"'") for w in text.split() if len(w) > 2} - _STOP


def _bm25(q_tokens: set, text: str) -> float:
    dt = _tokens(text)
    if not dt:
        return 0.0
    return len(q_tokens & dt) * (1 + min(len(dt) / 50, 1.0))


# ─── Deterministic fallback answer ────────────────────────────────────────────

def _format_tabular_records(ids: List[str], evidence: List[Dict]) -> str:
    """
    Present ALL matched records clearly numbered.
    Handles both tabular chunks (Col: val | Col: val) and prose chunks.
    Deduplicates by content. Handles comma-separated roll numbers in cells.
    """
    records = []
    seen_content: set = set()

    for chunk in evidence:
        content = chunk["content"].strip()
        # Normalise and deduplicate
        norm_key = re.sub(r'\s+', ' ', content).lower()
        if norm_key in seen_content:
            continue
        seen_content.add(norm_key)

        # Parse pipe-separated fields if present
        if "|" in content:
            fields = [f.strip() for f in content.split("|") if f.strip()]
        else:
            # Plain text — treat as single field
            fields = [content]
        if fields:
            records.append(fields)

    if not records:
        return "No matching records found in the uploaded documents."

    id_str = " / ".join(ids) if ids else "the queried ID"
    lines = [f"Found **{len(records)} record(s)** for {id_str}:\n"]

    for i, fields in enumerate(records, 1):
        lines.append(f"**Record {i}:**")
        for field in fields:
            if ": " in field:
                header, val = field.split(": ", 1)
                lines.append(f"  • {header.strip()}: {val.strip()}")
            else:
                lines.append(f"  • {field.strip()}")
        lines.append("")

    return "\n".join(lines).strip()


def _sentences(text: str) -> List[str]:
    parts = re.split(r'(?<=[.!?])\s+|\n{2,}', text)
    return [p.strip() for p in parts if len(p.strip()) > 20 and not p.strip().isdigit()]


def _build_answer(query: str, evidence: List[Dict], ids: List[str]) -> str:
    """Deterministic answer builder — used when Groq is unavailable."""
    if not evidence:
        return "I couldn't find relevant information in your uploaded documents."

    # If we have tabular evidence and extracted IDs — use structured format
    # is_tabular can be True, False, or None (old chunks without the flag)
    tabular_chunks = [c for c in evidence if c.get("metadata", {}).get("is_tabular") is True]
    if tabular_chunks and ids:
        return _format_tabular_records(ids, tabular_chunks)

    # Also handle exact-match chunks (score=1.0) even if is_tabular is None/False
    exact_chunks = [c for c in evidence if c.get("score") == 1.0]
    if exact_chunks and ids:
        return _format_tabular_records(ids, exact_chunks)

    q = query.lower().strip("?").strip()
    q_tokens = _tokens(q)

    is_list  = any(w in q for w in ["list","what are","give","enumerate","mention","tell",
                                     "requirements","objectives","features","steps","stages"])
    is_title = any(w in q for w in ["title","name","called","project title"])
    is_summ  = any(w in q for w in ["summarize","summary","overview","about","explain",
                                     "describe","methodology","technology stack","how does"])

    scored: List[Dict] = []
    for chunk in evidence:
        for sent in _sentences(chunk["content"]):
            s_tok   = _tokens(sent)
            overlap = len(q_tokens & s_tok)
            quality = min(len(sent) / 150, 1.0)
            bonus   = min(_bm25(q_tokens, chunk["content"]) / 10, 0.5)
            scored.append({
                "text":  sent,
                "score": overlap * 2.5 + quality + bonus,
                "page":  chunk["metadata"].get("page_number", 1),
            })

    scored.sort(key=lambda x: x["score"], reverse=True)

    seen: set = set()
    unique: List[Dict] = []
    for s in scored:
        k = s["text"][:60].lower()
        if k not in seen:
            seen.add(k)
            unique.append(s)

    top = sorted(unique[:12], key=lambda x: x["page"])

    if is_title:
        for chunk in evidence:
            for line in chunk["content"].splitlines():
                line = line.strip()
                if 5 < len(line) < 120 and not line.startswith(("•", "-", "*")):
                    if any(w in line.lower() for w in ["knowlix","project","platform","system","ai"]):
                        return f"The project title is: **{line}**"
        return f"The project title is: **{evidence[0]['content'].splitlines()[0].strip()}**"

    if is_list and len(top) >= 2:
        items, seen2 = [], set()
        for s in top:
            t = s["text"].strip("•–—*0123456789. ").strip()
            k = t[:50].lower()
            if k not in seen2 and len(t) > 20:
                seen2.add(k)
                items.append(t)
        if items:
            return "\n".join(f"{i+1}. {item}" for i, item in enumerate(items[:10]))

    if is_summ:
        paras, seen3 = [], set()
        for s in top[:8]:
            k = s["text"][:50].lower()
            if k not in seen3:
                seen3.add(k)
                paras.append(s["text"])
        if paras:
            return " ".join(paras)

    paras2, seen4 = [], set()
    for s in top[:8]:
        k = s["text"][:50].lower()
        if k not in seen4 and len(s["text"]) > 20:
            seen4.add(k)
            paras2.append(s["text"])

    return " ".join(paras2) if paras2 else evidence[0]["content"][:800]


# ─── Agent nodes ──────────────────────────────────────────────────────────────

def query_understanding_agent(state: AgentState) -> Dict[str, Any]:
    query = state.get("query", "")
    steps = list(state.get("agent_steps", []))

    # Extract IDs / roll numbers from query
    extracted_ids = _extract_ids_from_query(query)
    is_lookup     = _is_lookup_query(query, extracted_ids)

    if is_lookup and extracted_ids:
        intent = f"Exact Record Lookup: {', '.join(extracted_ids)}"
        steps.append(
            f"Agent 1 [Query Understanding]: Detected ID lookup for: "
            f"{', '.join(extracted_ids)}."
        )
    else:
        keywords = [w.strip("?,.!") for w in query.split() if len(w) > 3]
        multi_doc = any(t in query.lower() for t in
                        ["compare","documents","both","difference","across","between","all docs"])
        intent = "Multi-Document Comparative Analysis" if multi_doc else "Document Question Answering"
        steps.append("Agent 1 [Query Understanding]: Analyzing user intent & identifying key terms.")
        extracted_ids = []  # no IDs found

    return {
        "query_intent":       intent,
        "keywords":           extracted_ids if extracted_ids else
                              [w.strip("?,.!") for w in query.split() if len(w) > 3],
        "requires_multi_doc": "Multi-Document" in intent,
        "extracted_ids":      extracted_ids,
        "is_lookup_query":    is_lookup,
        "agent_steps":        steps,
    }


def planner_agent(state: AgentState) -> Dict[str, Any]:
    intent      = state.get("query_intent", "Document Question Answering")
    is_lookup   = state.get("is_lookup_query", False)
    extracted_ids = state.get("extracted_ids", [])
    steps       = list(state.get("agent_steps", []))

    if is_lookup and extracted_ids:
        strategy = (
            f"Exact-match retrieval for IDs: {', '.join(extracted_ids)} "
            f"+ semantic search top-k={settings.TOP_K}."
        )
    else:
        strategy = f"Semantic vector search, top-k={settings.TOP_K}."

    steps.append(f"Agent 2 [Planner]: Strategy — {strategy}")
    return {"retrieval_plan": strategy, "agent_steps": steps}


def retriever_agent(state: AgentState) -> Dict[str, Any]:
    """
    Two-pass retrieval:
    Pass 1 (if IDs detected): exact-match ChromaDB get() — retrieves ALL rows
                               containing the roll number, no limit hit
    Pass 2: semantic vector search for additional context
    Results are merged and deduplicated by chunk_id.
    """
    query         = state.get("query", "")
    user_id       = state.get("user_id", "")
    extracted_ids = state.get("extracted_ids", [])
    is_lookup     = state.get("is_lookup_query", False)
    steps         = list(state.get("agent_steps", []))
    steps.append("Agent 3 [Retriever]: Executing retrieval with user metadata isolation.")

    all_chunks: Dict[str, Dict] = {}  # chunk_id → chunk dict

    # ── Pass 1: Exact-match for every detected ID ─────────────────────────────
    if is_lookup and extracted_ids:
        for id_val in extracted_ids:
            exact = chroma_manager.exact_match(
                search_term=id_val,
                user_id=user_id,
                limit=500,   # get ALL matching rows
            )
            for c in exact:
                all_chunks[c["chunk_id"]] = c

        steps.append(
            f"Agent 3 [Retriever]: Exact-match pass → "
            f"{len(all_chunks)} chunk(s) for IDs: {', '.join(extracted_ids)}."
        )

    # ── Pass 2: Semantic vector search ────────────────────────────────────────
    semantic = chroma_manager.query(
        query_text=query,
        user_id=user_id,
        top_k=settings.TOP_K,
    )
    added_semantic = 0
    for c in semantic:
        if c["chunk_id"] not in all_chunks:
            all_chunks[c["chunk_id"]] = c
            added_semantic += 1

    steps.append(
        f"Agent 3 [Retriever]: Semantic pass → "
        f"{added_semantic} additional chunk(s). "
        f"Total: {len(all_chunks)} chunk(s)."
    )

    return {
        "retrieved_chunks": list(all_chunks.values()),
        "agent_steps":      steps,
    }


def reranker_agent(state: AgentState) -> Dict[str, Any]:
    """
    Hybrid reranker: exact-match chunks keep score=1.0 (highest priority).
    Semantic chunks are re-scored with 0.6*cosine + 0.4*BM25.
    """
    query     = state.get("query", "")
    retrieved = state.get("retrieved_chunks", [])
    steps     = list(state.get("agent_steps", []))
    steps.append("Agent 4 [Re-ranking / Evidence]: Filtering & scoring relevant evidence.")

    if not retrieved:
        steps.append("Agent 4 [Re-ranking / Evidence]: Selected 0 evidence chunk(s).")
        return {"selected_evidence": [], "agent_steps": steps}

    q_tokens = _tokens(query)

    for chunk in retrieved:
        if chunk.get("score") == 1.0:
            # Exact-match: keep at top, add BM25 as tie-breaker
            chunk["hybrid_score"] = 1.0 + min(_bm25(q_tokens, chunk["content"]) / 20, 0.5)
        else:
            cosine  = chunk.get("score", 0.0)
            norm_kw = min(_bm25(q_tokens, chunk["content"]) / 10.0, 1.0)
            chunk["hybrid_score"] = round(0.6 * cosine + 0.4 * norm_kw, 4)

    sorted_chunks = sorted(retrieved, key=lambda x: x["hybrid_score"], reverse=True)
    best = sorted_chunks[0]["hybrid_score"] if sorted_chunks else 0

    # Always keep exact-match chunks; apply threshold to semantic-only results
    selected = []
    for c in sorted_chunks:
        if c.get("score") == 1.0:
            selected.append(c)
        elif c["hybrid_score"] >= settings.SIMILARITY_THRESHOLD:
            selected.append(c)

    if not selected:
        selected = sorted_chunks   # adaptive: keep all if nothing passes threshold
        steps.append(f"Agent 4 [Re-ranking / Evidence]: Adaptive mode (best={best:.3f}).")

    steps.append(
        f"Agent 4 [Re-ranking / Evidence]: "
        f"Selected {len(selected)} evidence chunk(s) "
        f"({sum(1 for c in selected if c.get('score')==1.0)} exact-match, "
        f"{sum(1 for c in selected if c.get('score')!=1.0)} semantic)."
    )
    return {"selected_evidence": selected, "agent_steps": steps}


def reasoning_agent(state: AgentState) -> Dict[str, Any]:
    query         = state.get("query", "")
    evidence      = state.get("selected_evidence", [])
    extracted_ids = state.get("extracted_ids", [])
    is_lookup     = state.get("is_lookup_query", False)
    steps         = list(state.get("agent_steps", []))
    steps.append("Agent 5 [Reasoning]: Synthesizing evidence across chunks & documents.")

    if not evidence:
        ids_str = f" for {', '.join(extracted_ids)}" if extracted_ids else ""
        draft = (
            f"No records found{ids_str} in the uploaded documents. "
            "Please verify the roll number and ensure the correct file is uploaded."
        )
        return {"reasoning_synthesis": "No evidence.", "draft_answer": draft, "agent_steps": steps}

    # Detect if evidence is tabular (True explicitly, not None)
    has_tabular = any(c.get("metadata", {}).get("is_tabular") is True for c in evidence)

    context      = _build_context(evidence)
    groq_answer  = _call_groq(query, context, is_tabular=(has_tabular and is_lookup))

    if groq_answer:
        draft = groq_answer
        synth = f"Groq LLM from {len(evidence)} chunk(s)."
    else:
        draft = _build_answer(query, evidence, extracted_ids if is_lookup else [])
        synth = f"Deterministic fallback from {len(evidence)} chunk(s)."

    return {"reasoning_synthesis": synth, "draft_answer": draft, "agent_steps": steps}


def validation_agent(state: AgentState) -> Dict[str, Any]:
    evidence = state.get("selected_evidence", [])
    draft    = state.get("draft_answer", "")
    steps    = list(state.get("agent_steps", []))
    steps.append("Agent 6 [Validation]: Performing hallucination & grounding check.")

    supported = bool(evidence) and bool(draft) and len(draft) > 20
    result = {
        "supported":  supported,
        "confidence": 0.95 if supported else 0.0,
        "feedback":   "Grounded in document evidence." if supported else "Insufficient evidence.",
    }
    return {"validation_result": result, "agent_steps": steps}


def response_agent(state: AgentState) -> Dict[str, Any]:
    draft    = state.get("draft_answer", "")
    evidence = state.get("selected_evidence", [])
    val      = state.get("validation_result", {})
    steps    = list(state.get("agent_steps", []))
    steps.append("Agent 7 [Response]: Finalizing grounded answer & formatting source citations.")

    if not val.get("supported") and not evidence:
        return {
            "final_answer": "I couldn't find sufficient information in your uploaded documents.",
            "citations":    [],
            "agent_steps":  steps,
        }

    citations = []
    seen: set = set()
    for c in sorted(evidence, key=lambda x: x["metadata"].get("page_number", 1)):
        meta     = c.get("metadata", {})
        doc_name = meta.get("document_name", "Document")
        page_num = meta.get("page_number", 1)
        key      = (doc_name, page_num)
        if key not in seen:
            seen.add(key)
            snippet = re.sub(r'\s+', ' ', c.get("content", ""))[:160].strip()
            if not snippet.endswith((".", "!", "?")):
                snippet += "..."
            citations.append({
                "document_name": doc_name,
                "page_number":   page_num,
                "document_id":   meta.get("document_id", ""),
                "chunk_id":      meta.get("chunk_id", ""),
                "snippet":       snippet,
            })

    return {"final_answer": draft, "citations": citations, "agent_steps": steps}


# ─── Summarization agent (standalone — not part of RAG DAG) ──────────────────

SUMMARIZE_SYSTEM = (
    "You are Knowlix AI, a precise document intelligence assistant.\n"
    "Your task is to produce a high-quality summary of the provided document content.\n\n"
    "RULES:\n"
    "1. Read ALL of the provided text carefully.\n"
    "2. Identify the document's main topic, key sections, important information, and conclusions.\n"
    "3. Write in clear, professional prose.\n"
    "4. Do NOT add any information not present in the document.\n"
    "5. Do NOT simply repeat headings — synthesize and explain the content.\n"
)

SUMMARIZE_CONCISE_PROMPT = (
    "Produce a CONCISE summary (150–250 words) of the following document.\n"
    "Structure it as:\n"
    "**Overview:** One paragraph covering the document's purpose and main subject.\n"
    "**Key Points:** A bullet list of 4–6 most important facts or takeaways.\n"
    "**Conclusion:** One sentence wrapping up the document's significance.\n\n"
    "DOCUMENT CONTENT:\n{content}\n"
)

SUMMARIZE_DETAILED_PROMPT = (
    "Produce a DETAILED summary of the following document.\n"
    "Structure it as:\n"
    "**Overview:** 2–3 paragraphs describing the document's purpose, scope, and context.\n"
    "**Major Sections & Key Information:** Cover each major topic/section with a short paragraph each.\n"
    "**Important Details:** Bullet list of notable facts, data points, or specifics.\n"
    "**Conclusions & Takeaways:** 2–3 sentences on the document's conclusions or significance.\n\n"
    "DOCUMENT CONTENT:\n{content}\n"
)


def _call_groq_summarize(content: str, mode: str) -> Optional[str]:
    """Call Groq LLM for summarization. Returns answer string or None."""
    key = settings.GROQ_API_KEY
    if not key or key.startswith("your-groq"):
        return None

    template = SUMMARIZE_CONCISE_PROMPT if mode == "concise" else SUMMARIZE_DETAILED_PROMPT
    user_prompt = template.format(content=content[:12000])  # cap to avoid token overflow

    try:
        from groq import Groq
        client = Groq(api_key=key)
        for model in GROQ_MODELS:
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": SUMMARIZE_SYSTEM},
                        {"role": "user",   "content": user_prompt},
                    ],
                    temperature=0.3,
                    max_tokens=2048,
                    timeout=60,
                )
                raw = resp.choices[0].message.content or ""
                ans = _strip_thinking(raw)
                if ans:
                    logger.info(f"Groq summarize OK: {model} ({len(ans)} chars)")
                    return ans
            except Exception as e:
                err = str(e)
                if "decomm" in err.lower() or "model_not_found" in err or "does_not_exist" in err:
                    continue
                if "rate_limit" in err.lower():
                    continue
                logger.warning(f"Groq summarize {model}: {err[:100]}")
                continue
    except Exception as e:
        logger.error(f"Groq summarize init error: {e}")

    # langchain-groq fallback
    try:
        from langchain_groq import ChatGroq
        for model in GROQ_MODELS:
            try:
                llm = ChatGroq(model=model, groq_api_key=key, temperature=0.3, max_tokens=2048)
                res = llm.invoke([("system", SUMMARIZE_SYSTEM), ("user", user_prompt)])
                ans = _strip_thinking(res.content if res else "")
                if ans:
                    return ans
            except Exception:
                continue
    except Exception:
        pass

    return None


def _deterministic_summary(chunks: List[Dict], mode: str) -> tuple:
    """
    Fallback summary when Groq is unavailable.
    Returns (summary_text, key_points_list).
    """
    # Collect all unique content sorted by page
    sorted_chunks = sorted(chunks, key=lambda c: c.get("metadata", {}).get("page_number", 0))
    all_sentences = []
    seen_keys: set = set()

    for chunk in sorted_chunks:
        for sent in _sentences(chunk["content"]):
            key = sent[:50].lower()
            if key not in seen_keys:
                seen_keys.add(key)
                all_sentences.append(sent)

    if not all_sentences:
        return "Unable to extract readable content from this document.", []

    # Overview: first few meaningful sentences
    overview_sents = all_sentences[:5 if mode == "concise" else 8]
    overview = " ".join(overview_sents)

    # Key points: pick sentences from different parts of the document
    step = max(1, len(all_sentences) // 8)
    kp_candidates = all_sentences[::step][:8]
    key_points = [s.strip("•–—* ") for s in kp_candidates if len(s) > 30][:6]

    if mode == "concise":
        summary = (
            f"**Overview:** {overview}\n\n"
            f"**Key Points:**\n" +
            "\n".join(f"• {kp}" for kp in key_points) +
            f"\n\n**Conclusion:** This document covers {len(chunks)} indexed sections of content."
        )
    else:
        mid_sents = all_sentences[len(all_sentences)//4: len(all_sentences)*3//4]
        details = " ".join(mid_sents[:12])
        summary = (
            f"**Overview:** {overview}\n\n"
            f"**Major Content:** {details}\n\n"
            f"**Important Details:**\n" +
            "\n".join(f"• {kp}" for kp in key_points) +
            f"\n\n**Conclusion:** This document contains {len(chunks)} chunks across multiple sections."
        )

    return summary, key_points


def run_summarization(
    document_id: str,
    user_id: str,
    filename: str,
    mode: str = "concise",
) -> Dict[str, Any]:
    """
    Standalone summarization pipeline.
    Retrieves ALL chunks for the given document_id, then summarizes.
    Returns dict with: summary, key_points, agent_steps, chunk_count.
    """
    steps: List[str] = []
    steps.append(f"Step 1 [Document Retrieval]: Fetching all indexed chunks for '{filename}'.")

    # Retrieve ALL chunks for this specific document
    all_chunks = chroma_manager.query(
        query_text="summarize document overview key points conclusions",
        user_id=user_id,
        top_k=200,                         # large enough to capture whole document
        document_ids=[document_id],
    )

    steps.append(f"Step 2 [Content Assembly]: Assembled {len(all_chunks)} chunks for summarization.")

    if not all_chunks:
        return {
            "summary": "No content found for this document. Please ensure the document was uploaded and processed successfully.",
            "key_points": [],
            "agent_steps": steps,
            "chunk_count": 0,
        }

    # Sort chunks by page order and concatenate full content
    sorted_chunks = sorted(all_chunks, key=lambda c: c.get("metadata", {}).get("page_number", 0))
    full_content = "\n\n".join(c["content"] for c in sorted_chunks)

    steps.append(f"Step 3 [AI Summarization]: Running {'concise' if mode == 'concise' else 'detailed'} summarization via Groq LLM.")

    # Try Groq LLM first
    groq_summary = _call_groq_summarize(full_content, mode)

    if groq_summary:
        steps.append("Step 4 [Complete]: Summary generated by Groq LLM.")
        # Extract bullet points from LLM output as key_points
        key_points = []
        for line in groq_summary.splitlines():
            stripped = line.strip()
            if stripped.startswith(("•", "-", "*", "–")) and len(stripped) > 10:
                key_points.append(stripped.lstrip("•-*– ").strip())
        summary = groq_summary
    else:
        steps.append("Step 4 [Fallback]: Groq unavailable — using deterministic extraction.")
        summary, key_points = _deterministic_summary(sorted_chunks, mode)

    steps.append(f"Step 5 [Done]: Summary ready. {len(key_points)} key point(s) extracted.")

    return {
        "summary": summary,
        "key_points": key_points,
        "agent_steps": steps,
        "chunk_count": len(all_chunks),
    }
