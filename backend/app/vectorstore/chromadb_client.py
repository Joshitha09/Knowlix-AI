import os
import re
import logging
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from app.config import settings

logger = logging.getLogger("knowlix.vectorstore")


# ─── Embedding provider ───────────────────────────────────────────────────────

class EmbeddingProvider:
    def __init__(self):
        self._embedder = None
        self._mode = "unset"

    def _get_embedder(self):
        if self._embedder is not None:
            return self._embedder

        # 1. SentenceTransformers — best local option, no API key
        try:
            from langchain_community.embeddings import HuggingFaceEmbeddings
            self._embedder = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
            self._mode = "sentence-transformers"
            logger.info("Embedding provider: SentenceTransformers all-MiniLM-L6-v2")
            return self._embedder
        except Exception as e:
            logger.warning(f"SentenceTransformers unavailable: {e}")

        # 2. Gemini embeddings (optional, if key present and working)
        if settings.GEMINI_API_KEY and "your-google" not in settings.GEMINI_API_KEY:
            for m in ["models/gemini-embedding-001", "models/gemini-embedding-2"]:
                try:
                    from langchain_google_genai import GoogleGenerativeAIEmbeddings
                    emb = GoogleGenerativeAIEmbeddings(
                        model=m, google_api_key=settings.GEMINI_API_KEY)
                    emb.embed_query("test")
                    self._embedder = emb
                    self._mode = f"gemini-{m}"
                    logger.info(f"Embedding provider: Gemini {m}")
                    return self._embedder
                except Exception as e:
                    logger.warning(f"Gemini embedding '{m}' failed: {e}")

        # 3. Hash-based deterministic fallback
        logger.warning("Embedding provider: deterministic hash fallback (lower quality)")
        self._mode = "fallback"
        return None

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        embedder = self._get_embedder()
        if embedder:
            try:
                return embedder.embed_documents(texts)
            except Exception as e:
                logger.error(f"embed_documents error: {e}")
        logger.info("Using hash fallback for document embedding.")
        return [self._fallback_embed(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        embedder = self._get_embedder()
        if embedder:
            try:
                return embedder.embed_query(text)
            except Exception as e:
                logger.error(f"embed_query error: {e}")
        return self._fallback_embed(text)

    def _fallback_embed(self, text: str) -> List[float]:
        import hashlib, math
        vec = [0.0] * 384
        for word in text.lower().split():
            h = int(hashlib.md5(word.encode()).hexdigest(), 16)
            vec[h % 384] += (h % 1000) / 1000.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]


embedding_provider = EmbeddingProvider()


# ─── ChromaDB manager ─────────────────────────────────────────────────────────

class ChromaDBManager:
    def __init__(self):
        self.persist_directory = settings.CHROMA_PERSIST_DIRECTORY
        os.makedirs(self.persist_directory, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=ChromaSettings(allow_reset=True, anonymized_telemetry=False),
        )
        self.collection_name = "knowlix_document_chunks"
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            f"ChromaDB initialised at '{self.persist_directory}' "
            f"with collection '{self.collection_name}'."
        )

    # ── Indexing ──────────────────────────────────────────────────────────────

    def add_chunks(self, chunks: List[Any]) -> None:
        """Embed and upsert chunks into ChromaDB."""
        if not chunks:
            return

        ids       = [c.chunk_id      for c in chunks]
        texts     = [c.content       for c in chunks]
        metadatas = [c.metadata      for c in chunks]
        embeddings = embedding_provider.embed_documents(texts)

        self.collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        logger.info(f"Upserted {len(ids)} chunks into '{self.collection_name}'.")

    # ── Exact-match retrieval (for IDs / roll numbers) ────────────────────────

    def exact_match(
        self,
        search_term: str,
        user_id: str,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        """
        Fetch ALL chunks whose document text contains `search_term`
        (tries original, uppercase, and lowercase variants).
        Uses ChromaDB get() with $contains — substring match on stored text.
        Returns every matching chunk with score=1.0.
        """
        if not search_term or not search_term.strip():
            return []

        variants = list(dict.fromkeys([
            search_term.strip(),
            search_term.strip().upper(),
            search_term.strip().lower(),
        ]))

        seen_ids: set = set()
        all_chunks: List[Dict[str, Any]] = []

        for variant in variants:
            try:
                # ChromaDB requires single-field where OR $and for multiple fields
                results = self.collection.get(
                    where={"user_id": str(user_id)},
                    where_document={"$contains": variant},
                    include=["documents", "metadatas"],
                    limit=limit,
                )
                if results and results.get("ids"):
                    for cid, doc, meta in zip(
                        results["ids"],
                        results["documents"],
                        results["metadatas"],
                    ):
                        if cid not in seen_ids:
                            seen_ids.add(cid)
                            all_chunks.append({
                                "chunk_id": cid,
                                "content":  doc,
                                "metadata": meta if meta else {},
                                "score":    1.0,
                            })
            except Exception as e:
                logger.warning(f"exact_match variant '{variant}' failed: {e}")
                continue

        logger.info(
            f"exact_match('{search_term}') → {len(all_chunks)} chunk(s) "
            f"(tried {len(variants)} variants)."
        )
        return all_chunks

    # ── Semantic / vector retrieval ───────────────────────────────────────────

    def query(
        self,
        query_text: str,
        user_id: str,
        top_k: int = None,
        document_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Vector-similarity search, user-isolated.
        Returns up to top_k chunks sorted by cosine similarity descending.
        """
        k = top_k or settings.TOP_K
        query_embedding = embedding_provider.embed_query(query_text)

        where_filter: Dict[str, Any] = {"user_id": str(user_id)}
        if document_ids and len(document_ids) == 1:
            where_filter = {
                "$and": [
                    {"user_id": str(user_id)},
                    {"document_id": str(document_ids[0])},
                ]
            }

        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as e:
            logger.error(f"ChromaDB vector query failed: {e}")
            try:
                results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=k,
                    where={"user_id": str(user_id)},
                    include=["documents", "metadatas", "distances"],
                )
            except Exception as e2:
                logger.error(f"ChromaDB fallback query also failed: {e2}")
                return []

        chunks = []
        if results and results.get("ids") and results["ids"]:
            for cid, doc, meta, dist in zip(
                results["ids"][0],
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                score = round(1.0 - max(0.0, min(1.0, dist)), 4)
                chunks.append({
                    "chunk_id": cid,
                    "content":  doc,
                    "metadata": meta,
                    "score":    score,
                })

        chunks.sort(key=lambda x: x["score"], reverse=True)
        return chunks

    # ── Deletion ──────────────────────────────────────────────────────────────

    def delete_document_vectors(self, document_id: str, user_id: str) -> None:
        try:
            self.collection.delete(
                where={
                    "$and": [
                        {"user_id": str(user_id)},
                        {"document_id": str(document_id)},
                    ]
                }
            )
            logger.info(f"Deleted vectors for doc '{document_id}' (user '{user_id[:8]}…').")
        except Exception as e:
            logger.warning(f"$and delete failed ({e}); trying document_id only.")
            try:
                self.collection.delete(where={"document_id": str(document_id)})
            except Exception as e2:
                logger.error(f"Vector deletion failed: {e2}")


chroma_manager = ChromaDBManager()
