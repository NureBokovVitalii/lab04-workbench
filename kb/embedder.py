"""Моделі ембедингів.

GeminiEmbedder – робоча модель за МВ (gemini-embedding-001 з task_type; gemini-embedding-2
без task_type, тип задачі – префіксом у тексті). LocalMiniLMEmbedder – стандартна локальна
модель Chroma all-MiniLM-L6-v2 (ONNX, без мережі після завантаження). HashEmbedder – лише тести.
Провайдера обирає make_embedder() за змінною EMBED_MODEL.
"""

import hashlib
import math
import os
import re
from pathlib import Path
from typing import Protocol


class Embedder(Protocol):
    name: str     # потрапляє в метадані колекції

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


class GeminiEmbedder:
    """Gemini Embeddings: різні типи задачі для документів і запитів."""

    PREFIX_DOC = "title: none | text: "          # gemini-embedding-2: тип задачі префіксом
    PREFIX_QUERY = "task: search result | query: "

    def __init__(self, model: str = "gemini-embedding-001", dim: int = 768, batch_size: int = 50):
        from google import genai

        self.model, self.dim, self.batch_size = model, dim, batch_size
        self.name = f"{model}:{dim}"
        self.calls = 0                       # лічильник запитів до API
        self._client = genai.Client()        # GEMINI_API_KEY з оточення
        self._task_type = not model.startswith("gemini-embedding-2")

    def _embed(self, texts: list[str], task: str) -> list[list[float]]:
        from google.genai import types

        if not self._task_type:
            prefix = self.PREFIX_DOC if task == "RETRIEVAL_DOCUMENT" else self.PREFIX_QUERY
            texts = [prefix + t for t in texts]
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            self.calls += 1
            cfg = types.EmbedContentConfig(output_dimensionality=self.dim,
                                           task_type=task if self._task_type else None)
            response = self._client.models.embed_content(
                model=self.model, contents=texts[i:i + self.batch_size], config=cfg)
            vectors += [_normalize(list(e.values)) for e in response.embeddings]
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


class LocalMiniLMEmbedder:
    """all-MiniLM-L6-v2 (стандартна модель Chroma, ONNX, 384 виміри). Типу задачі не має."""

    def __init__(self, cache_dir: str | None = None):
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        cache = cache_dir or os.getenv("KB_MODEL_CACHE")
        if cache:                             # модель кешується поза репозиторієм
            ONNXMiniLM_L6_V2.DOWNLOAD_PATH = Path(cache) / "all-MiniLM-L6-v2"
        self._ef = ONNXMiniLM_L6_V2()
        self.name = "all-MiniLM-L6-v2:384"
        self.calls = 0

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        return [_normalize([float(x) for x in v]) for v in self._ef(texts)]

    def embed_query(self, text: str) -> list[float]:
        self.calls += 1
        return _normalize([float(x) for x in self._ef([text])[0]])


class HashEmbedder:
    """Детерміновані «ембединги» з триграм символів. Лише для тестів:
    відображають лексичну, а не смислову схожість."""

    def __init__(self, dim: int = 512):
        self.dim = dim
        self.name = f"hash-trigram:{dim}"
        self.calls = 0

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            padded = f"#{word}#"
            for i in range(len(padded) - 2):
                digest = hashlib.md5(padded[i:i + 3].encode()).digest()
                vector[int.from_bytes(digest[:4], "little") % self.dim] += 1.0
        return _normalize(vector)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        self.calls += 1
        return self._vector(text)


def make_embedder(model: str, dim: int = 768):
    """Фабрика провайдера за назвою моделі з EMBED_MODEL."""
    if model.lower().startswith("all-minilm"):
        return LocalMiniLMEmbedder()
    if model.startswith("hash"):
        return HashEmbedder()
    return GeminiEmbedder(model, dim)
