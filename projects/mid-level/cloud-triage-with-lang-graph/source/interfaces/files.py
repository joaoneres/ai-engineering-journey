"""Reads the versioned prompt files, the internal documents and the samples."""

import json
import re
from pathlib import Path

from application.catalog import DocumentSource, PromptSource
from application.evaluate import Sample
from domain.values import DocType, SenderType

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = PROJECT_ROOT / "prompts"
DOCUMENTS_DIR = PROJECT_ROOT / "documents"
SAMPLES_FILE = PROJECT_ROOT / "samples" / "messages.json"

PROMPT_FILE = re.compile(r"^(?P<name>[a-z_]+)_v(?P<version>\d+)\.md$")


def load_prompts(directory: Path = PROMPTS_DIR) -> list[PromptSource]:
    sources = []
    for path in sorted(directory.glob("*.md")):
        match = PROMPT_FILE.match(path.name)
        if match is None:
            continue
        sources.append(PromptSource(match["name"], int(match["version"]), path.read_text(encoding="utf-8").strip()))
    return sources


def _front_matter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        raise ValueError("document must start with a --- front matter block")
    header, body = text[4:].split("\n---\n", 1)
    fields = {}
    for line in header.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields, body.strip()


def load_documents(directory: Path = DOCUMENTS_DIR) -> list[DocumentSource]:
    sources = []
    for path in sorted(directory.glob("*.md")):
        fields, body = _front_matter(path.read_text(encoding="utf-8"))
        sources.append(
            DocumentSource(
                doc_type=DocType(fields["doc_type"]),
                title=fields["title"],
                version=int(fields["version"]),
                body=body,
            )
        )
    return sources


def load_samples(path: Path = SAMPLES_FILE) -> list[Sample]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        Sample(
            id=item["id"],
            sender_type=SenderType(item["sender_type"]),
            message=item["message"],
            expected_request_type=item["expected"]["request_type"],
            expected={key: value for key, value in item["expected"].items() if key != "request_type"},
        )
        for item in data
    ]
