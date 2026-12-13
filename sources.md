# Public sources (FR-011)

The public-sources knowledge base (`data/kb/public/`) holds short passages copied once from two
public, reliable sources. It is stored separately from the case documents and is never searched
for a case question (and a public question never searches case documents). Live web search is not
used.

Each file starts with a JSON block (`source_id`, `name`, `publisher`, `url`, `accessed`); each
`## heading` becomes one passage, so an answer can cite the source name, its link and the passage.

| # | Source | Publisher | Link | Accessed | File |
|---|---|---|---|---|---|
| 1 | הודעה מוקדמת לפיטורים | כל זכות (Kol Zchut) | https://www.kolzchut.org.il/he/הודעה_מוקדמת_לפיטורים | 13.12.2026 (page last updated 20.01.2026) | `data/kb/public/kolzchut-notice.md` |
| 2 | חוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס״א–2001 | ויקיטקסט (נוסח החוק) | https://he.wikisource.org/wiki/חוק_הודעה_מוקדמת_לפיטורים_ולהתפטרות | 13.12.2026 | `data/kb/public/law-advance-notice.md` |

## What was copied

**1. Kol Zchut, "הודעה מוקדמת לפיטורים"**: six short sections, copied word for word: בקצרה (first
three points), מי זכאי?, תקופת ההודעה המוקדמת (first two points), עובד במשכורת חודשית, עובד ששכרו
משולם על בסיס יומי או שעתי, and the first two points of the section on payment in lieu of notice
(חלף הודעה מוקדמת). Bullets were turned into lines and internal wiki links were reduced to their
visible text; no words were changed. Examples, rulings, editor notes and the other sections were
left out.

**2. The statute on Hebrew Wikisource**: sections 1–7 and 12, copied word for word. Wiki templates
were reduced to their visible text (sub-section markers such as "(1)" kept).

## License notes

- **Statute**: Israeli statutes are not protected by copyright (Copyright Act, 2007, section 6),
  so the text may be copied in full.
- **Kol Zchut**: the license could not be confirmed from the page itself. Only short quoted
  passages are stored, each with its link, for a non-commercial course project, and every answer
  that uses them names the source and links to it. If the license turns out not to allow this,
  delete `kolzchut-notice.md`, rebuild the index, and the rest still works.

## Retrieving the sources again

Both sites run MediaWiki, so the raw page text can be downloaded directly:

```powershell
curl.exe -L -o law.txt "https://he.wikisource.org/w/index.php?title=חוק_הודעה_מוקדמת_לפיטורים_ולהתפטרות&action=raw"
curl.exe -L -o kz.txt  "https://www.kolzchut.org.il/he/הודעה_מוקדמת_לפיטורים?action=raw"
```

Copy the sections listed above into the files under `data/kb/public/` (one `## heading` per
section, the heading as on the page), update `accessed`, then rebuild the index:

```powershell
cd backend; uv run python -m app.modules.kb.index
```
