"""Simulated embedding model for local runs without an OpenAI key.

Only allowed with ENVIRONMENT=local and MODEL_MODE=fake. Builds a 1536-number
vector from the words of the text (bag of words with hashing), so texts that
share words end up close. Good enough to exercise pgvector; not semantic.
"""

import hashlib
import math
import re
import unicodedata
import uuid
from collections.abc import Sequence

from pydantic_ai.embeddings import EmbeddingModel, EmbeddingResult, EmbeddingSettings
from pydantic_ai.usage import RequestUsage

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


class FakeEmbeddingModel(EmbeddingModel):
    def __init__(self, dimensions: int = 1536) -> None:
        super().__init__()
        self._dimensions = dimensions

    @property
    def model_name(self) -> str:
        return FAKE_EMBEDDING_MODEL_NAME

    @property
    def system(self) -> str:
        return "fake"

    async def embed(
        self, inputs: str | Sequence[str], *, input_type, settings: EmbeddingSettings | None = None  # type: ignore[no-untyped-def]
    ) -> EmbeddingResult:
        texts, _ = self.prepare_embed(inputs, settings)
        return EmbeddingResult(
            embeddings=[hashed_vector(text, self._dimensions) for text in texts],
            inputs=texts,
            input_type=input_type,
            usage=RequestUsage(input_tokens=sum(len(text) // 4 + 1 for text in texts)),
            model_name=self.model_name,
            provider_name=self.system,
            provider_response_id=str(uuid.uuid4()),
        )
