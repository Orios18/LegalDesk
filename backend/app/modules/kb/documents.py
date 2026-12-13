"""Parse knowledge-base Markdown files into passages (data-model.md: Case document, Public source,
Passage; research R5).

File format: a JSON front-matter block between the first two ``---`` lines, then Markdown.
Case documents mark pages with ``<!-- page: N -->`` and sections with ``## סעיף N: title``.
Public sources use ``## heading`` sections and no pages. Other HTML comments are notes for
humans and never become passage text.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

Collection = Literal["case", "public"]
Standing = Literal["governing", "superseded", "not_binding"]

DOC_TYPES = {"contract", "addendum", "draft"}
SIGNATURE_STATUSES = {"signed", "unsigned"}
CASE_ID_RE = re.compile(r"^[A-Z]-\d{3}$")

_PAGE_RE = re.compile(r"^<!--\s*page:\s*(\d+)\s*-->\s*$")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_CASE_SECTION_RE = re.compile(r"^##\s+סעיף\s+([^:\s]+)\s*:\s*(.*?)\s*$")
_PUBLIC_SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")


class DocumentError(ValueError):
    """A knowledge-base file is malformed."""


@dataclass(frozen=True)
class Passage:
    passage_id: str
    collection: Collection
    case_id: str | None
    doc_id: str
    doc_name: str
    text: str
    section: str | None = None
    section_title: str | None = None
    page: int | None = None
    doc_type: str | None = None
    version: str | None = None
    signature_status: str | None = None
    url: str | None = None
    publisher: str | None = None
    accessed: str | None = None
    standing: Standing | None = None
    superseded_by: str | None = None
    # Passages in the same case linked by an override (both directions), so that retrieval can
    # show the governing clause next to the clause it replaces (research R4).
    related: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["related"] = list(self.related)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Passage:
        return cls(**{**data, "related": tuple(data.get("related") or ())})


@dataclass(frozen=True)
class CaseDocument:
    path: Path
    meta: dict[str, Any]
    passages: list[Passage]

    @property
    def doc_id(self) -> str:
        return str(self.meta["doc_id"])

    @property
    def signed(self) -> bool:
        return self.meta["signature_status"] == "signed"


def split_front_matter(raw: str, path: Path) -> tuple[dict[str, Any], str]:
    lines = raw.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        raise DocumentError(f"{path.name}: missing front matter (first line must be ---)")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise DocumentError(f"{path.name}: front matter is not closed with ---") from None
    try:
        meta = json.loads("\n".join(lines[1:end]))
    except json.JSONDecodeError as exc:
        raise DocumentError(f"{path.name}: front matter is not valid JSON: {exc}") from None
    if not isinstance(meta, dict):
        raise DocumentError(f"{path.name}: front matter must be a JSON object")
    return meta, "\n".join(lines[end + 1 :])


def _require(meta: dict[str, Any], keys: list[str], path: Path) -> None:
    missing = [k for k in keys if k not in meta]
    if missing:
        raise DocumentError(f"{path.name}: front matter is missing {missing}")


def _clean(lines: list[str]) -> str:
    text = _COMMENT_RE.sub("", "\n".join(lines))
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def parse_case_document(path: Path) -> CaseDocument:
    meta, body = split_front_matter(path.read_text(encoding="utf-8"), path)
    _require(
        meta,
        ["case_id", "doc_id", "name", "type", "version", "signature_status", "overrides"],
        path,
    )
    case_id = str(meta["case_id"])
    if not CASE_ID_RE.match(case_id):
        raise DocumentError(f"{path.name}: bad case_id {case_id!r}")
    if path.parent.name != case_id:
        raise DocumentError(
            f"{path.name}: case_id {case_id} does not match folder {path.parent.name}"
        )
    if meta["type"] not in DOC_TYPES:
        raise DocumentError(f"{path.name}: type must be one of {sorted(DOC_TYPES)}")
    if meta["signature_status"] not in SIGNATURE_STATUSES:
        raise DocumentError(
            f"{path.name}: signature_status must be one of {sorted(SIGNATURE_STATUSES)}"
        )
    if not isinstance(meta["overrides"], list) or not all(
        isinstance(o, dict) and "doc_id" in o and "section" in o for o in meta["overrides"]
    ):
        raise DocumentError(f"{path.name}: overrides must be a list of {{doc_id, section}}")

    passages: list[Passage] = []
    page: int | None = None
    current: tuple[str, str, int] | None = None  # (section, title, page)
    buffer: list[str] = []

    def flush() -> None:
        if current is None:
            return
        section, title, on_page = current
        text = _clean(buffer)
        if not text:
            raise DocumentError(f"{path.name}: section {section} is empty")
        passages.append(
            Passage(
                passage_id=f"{meta['doc_id']}#p{on_page}-s{section}",
                collection="case",
                case_id=case_id,
                doc_id=str(meta["doc_id"]),
                doc_name=str(meta["name"]),
                doc_type=str(meta["type"]),
                version=str(meta["version"]),
                signature_status=str(meta["signature_status"]),
                page=on_page,
                section=section,
                section_title=title,
                text=text,
            )
        )

    for line in body.splitlines():
        page_match = _PAGE_RE.match(line.strip())
        if page_match:
            flush()
            current, buffer = None, []
            page = int(page_match.group(1))
            continue
        section_match = _CASE_SECTION_RE.match(line.strip())
        if section_match:
            flush()
            if page is None:
                raise DocumentError(f"{path.name}: section before the first page marker")
            current, buffer = (section_match.group(1), section_match.group(2), page), []
            continue
        if current is not None:
            buffer.append(line)
    flush()

    if not passages:
        raise DocumentError(f"{path.name}: no sections found")
    ids = [p.passage_id for p in passages]
    if len(ids) != len(set(ids)):
        raise DocumentError(f"{path.name}: duplicate section on the same page")
    return CaseDocument(path=path, meta=meta, passages=passages)


def parse_public_source(path: Path) -> list[Passage]:
    meta, body = split_front_matter(path.read_text(encoding="utf-8"), path)
    _require(meta, ["source_id", "name", "publisher", "url", "accessed"], path)
    passages: list[Passage] = []
    title: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if title is None:
            return
        text = _clean(buffer)
        if text:
            passages.append(
                Passage(
                    passage_id=f"{meta['source_id']}#{len(passages) + 1}",
                    collection="public",
                    case_id=None,
                    doc_id=str(meta["source_id"]),
                    doc_name=str(meta["name"]),
                    section_title=title,
                    url=str(meta["url"]),
                    publisher=str(meta["publisher"]),
                    accessed=str(meta["accessed"]),
                    text=text,
                )
            )

    for line in body.splitlines():
        match = _PUBLIC_SECTION_RE.match(line.strip())
        if match:
            flush()
            title, buffer = match.group(1), []
        elif title is not None:
            buffer.append(line)
    flush()
    if not passages:
        raise DocumentError(f"{path.name}: no sections found")
    return passages
