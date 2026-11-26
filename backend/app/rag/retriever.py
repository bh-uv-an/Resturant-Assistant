from app.rag.embeddings import BaseEmbeddingProvider, tokenize
from app.rag.vector_store import BaseVectorStore, Chunk

STOPWORDS = {"the", "a", "an", "is", "are", "does", "do", "what", "which", "in", "of", "for", "to", "and", "with",
             "contain", "contains", "used", "any", "me", "you", "your", "i", "it", "dish", "dishes", "food", "there"}


class HybridRetriever:
    """Semantic similarity blended with keyword overlap and dish-name boosting."""

    def __init__(self, embedder: BaseEmbeddingProvider, store: BaseVectorStore):
        self.embedder = embedder
        self.store = store

    async def retrieve(self, query: str, k: int = 6, dish_names: list[str] | None = None) -> list[tuple[Chunk, float]]:
        [qvec] = await self.embedder.embed([query], task="query")
        semantic = await self.store.query(qvec, k=max(k * 4, 20))
        candidates = {c.id: (c, s) for c, s in semantic}
        q_terms = {t for t in tokenize(query) if t not in STOPWORDS and len(t) > 2}
        names = [n.lower() for n in (dish_names or [])]
        q_lower = query.lower()
        if q_terms or names:
            for c in await self.store.all_chunks():
                dish = c.metadata.get("dish", "").lower()
                if dish and (dish in q_lower or dish in names) and c.id not in candidates:
                    candidates[c.id] = (c, 0.0)
        scored = []
        for c, sim in candidates.values():
            terms = set(tokenize(c.text))
            overlap = len(q_terms & terms) / (len(q_terms) or 1)
            dish = c.metadata.get("dish", "").lower()
            boost = 0.35 if dish and (dish in q_lower or dish in names) else 0.0
            scored.append((c, round(0.6 * sim + 0.4 * overlap + boost, 4)))
        scored.sort(key=lambda x: -x[1])
        return [s for s in scored[:k] if s[1] > 0.05]
