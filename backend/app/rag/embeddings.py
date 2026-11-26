import hashlib
import math
import re
from abc import ABC, abstractmethod

from app.core.config import settings

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class BaseEmbeddingProvider(ABC):
    name = "base"
    model = ""
    dimensions = 0

    @property
    def identity(self) -> str:
        return f"{self.name}:{self.model}:{self.dimensions}"

    @abstractmethod
    async def embed(self, texts: list[str], task: str = "document") -> list[list[float]]:
        ...


class LocalHashEmbeddingProvider(BaseEmbeddingProvider):
    """Deterministic offline embeddings (feature hashing of unigrams + bigrams). Used for tests and as a fallback."""
    name = "local"
    model = "hash-v1"

    def __init__(self, dimensions: int = 512):
        self.dimensions = dimensions

    def _vec(self, text: str) -> list[float]:
        toks = tokenize(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        vec = [0.0] * self.dimensions
        for f in feats:
            h = int(hashlib.md5(f.encode()).hexdigest(), 16)
            vec[h % self.dimensions] += 1.0 if (h >> 8) & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    async def embed(self, texts, task="document"):
        return [self._vec(t) for t in texts]


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str | None = None, dimensions: int = 768):
        from google import genai
        self.client = genai.Client(api_key=api_key)
        self.model = model or "gemini-embedding-001"
        self.dimensions = dimensions

    async def embed(self, texts, task="document"):
        from google.genai import types
        task_type = "RETRIEVAL_QUERY" if task == "query" else "RETRIEVAL_DOCUMENT"
        out: list[list[float]] = []
        for i in range(0, len(texts), 50):
            resp = await self.client.aio.models.embed_content(
                model=self.model, contents=texts[i:i + 50],
                config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=self.dimensions))
            out.extend(list(e.values) for e in resp.embeddings)
        return out


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str | None = None):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model or "text-embedding-3-small"
        self.dimensions = 1536

    async def embed(self, texts, task="document"):
        resp = await self.client.embeddings.create(model=self.model, input=texts)
        return [d.embedding for d in resp.data]


def create_embedding_provider(name: str | None = None) -> BaseEmbeddingProvider:
    key = (name or settings.embedding_provider).lower()
    if key == "gemini" and settings.gemini_api_key:
        return GeminiEmbeddingProvider(settings.gemini_api_key, settings.embedding_model)
    if key == "openai" and settings.openai_api_key:
        return OpenAIEmbeddingProvider(settings.openai_api_key, settings.embedding_model)
    return LocalHashEmbeddingProvider()
