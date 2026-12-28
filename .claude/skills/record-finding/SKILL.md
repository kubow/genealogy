---
name: record-finding
description: Save a genealogy finding into this project - crop of the scan, source, event, people, facts and research log - with the right confidence and checks. Use after a register entry has been read, when the user confirms or corrects a person, date or relationship, supplies family information or a gravestone photo, or asks to add someone to the tree.
---

# Record a finding

Field reference: `docs/data-model.md`. Databases: `data/genealogy.json` (default, published on the web)
and `data/lovecky.json`. Search the target database for the name, place and year first; the person or
source may already exist.

## Who goes into the tree

- Add direct ancestors and their siblings, including children who died young.
- A sibling's spouse named in the record may be added, without the spouse's own family.
- An unrelated family with the same surname, or a case where the parents are unclear, stays as a source
  with a note saying why. Log it as a negative search if that saves a later repeat.

## How sure we are

| `confidence` | Meaning |
|---|---|
| `confirmed` | read directly on the scan, or stated by the family from their own knowledge |
| `probable` | name, place and time fit, but no record states it; the note says why |
| `possible` | imported, or a hypothesis |
| `open` | a research task, not a finding |

Keep "(?)" on uncertain readings. Do not guess missing words, ages or relationships.

If a record contradicts the data, show the old value, the new value and the evidence, and ask before
changing it. Then list the change under `corrections` in the log.

## Order of work

1. **Crop** the whole entry with column headings and margin notes to
   `data/media/<family>/<archive>_<book>_scan<N>_<who>_<year>.png`.
2. **Source** (`S…`): title with who, what, when, place, page and scan; `archive_url` with the permanent
   link; `local_image` as `media/<family>/…`; the transcription in `notes`.
3. **Event** (`E…`) with `source_ids`. A marriage uses `groom_id` and `bride_id`, other events `person_id`.
4. **People** (`P…`): names, dates, `father` and `mother`.
5. **Facts** on the person for occupation, residence, origin and similar, each with `source_id`.
6. **Research log**: append to `data/research_log.json` with `date`, `branch`, `summary`,
   `open_questions`, and when relevant `negative_searches`, `corrections`, `method_notes`.

Write with the project functions, never with a plain `json.dump`, so the encoding and the diff stay stable:

```python
import sys; sys.path.insert(0, ".")
from pathlib import Path
from scripts.genealogy_builder import load_db, save_db, next_id
path = Path("data/genealogy.json")
db = load_db(path)
source_id = next_id(db["sources"], "S")   # events use descriptive ids: E1904-01-26-birth-vincenc-barton
...
save_db(db, path)
```

The log is a list, not a database, so read it with `json.loads`; `save_db(entries, path)` also writes it.

## Check

```sh
python3 scripts/genealogy_guardrails.py check --file data/genealogy.json
git diff --stat
```

It must report 0 issues. It cannot tell whether a reading is right, or whether a child is older than its
parent, so check those yourself. The diff should contain only the intended lines.

Leave staging and commits to the user. Finish by reporting what was added, what was corrected and
what stays uncertain.
