"""Builds the knowledge base from the relational menu data. Prices/availability are intentionally excluded:
they are always read live from the database."""
import hashlib
import logging
import re
import asyncio

from app.models.documents import MenuItem
from app.rag.embeddings import BaseEmbeddingProvider, create_embedding_provider
from app.rag.retriever import HybridRetriever
from app.rag.vector_store import BaseVectorStore, Chunk, get_vector_store
from app.repositories import menu as menu_repo
from app.repositories import store as store_repo
from app.services.menu_service import SPICE_LABELS, category_map
from app.rag.ingestion import ingest as ingest_chunks

logger = logging.getLogger(__name__)

class RAGPipeline:
    def __init__(self) -> None:
        self.embedder = create_embedding_provider()
        self.store = get_vector_store()
        self.retriever = HybridRetriever(self.embedder, self.store)
        self.last_ingest: dict | None = None

    async def ingest(self) -> dict:
        self.last_ingest = await ingest_chunks(self.embedder, self.store)
        return self.last_ingest

    async def build_context(self, question: str) -> dict:
        matches = await self.retriever.retrieve(question)
        dish_ids = list(dict.fromkeys(
            chunk.metadata["menu_item_id"]
            for chunk, _score in matches
            if chunk.metadata.get("menu_item_id")
        ))
        return {
            "knowledge": "\n".join(chunk.text for chunk, _score in matches),
            "dish_ids": dish_ids,
        }


_pipeline: RAGPipeline | None = None


def get_rag_pipeline() -> RAGPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RAGPipeline()
    return _pipeline


async def _run_scheduled_reindex() -> None:
    try:
        await get_rag_pipeline().ingest()
    except Exception:
        logger.exception("scheduled RAG reindex failed")


def schedule_reindex() -> asyncio.Task:
    return asyncio.get_running_loop().create_task(_run_scheduled_reindex())


def preprocess(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def chunk_text(text: str, max_words: int = 120, overlap: int = 20) -> list[str]:
    words = preprocess(text).split(" ")
    if len(words) <= max_words:
        return [" ".join(words)] if words and words[0] else []
    out, step = [], max_words - overlap
    for i in range(0, len(words), step):
        out.append(" ".join(words[i:i + max_words]))
        if i + max_words >= len(words):
            break
    return out


def dish_documents(item: MenuItem, category: str) -> list[tuple[str, str]]:
    diet = "vegan" if item.is_vegan else "vegetarian" if item.is_vegetarian else "non-vegetarian"
    sections = [
        ("overview", f"{item.name} ({category}). {item.description} Dietary classification: {diet}. "
                     f"Dietary tags: {', '.join(item.dietary_tags) or 'none'}. Spice level: "
                     f"{SPICE_LABELS.get(item.spice_level)} ({item.spice_level}/3). Serving: {item.serving_size}."),
    ]
    ingredients = ", ".join(i.name for i in item.ingredients) or "not recorded"
    if item.allergen_info_verified:
        allergens = ", ".join(item.allergens) if item.allergens else "no major allergens recorded"
        allergen_text = f"Verified allergens: {allergens}."
    else:
        allergen_text = "Allergen information has NOT been verified for this dish."
    sections.append(("ingredients", f"{item.name} ingredients: {ingredients}. {allergen_text}"))
    prep = f"{item.name} preparation: {item.preparation or 'not recorded'}. Typical preparation time {item.prep_time_minutes} minutes."
    if item.nutrition and item.nutrition.verified:
        n = item.nutrition
        prep += (f" Verified nutrition per serving: {n.calories_kcal} kcal, protein {n.protein_g} g, "
                 f"carbohydrates {n.carbs_g} g, fat {n.fat_g} g.")
    else:
        prep += " Verified nutritional information is not available for this dish."
    sections.append(("preparation", prep))
    return sections


async def build_chunks() -> list[Chunk]:
    cats = await category_map()
    chunks: list[Chunk] = []
    for item in await menu_repo.list_items(limit=2000):
        cat = cats.get(item.category_id)
        for section, text in dish_documents(item, cat.name if cat else "Menu"):
            for n, piece in enumerate(chunk_text(text, max_words=160)):
                chunks.append(Chunk(id=f"dish:{item.id}:{section}:{n}", doc_id=f"dish:{item.id}", text=piece,
                                    metadata={"type": "dish", "menu_item_id": item.id, "dish": item.name,
                                              "section": section}))
    info = await store_repo.get_restaurant_settings()
    for key in ("about", "kitchen_notes"):
        for n, piece in enumerate(chunk_text(info.get(key, ""))):
            chunks.append(Chunk(id=f"restaurant:{key}:{n}", doc_id=f"restaurant:{key}", text=piece,
                                metadata={"type": "restaurant", "section": key}))
    policy = info.get("delivery", {}).get("policy")
    if policy:
        chunks.append(Chunk(id="restaurant:delivery:0", doc_id="restaurant:delivery", text=preprocess(policy),
                            metadata={"type": "restaurant", "section": "delivery"}))
    for c in chunks:
        c.content_hash = hashlib.sha256(c.text.encode()).hexdigest()[:20]
    return chunks


async def ingest(embedder: BaseEmbeddingProvider, store: BaseVectorStore) -> dict:
    """Incremental ingestion: only new/changed chunks are re-embedded; removed dishes are pruned."""
    chunks = await build_chunks()
    existing = await store.existing_hashes()
    identity = embedder.identity
    changed = [c for c in chunks if existing.get(c.id) != (c.content_hash, identity)]
    if changed:
        vectors = await embedder.embed([c.text for c in changed], task="document")
        for c, v in zip(changed, vectors):
            c.embedding = v
        await store.upsert(changed, identity)
    keep_ids = {c.id for c in chunks}
    stale = [cid for cid in existing if cid not in keep_ids]
    await store.delete_chunks(stale)
    logger.info("rag ingest: %s chunks, %s embedded, %s removed", len(chunks), len(changed), len(stale))
    return {"chunks": len(chunks), "embedded": len(changed), "removed": len(stale), "embedding": identity}
