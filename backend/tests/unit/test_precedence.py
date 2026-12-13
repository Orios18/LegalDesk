"""T010: legal standing by signature and explicit override, never recency (constitution V)."""

import json
from pathlib import Path

from app.config import get_settings
from app.modules.kb.documents import parse_case_document
from app.modules.kb.index import collect_passages
from app.modules.kb.precedence import apply_standing


def by_id():
    return {p.passage_id: p for p in collect_passages(get_settings().data_dir)}


def test_signed_addendum_governs_and_supersedes_contract_section_4():
    p = by_id()
    assert p["A-101-addendum#p1-s2"].standing == "governing"
    assert p["A-101-contract#p2-s4"].standing == "superseded"
    assert p["A-101-contract#p2-s4"].superseded_by == "A-101-addendum#p1-s2"


def test_unsigned_draft_is_never_binding_even_though_it_claims_to_override():
    p = by_id()
    assert {x.standing for x in p.values() if x.doc_id == "A-101-draft"} == {"not_binding"}
    # The draft's "override" of section 4 is ignored: section 4 is superseded by the addendum.
    assert p["A-101-contract#p2-s4"].superseded_by == "A-101-addendum#p1-s2"


def test_other_contract_sections_stay_governing():
    p = by_id()
    assert p["A-101-contract#p2-s5"].standing == "governing"
    assert p["B-202-contract#p1-s4"].standing == "governing"


def test_override_group_is_linked_both_ways():
    p = by_id()
    group = {"A-101-contract#p2-s4", "A-101-addendum#p1-s2", "A-101-draft#p2-s4"}
    for pid in group:
        assert set(p[pid].related) == group - {pid}


def _doc(folder: Path, name: str, meta: dict, body: str):
    path = folder / name
    path.write_text("---\n" + json.dumps(meta, ensure_ascii=False) + "\n---\n" + body, "utf-8")
    return parse_case_document(path)


def test_newer_unsigned_draft_never_governs_and_dates_are_ignored(tmp_path):
    folder = tmp_path / "C-303"
    folder.mkdir()
    base = {"case_id": "C-303", "type": "contract", "version": "1", "overrides": []}
    old_signed = _doc(
        folder,
        "a.md",
        {
            **base,
            "doc_id": "old",
            "name": "ישן",
            "signature_status": "signed",
            "effective_date": "2001-01-01",
        },
        "<!-- page: 1 -->\n## סעיף 4: הודעה\n10 ימים\n",
    )
    new_draft = _doc(
        folder,
        "b.md",
        {
            **base,
            "doc_id": "new",
            "name": "חדש",
            "type": "draft",
            "signature_status": "unsigned",
            "effective_date": "2099-01-01",
            "overrides": [{"doc_id": "old", "section": "4"}],
        },
        "<!-- page: 1 -->\n## סעיף 4: הודעה\n99 ימים\n",
    )
    result = {p.passage_id: p for p in apply_standing([old_signed, new_draft])}
    assert result["old#p1-s4"].standing == "governing"
    assert result["new#p1-s4"].standing == "not_binding"
