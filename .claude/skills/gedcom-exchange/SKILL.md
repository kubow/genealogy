---
name: gedcom-exchange
description: Exchange family data with other genealogy programs through GEDCOM - export genealogy.json or lovecky.json to a .ged file for MyHeritage, Family Tree Builder or Gramps, import or compare a MyHeritage GEDCOM, and explain what each side can and cannot hold. Use when the user mentions GEDCOM, a .ged file, MyHeritage, Family Tree Builder or Gramps, or wants to give the tree to a relative.
---

# GEDCOM exchange

**The JSON is the original.** Never import our own export back: people would be duplicated.
We write GEDCOM 5.5.1, the version MyHeritage itself exports. GEDCOM 7 is not supported here.

## Export

```sh
python3 scripts/gedcom_export.py --file data/lovecky.json --out outputs/lovecky.ged [--hide-living]
python3 scripts/check_gedcom.py
```

Both families in one file, within the 250 people of the MyHeritage Basic plan:

```sh
python3 scripts/gedcom_export.py --add data/lovecky.json --max-people 245 --out outputs/combined.ged
```

The second database's ids get the prefix `L`; its nearest relatives are taken first.

`genealogy_builder.py build` also writes `outputs/vajda.ged` from `genealogy.json`, with living people included.

Ask first who will get the file. For anyone but the user, or an online service, suggest `--hide-living`:
possibly living people become "Living person" and sources that name them are left out. "Possibly living"
means no known death and born within 100 years, or no clue about the birth. Free-text notes on other
people are kept and may name living relatives. The command lists records that still contain a full name;
read those and the notes of their parents, because first names and dates are not detected.

| Our JSON | In GEDCOM |
|---|---|
| `name`, `birth_surname`, `married_surname` | `NAME` with `GIVN` and `SURN`, `_MARNM` for the married name; an uncertain surname is cleaned and kept as read in a note |
| `aliases`, `confidence` below confirmed, `notes` | `NOTE` |
| dates as text | `ABT`, `BEF`, `AFT`, `BET … AND …`; the original wording in a note |
| date marked "(baptism)" | `CHR` with the date, and `BIRT` as "about" |
| facts | `OCCU`, `RESI`, `RELI`, `PROP`, `BURI`, otherwise `EVEN` with `TYPE` and the text in a note (Family Tree Builder silently drops `FACT`) |
| sources | `SOUR` with the scan link; `reliability` as `QUAY` |
| one known parent | a family with one parent |
| ids | `REFN`, to find the person again |

Not exported: images (links to scans are), research tasks, sources used by nobody, and the "marriage"
the import creates for every couple when it has neither date nor place.

## MyHeritage and Gramps

Found out by the authors of `sarsonj/rodokmen-skill`; not tried with our files yet:
- Uploading a `.ged` on the MyHeritage website **creates a new, separate tree**. It cannot merge.
- Merging works only in the free desktop program Family Tree Builder: back up, File → Import GEDCOM →
  Merge into project, join the duplicates by hand, then Sync. Export a fresh GEDCOM from it first.
- The website never loads images from GEDCOM, and does not show addresses of events. We keep house
  numbers in the place, as MyHeritage does.
- Family Tree Builder needs UTF-8 with BOM and CRLF line ends, which our export has.

Details, including images: the export section of `reference/data.md` upstream (see `archive-session`
for how to get it). Its `ged_export.py` reads another data format, so it cannot be used on our files.

On the user's Linux machine Family Tree Builder 8 runs in Wine: `~/.local/bin/family-tree-builder`, also a
desktop icon. Our files are under `Z:\` there. Logs: `AppData/Roaming/MyHeritage/Logs/publishing.log` in the Wine user folder.

**Never sync an old project copy.** On 28 Dec 2026 a 2018 copy was synced: MyHeritage sent only the recent
changes, and the publish that followed replaced the online tree of 89 people by 50. Before any publish:
export a GEDCOM from the website, compare the number of people in the program and online, and look for
"binlog failure" in the project's `Sync/synclog.xml`. `comm.log` alone does not show uploads.

Try a new kind of transfer with a separate test project first, and compare a few people afterwards.

## Import from MyHeritage

1. Put the file in `sources/`.
2. `python3 scripts/genealogy_builder.py sync-report --file sources/<file>.ged`, then go through
   `outputs/sync-report.md` with the user.
3. `python3 scripts/genealogy_builder.py import-gedcom --file sources/<file>.ged --mode merge`
   (it first saves a copy in `data/backups/`).
4. `python3 scripts/genealogy_builder.py duplicate-report` and `python3 scripts/genealogy_guardrails.py check`.

- It always writes to `data/genealogy.json`; it cannot target `lovecky.json`.
- Only "auto_match" people are merged. **"review" people are added as new**, so expect duplicates: a trial
  import of the file from March 2026 into the current data added 37 people.
- A merge only fills empty fields. `--mode replace` discards the current database.
- Read: names, married name, sex, birth, death (also without a date), parents, marriages of families.
- Not read: occupations, residences, burials, censuses, notes, source citations, and marriages that
  MyHeritage stores on the person (`EVEN` with `TYPE MARR`). Look for these in the file by hand.
- An online tree is a lead, not evidence. Records outrank it.

## Other tools

For questions about a foreign `.ged` file (search, relatives, single edits) there is the plugin
`vaelen/gedcom-skills` (MIT, needs `uv`). It does not know our JSON. Install it only if the user wants it.
Full grammar check: the online validator https://ged-inline.org. It uploads the file, so only with the
user's consent and a file made with `--hide-living`.
