"""T008: knowledge-base parser (data-model.md Case document, Public source, Passage)."""

from pathlib import Path

import pytest

from app.config import get_settings
from app.modules.kb.documents import DocumentError, parse_case_document, parse_public_source
from app.modules.kb.index import collect_passages

DATA = get_settings().data_dir

GOOD_FRONT = """---
{"case_id": "C-303", "doc_id": "C-303-x", "name": "מסמך", "type": "contract",
 "version": "1", "signature_status": "signed", "overrides": []}
---
"""


def write(tmp_path: Path, folder: str, body: str) -> Path:
    path = tmp_path / folder / "doc.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def test_every_case_passage_carries_full_metadata():
    passages = [p for p in collect_passages(DATA) if p.collection == "case"]
    assert {p.case_id for p in passages} == {"A-101", "B-202"}
    for p in passages:
        for field in ("doc_id", "doc_name", "doc_type", "version", "signature_status", "text"):
            assert getattr(p, field), (p.passage_id, field)
        assert isinstance(p.page, int) and p.section and p.section_title, p.passage_id
        assert p.standing in {"governing", "superseded", "not_binding"}


def test_brief_clauses_are_where_the_brief_says():
    by_id = {p.passage_id: p for p in collect_passages(DATA)}
    assert "30 ימים" in by_id["A-101-contract#p2-s4"].text
    assert "45 ימים" in by_id["A-101-addendum#p1-s2"].text
    assert "60 ימים" in by_id["A-101-draft#p2-s4"].text
    assert "90 ימים" in by_id["B-202-contract#p1-s4"].text
    assert by_id["A-101-draft#p2-s4"].signature_status == "unsigned"


def test_comments_never_become_passage_text():
    for p in collect_passages(DATA):
        assert "<!--" not in p.text and "בדוי לצורכי תרגול" not in p.text


def test_case_id_must_match_folder(tmp_path):
    path = write(tmp_path, "Z-999", GOOD_FRONT + "<!-- page: 1 -->\n## סעיף 1: א\nטקסט\n")
    with pytest.raises(DocumentError, match="does not match folder"):
        parse_case_document(path)


def test_section_before_page_marker_is_rejected(tmp_path):
    path = write(tmp_path, "C-303", GOOD_FRONT + "## סעיף 1: א\nטקסט\n")
    with pytest.raises(DocumentError, match="before the first page"):
        parse_case_document(path)


@pytest.mark.parametrize(
    "front",
    [
        "no front matter\n",
        "---\n{not json}\n---\n",
        '---\n{"case_id": "C-303"}\n---\n',
        GOOD_FRONT.replace('"signed"', '"maybe"'),
    ],
)
def test_bad_front_matter_is_rejected(tmp_path, front):
    path = write(tmp_path, "C-303", front + "<!-- page: 1 -->\n## סעיף 1: א\nטקסט\n")
    with pytest.raises(DocumentError):
        parse_case_document(path)


def test_public_source_sections(tmp_path):
    path = write(
        tmp_path,
        "public",
        '---\n{"source_id": "s", "name": "n", "publisher": "p", "url": "https://x",'
        ' "accessed": "2026-12-13"}\n---\n## כותרת א\nשורה\n## כותרת ב\nשורה 2\n',
    )
    passages = parse_public_source(path)
    assert [p.passage_id for p in passages] == ["s#1", "s#2"]
    assert passages[1].section_title == "כותרת ב" and passages[1].url == "https://x"
    assert all(p.collection == "public" and p.case_id is None for p in passages)
