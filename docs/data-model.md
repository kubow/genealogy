# Data Model

A family database is a JSON file in `data/` with three lists: `people`, `events` and `sources`.
Save it with `save_db()` from `scripts/genealogy_builder.py`. A field may be missing or empty; both mean
"not known".

```
person ──father/mother──> person
person <──person_id / groom_id / bride_id── event ──source_ids──> source ──local_image──> data/media/…
person.facts[] ──source_id──> source
```

## People

| Field | Content |
|---|---|
| `id` | `P0001`…, never changed or reused |
| `name` | given name; imported records may contain the full name |
| `birth_surname`, `married_surname` | family of origin; surname after marriage |
| `display_name` | label for the UI, only when the fields above cannot express it |
| `aliases` | other spellings and name variants |
| `sex` | `M`, `F`, `U` |
| `birth_date`, `death_date` | `YYYY-MM-DD` or `YYYY`; otherwise text with the reason, e.g. `c. 1862 (est., age 22 in Nov 1884)`, `before 1838-07-31 (…)`, `1805-04-15 (baptism)` |
| `birth_place`, `death_place` | place, optionally with house number |
| `father`, `mother` | person ids |
| `confidence` | `confirmed`, `probable`, `possible`, `open` |
| `provenance` | `primary` (records), `myheritage` (import), `manual` (family or typed in) |
| `review_status` | `imported`, `reviewed`, `trusted` |
| `notes` | reasoning, contradictions, alternative readings |
| `facts` | list, see below |

### Facts

What a record says about a person beyond the basic dates. Fields: `type`, `value` (a short sentence),
`date`, `place`, `source_id`, `evidence` (which record, readable without looking up the source).

Types in use: `occupation`, `residence`, `family`, `origin`, `birth`, `marriage`, `death`, `burial`,
`property`, `marriage contract`, `signature`, `religion`, `alive` (known to be living at that date).

## Events

| Field | Content |
|---|---|
| `id` | `E<date>-<type>-<who>`, e.g. `E1839-11-06-marriage-frantisek-turecek-anna-barvirova` |
| `event_type` | `Birth`, `Birth/Baptism`, `Marriage`, `Death`, `ResearchTask` (a search still to be done) |
| `date`, `place`, `confidence`, `provenance`, `notes` | as for people |
| `person_id` | the person, except for marriages |
| `groom_id`, `bride_id` | marriages |
| `source_ids` | list of source ids |

## Sources

| Field | Content |
|---|---|
| `id` | `S0001`… |
| `title` | who, what, when, place, page and scan |
| `type` | e.g. `Parish birth/baptism register`, `Parish marriage index`, `Land register (pozemková kniha)`, `Gravestone photo`, `Family knowledge`, `GEDCOM import` |
| `parish`, `date` | parish and date of the entry |
| `archive_url`, `image_url` | permanent link to the book or scan |
| `local_image` | crop, as a path inside `data/` such as `media/vajda/…` |
| `reliability` | `high`, `medium-high`, `medium`, `low`, `unverified` |
| `priority` | `primary` or `secondary` |
| `notes` | transcription and reading notes |

## Research log

`data/research_log.json` is a list of entries: `date`, `branch`, `summary`, `open_questions`, and where
needed `negative_searches`, `corrections`, `method_notes`. Entries are only added, so an old open
question may already be answered by a later entry.

## Checking

`scripts/genealogy_guardrails.py check` validates ids, links (also from facts), status values, field
names, event types, dates, death before birth, and that `local_image` files exist.

Readable dates, each optionally followed by an explanation in brackets: `1756`, `1756-07`, `1756-07-12`,
`12 Jul 1756`, `Nov 1798`, `1830s`; `c. 1775` or `cca 1775`; `before …`, `after …`, `between … and …`;
year ranges `1775–1785`; alternatives `1755 / 1760`; and `young` for a child who died at an unknown date.
