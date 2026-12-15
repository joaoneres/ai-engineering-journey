"""Loads prompts and internal documents into the database.

Prompts and documents are versioned files. A file whose (name, version) is
already stored is skipped; changing the text without bumping the version is
refused, so every inference keeps pointing at the exact text it used.
Documents are chunked and embedded in batches of at most 2048 inputs.
"""

from dataclasses import dataclass, field

from application.logs import log_event
from domain.document import Chunk, Document, batches, chunk_markdown, sha256
from domain.errors import ModelCallError
from domain.events import Prompt
from domain.inference import Inference
from domain.ports import Clock, EmbeddingModel, UnitOfWorkFactory
from domain.values import DocType, InferenceStatus, InferenceStep


class VersionConflict(Exception):
    pass


@dataclass(frozen=True)
class PromptSource:
    name: str
    version: int
    content: str


@dataclass(frozen=True)
class DocumentSource:
    doc_type: DocType
    title: str
    version: int
    body: str


@dataclass
class CatalogReport:
    added: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    chunks: int = 0


class SyncPrompts:
    def __init__(self, uow: UnitOfWorkFactory) -> None:
        self._uow = uow

    async def execute(self, sources: list[PromptSource]) -> CatalogReport:
        report = CatalogReport()
        async with self._uow() as uow:
            for source in sources:
                label = f"{source.name}_v{source.version}"
                stored = await uow.prompts.get(source.name, source.version)
                if stored is None:
                    await uow.prompts.add(Prompt(source.name, source.version, source.content))
                    report.added.append(label)
                elif sha256(stored.content) != sha256(source.content):
                    raise VersionConflict(f"{label} changed: create a new version file instead")
                else:
                    report.unchanged.append(label)
        log_event("prompts_synced", added=len(report.added), unchanged=len(report.unchanged))
        return report


class IngestDocuments:
    def __init__(self, uow: UnitOfWorkFactory, embedder: EmbeddingModel, clock: Clock) -> None:
        self._uow = uow
        self._embedder = embedder
        self._clock = clock

    async def execute(self, sources: list[DocumentSource]) -> CatalogReport:
        report = CatalogReport()
        for source in sources:
            label = f"{source.doc_type.value}_v{source.version}"
            async with self._uow() as uow:
                stored = await uow.documents.get(source.doc_type, source.version)
            if stored is not None:
                if stored.content_sha256 != sha256(source.body):
                    raise VersionConflict(f"{label} changed: bump its version to reindex")
                report.unchanged.append(label)
                continue
            document = Document(source.doc_type, source.title, source.version, source.body, self._clock())
            texts = chunk_markdown(source.title, source.body)
            chunks: list[Chunk] = []
            for batch in batches(texts):
                vectors = await self._embed(batch)
                for text, vector in zip(batch, vectors, strict=True):
                    chunks.append(
                        Chunk(
                            document_id=document.id,
                            position=len(chunks),
                            content=text,
                            embedding=vector,
                            embedding_model=self._embedder.model_name,
                        )
                    )
            async with self._uow() as uow:
                await uow.documents.add(document, chunks)
            report.added.append(label)
            report.chunks += len(chunks)
        log_event("documents_ingested", added=len(report.added), unchanged=len(report.unchanged), chunks=report.chunks)
        return report

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        try:
            result = await self._embedder.embed_documents(texts)
        except ModelCallError as exc:
            log_event("embedding_failed", step=InferenceStep.EMBED_DOCUMENTS, error=exc.code)
            raise
        record = result.record
        async with self._uow() as uow:
            await uow.inferences.add(
                Inference(
                    request_id=None,
                    step=InferenceStep.EMBED_DOCUMENTS,
                    attempt=1,
                    model=record.model,
                    status=InferenceStatus.SUCCEEDED,
                    created_at=self._clock(),
                    response={"inputs": len(texts)},
                    input_tokens=record.input_tokens,
                    latency_ms=record.latency_ms,
                )
            )
        return result.output
