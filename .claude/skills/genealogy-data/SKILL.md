---
name: genealogy-data
description: Work with this project's genealogy JSON and its error checking - structure, duplicate search, guardrails and the other checks. Use when editing or explaining genealogy.json or lovecky.json, looking for duplicates or mistakes, or when a check fails. For .ged files, MyHeritage or Gramps use gedcom-exchange.
---

# Genealogy data

Structure and allowed values: `docs/data-model.md`. Adding a finding: the `record-finding` skill.

GEDCOM files, MyHeritage and Gramps: the `gedcom-exchange` skill.

## Tools that catch mistakes

| Command | Finds |
|---|---|
| `python3 scripts/genealogy_guardrails.py check [--file …]` | duplicate ids, unknown parents or event sources, invalid status values, parent of the wrong sex, duplicate marriages, isolated people, ancestry loops; facts pointing to a missing source, unreadable dates, death before birth, missing crop files, unknown field names and event types |
| `python3 scripts/check_gedcom.py` | GEDCOM export or import losing or breaking data |
| `python3 scripts/check_guardrails.py` | the guardrails themselves no longer catching a mistake |
| `python3 scripts/genealogy_builder.py duplicate-report` | people probably entered twice (`genealogy.json`) |
| `python3 scripts/genealogy_builder.py sync-report --file …` | how a GEDCOM file matches our people |
| `python3 scripts/check_static_api.py` | the published site answering differently from Flask (needs Flask) |
| `node scripts/check_frontend_navigation.js`, `check_tree_layout.js`, `check_frontend_runtime.js`; `python3 scripts/check_frontend_assets.py` | broken navigation, layout or assets (the last needs a built `_site/` and Flask) |

After a data edit run `guardrails check`. After changing `app/` or the builder run the others too; they
also run in the GitHub workflow. `guardrails check` does **not** run there, so run it locally. If Flask
is missing, use the Python in the project's virtual environment.

**`check` does not notice** a child older than its parent, a date that differs between a person and the
matching event, or a wrong reading. "Validation issues: 0" means the data is consistent, not that it is true.
A new field or event type must first be added to the lists at the top of `genealogy_guardrails.py` and to
`docs/data-model.md`.

**`guardrails fix` is not a routine step.** It rewrites the whole file and adds empty fields to every
record, about 2,100 diff lines in `genealogy.json`. "Normalization changes" in the `check` output is
only information. Run `fix` only when the user wants that change on its own.

Always save through `save_db()` from `scripts/genealogy_builder.py`. A tenfold larger diff than
expected means something rewrote the file; stop and find out what.
