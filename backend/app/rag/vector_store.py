import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np
from pymongo import ReplaceOne

from app.database.connection import get_db


@dataclass
class Chunk:
    id: str
    doc_id: str
    text: str
    metadata: dict = field(default_factory=dict)
    content_hash: str = ""
    embedding: list[float] | None = None


class BaseVectorStore(ABC):
    @abstractmethod
    async def upsert(self, chunks: list[Chunk], embedding_identity: str) -> None: ...

    @abstractmethod
    async def delete_docs_except(self, keep_doc_ids: set[str]) -> int: ...

    @abstractmethod
    async def delete_chunks(self, chunk_ids: list[str]) -> None: ...

    @abstractmethod
    async def existing_hashes(self) -> dict[str, tuple[str, str]]: ...

    @abstractmethod
    async def query(self, vector: list[float], k: int) -> list[tuple[Chunk, float]]: ...

    @abstractmethod
    async def all_chunks(self) -> list[Chunk]: ...


class MongoVectorStore(BaseVectorStore):
    """Chunks + embeddings in MongoDB; an in-process numpy matrix cache is refreshed when the index version changes,
    so every API instance sees the same index."""

    def __init__(self, collection: str = "rag_chunks"):
        self.collection = collection
        self._version = None
        self._chunks: list[Chunk] = []
        self._matrix: np.ndarray | None = None
        self._lock = asyncio.Lock()

    @property
    def coll(self):
        return get_db()[self.collection]

    async def _bump(self) -> None:
        await get_db().rag_meta.update_one({"_id": self.collection}, {"$inc": {"version": 1}}, upsert=True)

    async def upsert(self, chunks, embedding_identity):
        if not chunks:
            return
        ops = [ReplaceOne({"_id": c.id}, {"_id": c.id, "doc_id": c.doc_id, "text": c.text, "metadata": c.metadata,
                                          "content_hash": c.content_hash, "embedding": c.embedding,
                                          "embedding_identity": embedding_identity}, upsert=True) for c in chunks]
        await self.coll.bulk_write(ops, ordered=False)
        await self._bump()

    async def delete_docs_except(self, keep_doc_ids):
        res = await self.coll.delete_many({"doc_id": {"$nin": list(keep_doc_ids)}})
        if res.deleted_count:
            await self._bump()
        return res.deleted_count

    async def delete_chunks(self, chunk_ids):
        if chunk_ids:
            await self.coll.delete_many({"_id": {"$in": chunk_ids}})
            await self._bump()

    async def existing_hashes(self):
        docs = await self.coll.find({}, {"content_hash": 1, "embedding_identity": 1}).to_list(None)
        return {d["_id"]: (d.get("content_hash", ""), d.get("embedding_identity", "")) for d in docs}

    async def _refresh(self) -> None:
        meta = await get_db().rag_meta.find_one({"_id": self.collection}) or {}
        version = meta.get("version", 0)
        if version == self._version and self._matrix is not None:
            return
        async with self._lock:
            if version == self._version and self._matrix is not None:
                return
            docs = await self.coll.find({}).to_list(None)
            self._chunks = [Chunk(id=d["_id"], doc_id=d["doc_id"], text=d["text"], metadata=d.get("metadata", {}),
                                  content_hash=d.get("content_hash", ""), embedding=d.get("embedding")) for d in docs]
            vecs = [c.embedding for c in self._chunks if c.embedding]
            if vecs and len(vecs) == len(self._chunks):
                m = np.asarray(vecs, dtype=np.float32)
                norms = np.linalg.norm(m, axis=1, keepdims=True)
                self._matrix = m / np.where(norms == 0, 1, norms)
            else:
                self._matrix = np.zeros((len(self._chunks), 1), dtype=np.float32)
            self._version = version

    async def query(self, vector, k):
        await self._refresh()
        if not self._chunks or self._matrix is None or self._matrix.shape[1] != len(vector):
            return []
        q = np.asarray(vector, dtype=np.float32)
        q = q / (np.linalg.norm(q) or 1)
        scores = self._matrix @ q
        idx = np.argsort(-scores)[:k]
        return [(self._chunks[i], float(scores[i])) for i in idx]

    async def all_chunks(self):
        await self._refresh()
        return list(self._chunks)


_store: BaseVectorStore | None = None


def get_vector_store() -> BaseVectorStore:
    global _store
    if _store is None:
        _store = MongoVectorStore()
    return _store


def reset_vector_store() -> None:
    global _store
    _store = None
