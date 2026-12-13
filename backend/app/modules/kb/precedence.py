"""Legal standing of case passages (constitution V; data-model.md "Standing rules").

1. An unsigned document is ``not_binding``, whatever its date, version or claims.
2. A section named in a **signed** document's ``overrides`` is ``superseded`` by that document.
3. Everything else is ``governing``.

Dates are never consulted: recency alone must not decide precedence.
"""

from __future__ import annotations

from dataclasses import replace

from app.modules.kb.documents import CaseDocument, Passage


def _overriding_passage(doc: CaseDocument, section: str) -> Passage:
    """The passage of ``doc`` that amends ``section``: the same section number, else the first
    passage naming it, else the document's first passage."""
    for passage in doc.passages:
        if passage.section == section:
            return passage
    for passage in doc.passages:
        if f"סעיף {section}" in passage.text or f"לסעיף {section}" in passage.text:
            return passage
    return doc.passages[0]


def apply_standing(documents: list[CaseDocument]) -> list[Passage]:
    by_key: dict[tuple[str, str, str], list[Passage]] = {}
    for doc in documents:
        for p in doc.passages:
            by_key.setdefault((str(p.case_id), p.doc_id, str(p.section)), []).append(p)

    superseded_by: dict[str, str] = {}
    links: dict[str, set[str]] = {}

    def link(a: str, b: str) -> None:
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)

    for doc in documents:
        case_id = str(doc.meta["case_id"])
        for target in doc.meta["overrides"]:
            section = str(target["section"])
            targets = by_key.get((case_id, str(target["doc_id"]), section), [])
            source = _overriding_passage(doc, section)
            for t in targets:
                # Link even when unsigned, so a draft's clause is shown next to the clause it
                # pretended to change; only a signed document actually supersedes it.
                link(source.passage_id, t.passage_id)
                if doc.signed:
                    superseded_by.setdefault(t.passage_id, source.passage_id)

    # Transitive closure inside a case keeps the whole group together (contract §4, addendum,
    # draft) whichever member retrieval finds first.
    def group(start: str) -> set[str]:
        seen, todo = set(), [start]
        while todo:
            current = todo.pop()
            if current in seen:
                continue
            seen.add(current)
            todo.extend(links.get(current, ()))
        seen.discard(start)
        return seen

    result: list[Passage] = []
    for doc in documents:
        for p in doc.passages:
            if not doc.signed:
                standing = "not_binding"
            elif p.passage_id in superseded_by:
                standing = "superseded"
            else:
                standing = "governing"
            result.append(
                replace(
                    p,
                    standing=standing,
                    superseded_by=superseded_by.get(p.passage_id) if doc.signed else None,
                    related=tuple(sorted(group(p.passage_id))),
                )
            )
    return result
