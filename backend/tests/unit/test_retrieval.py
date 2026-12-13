"""T013: scope filter before ranking (I8) and Hebrew-tolerant lexical ranking."""

from app.config import get_settings
from app.modules.kb.documents import Passage
from app.modules.kb.index import collect_passages
from app.modules.kb.retrieval import Scope, normalize, retrieve

COMBINED = "מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?"


def kb():
    return collect_passages(get_settings().data_dir)


def p(pid, case_id, text, collection="case"):
    return Passage(
        passage_id=pid,
        collection=collection,
        case_id=case_id,
        doc_id=pid,
        doc_name=pid,
        text=text,
        section="1",
        section_title="",
    )


def test_normalize_strips_niqqud_punctuation_and_final_letters():
    assert normalize("הוֹדָעָה, מוּקְדֶּמֶת!") == "הודעה מוקדמת"
    assert normalize("ימים") == "ימימ"


def test_hebrew_prefix_still_matches():
    passages = [p("x", "A-101", "תקופת הודעה של חודש"), p("y", "A-101", "שעות עבודה ומנוחה")]
    assert [r.passage_id for r in retrieve(passages, Scope("case", "A-101"), "ההודעה")] == ["x"]


def test_case_filter_before_ranking():
    # The other case's passage is a perfect match; it must still never appear.
    passages = [
        p("other", "B-202", "האם תקופת ההודעה המוקדמת היא 90 ימים 90 ימים 90 ימים"),
        p("mine", "A-101", "שעות עבודה"),
        p("mine2", "A-101", "תקופת ההודעה היא 30 ימים"),
    ]
    result = retrieve(passages, Scope("case", "A-101"), "האם תקופת ההודעה המוקדמת היא 90 ימים?")
    assert result and all(r.case_id == "A-101" for r in result)


def test_a101_combined_question_retrieves_the_override_group():
    ids = {r.passage_id for r in retrieve(kb(), Scope("case", "A-101"), COMBINED)}
    assert {"A-101-addendum#p1-s2", "A-101-contract#p2-s4", "A-101-draft#p2-s4"} <= ids
    assert not any(i.startswith("B-202") for i in ids)


def test_a101_question_about_90_days_never_returns_b202():
    result = retrieve(kb(), Scope("case", "A-101"), "האם תקופת ההודעה המוקדמת היא 90 ימים?")
    assert result and {r.case_id for r in result} == {"A-101"}


def test_b202_returns_its_own_contract():
    ids = [r.passage_id for r in retrieve(kb(), Scope("case", "B-202"), COMBINED)]
    assert ids[0] == "B-202-contract#p1-s4"


def test_public_scope_returns_only_public_passages():
    passages = kb() + [p("pub#1", None, "הודעה מוקדמת לפיטורים", collection="public")]
    result = retrieve(passages, Scope("public"), "הודעה מוקדמת")
    assert result and {r.collection for r in result} == {"public"}


def test_case_scope_never_returns_public_passages():
    passages = kb() + [p("pub#1", None, "תקופת ההודעה המוקדמת", collection="public")]
    result = retrieve(passages, Scope("case", "A-101"), "תקופת ההודעה המוקדמת")
    assert all(r.collection == "case" for r in result)


def test_no_overlap_returns_nothing():
    assert retrieve([p("x", "A-101", "שעות עבודה")], Scope("case", "A-101"), "zzzz qqqq") == []
