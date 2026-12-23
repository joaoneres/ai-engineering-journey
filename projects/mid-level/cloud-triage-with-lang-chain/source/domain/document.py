import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from domain.values import DocType

# A section bigger than this is split by paragraph.
MAX_CHUNK_CHARS = 1500
# OpenAI accepts at most 2048 inputs per embedding request.
MAX_EMBEDDING_BATCH = 2048
# How many chunks go into the answer prompt.
SEARCH_LIMIT = 4
# Chunks less similar than this are not used as context.
MIN_SIMILARITY = 0.25


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class Document:
    doc_type: DocType
    title: str
    version: int
    content: str
    created_at: datetime
    id: UUID = field(default_factory=uuid4)

    @property
    def content_sha256(self) -> str:
        return sha256(self.content)


@dataclass
class Chunk:
    document_id: UUID
    position: int
    content: str
    embedding: list[float] | None = None
    embedding_model: str | None = None
    id: UUID = field(default_factory=uuid4)


@dataclass(frozen=True)
class FoundChunk:
    chunk_id: UUID
    doc_type: DocType
    title: str
    content: str
    similarity: float


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]
    parts: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        candidate = f"{current}\n\n{paragraph}" if current else paragraph
        if len(candidate) > MAX_CHUNK_CHARS and current:
            parts.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


def chunk_markdown(title: str, body: str) -> list[str]:
    """One chunk per `## ` section, with the document title in front.

    The title keeps a chunk meaningful when it is read alone.
    """
    sections: list[str] = []
    current: list[str] = []
    for line in body.splitlines():
        if line.startswith("## ") and current:
            sections.append("\n".join(current).strip())
            current = []
        current.append(line)
    if current:
        sections.append("\n".join(current).strip())
    chunks: list[str] = []
    for section in sections:
        # The text before the first `## ` (title and notes) is not a rule.
        if not section or section.startswith("# "):
            continue
        for part in _split_long(section):
            chunks.append(f"{title}\n{part}")
    return chunks


def batches(items: list[str], size: int = MAX_EMBEDDING_BATCH) -> list[list[str]]:
    return [items[start : start + size] for start in range(0, len(items), size)]
