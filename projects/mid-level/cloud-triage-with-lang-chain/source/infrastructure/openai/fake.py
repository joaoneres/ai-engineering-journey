"""Simulated embeddings for local runs without an OpenAI key.

Only allowed with ENVIRONMENT=local and MODEL_MODE=fake. Builds a 1536-number
vector from the words of the text (bag of words with hashing), so texts that
share words end up close. Good enough to exercise pgvector; not semantic.
"""

import hashlib
import math
import re
import unicodedata

FAKE_EMBEDDING_MODEL_NAME = "fake-embedding"
STOPWORDS = {
    "a", "o", "as", "os", "de", "da", "do", "das", "dos", "e", "em", "no", "na", "nos", "nas", "um", "uma",
    "para", "por", "com", "que", "se", "nao", "meu", "minha", "foi", "ser", "ao", "ou", "é", "the",
}


def _words(text: str) -> list[str]:
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return [w[:6] for w in re.findall(r"[a-z0-9]+", plain) if w not in STOPWORDS and len(w) > 2]


def hashed_vector(text: str, dimensions: int) -> list[float]:
    vector = [0.0] * dimensions
    for word in _words(text):
        digest = hashlib.sha256(word.encode()).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += 1.0 if digest[4] % 2 == 0 else -1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


class FakeEmbeddingModel:
    def __init__(self, dimensions: int = 1536) -> None:
        self._dimensions = dimensions

    async def aembed_query(self, text: str) -> list[float]:
        return hashed_vector(text, self._dimensions)

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return [hashed_vector(text, self._dimensions) for text in texts]
