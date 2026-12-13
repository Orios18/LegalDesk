"""Build and load the passage index (data-model.md Passage; plan: re-index is explicit).

Build:  uv run python -m app.modules.kb.index
Loading never rebuilds: a missing index is an error that names the build command, so changing
a meeting (or anything else outside ``data/kb``) can never trigger re-indexing.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.modules.kb.documents import Passage, parse_case_document, parse_public_source
from app.modules.kb.precedence import apply_standing

INDEX_RELATIVE = Path("index") / "kb_index.json"
BUILD_COMMAND = "uv run python -m app.modules.kb.index"


class IndexMissing(RuntimeError):
    pass


def index_path(data_dir: Path) -> Path:
    return data_dir / INDEX_RELATIVE


def _source_files(data_dir: Path) -> tuple[list[Path], list[Path]]:
    kb = data_dir / "kb"
    return sorted((kb / "cases").glob("*/*.md")), sorted((kb / "public").glob("*.md"))


def collect_passages(data_dir: Path) -> list[Passage]:
    case_files, public_files = _source_files(data_dir)
    documents = [parse_case_document(p) for p in case_files]
    doc_ids = [d.doc_id for d in documents]
    if len(doc_ids) != len(set(doc_ids)):
        raise ValueError("duplicate doc_id in data/kb/cases")
    passages = apply_standing(documents)
    for path in public_files:
        passages.extend(parse_public_source(path))
    ids = [p.passage_id for p in passages]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate passage_id in the knowledge base")
    return passages


def _content_hash(data_dir: Path) -> str:
    digest = hashlib.sha256()
    case_files, public_files = _source_files(data_dir)
    for path in case_files + public_files:
        digest.update(path.relative_to(data_dir).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def build(data_dir: Path) -> Path:
    passages = collect_passages(data_dir)
    target = index_path(data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source_hash": _content_hash(data_dir),
        "passages": [p.to_dict() for p in passages],
    }
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(target)
    _cache.clear()
    return target


_cache: dict[tuple[str, float], list[Passage]] = {}


def load(data_dir: Path) -> list[Passage]:
    target = index_path(data_dir)
    if not target.exists():
        raise IndexMissing(f"knowledge-base index not found at {target}; run: {BUILD_COMMAND}")
    key = (str(target), target.stat().st_mtime)
    if key not in _cache:
        payload = json.loads(target.read_text(encoding="utf-8"))
        _cache.clear()
        _cache[key] = [Passage.from_dict(p) for p in payload["passages"]]
    return _cache[key]


def main() -> None:
    from app.config import get_settings

    data_dir = get_settings().data_dir
    target = build(data_dir)
    passages = load(data_dir)
    cases = sum(1 for p in passages if p.collection == "case")
    print(
        f"indexed {len(passages)} passages (case: {cases}, public: {len(passages) - cases}) "
        f"-> {target}"
    )


if __name__ == "__main__":
    sys.exit(main())
