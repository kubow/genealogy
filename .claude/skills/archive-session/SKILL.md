---
name: archive-session
description: Read parish registers and other scans together with the user in a visible browser, at MZA Brno (Acta Publica), ZA Opava (digi.archives.cz) and other Czech archive portals. The agent prepares a list and opens the browser; the user verifies, pages and zooms on the agent's instructions; the agent reads pictures of the open tab. Use when the user wants to find a birth, marriage or death entry, continue on MZA or Opava, open a scan, look for an ancestor in the archive, decide what to look up next, or says "scan N is open".
---

# Archive session

The agent prepares, opens the window, gives instructions and reads. The user does everything
inside the archive. The method is the same at every portal.

## 1. Get the current portal rules

Portals change their rules often, so read the relevant section fresh at the start of a session.
Take the first source that works:

1. The installed plugin skill `rodokmen` (from `sarsonj/rodokmen-skill`), if it is in the skill list.
2. The latest version on GitHub:
   ```sh
   U=https://raw.githubusercontent.com/sarsonj/rodokmen-skill/main/skills/rodokmen
   curl -sSf $U/reference/portaly.md | awk '/^## /{p=0} /^## (MZA Brno|ZA Opava)/{p=1} p'
   ```
   `reference/matriky.md` there explains old handwriting, Latin and German terms and access periods;
   `reference/metodika.md` covers deciding whether two records are the same person, and dead ends.
3. Backup, if that repository is unavailable or lacks the portal: `zbysekvoda/rodokmen-plus`, same
   file names under `main/skills/rodokmen-plus/reference/`. Its browser guide is
   `main/skills/matriky-v-prohlizeci/SKILL.md`.

These are Czech reference texts. Use them for portals, handwriting and method only. Their project
format (`osoby.py`, `zaznamy.json`) is not ours; save findings with the `record-finding` skill.
Where they describe the agent navigating or zooming, the division of work below applies instead.
Where they are stricter about load on an archive, follow them.

## 2. Prepare the list, then wait for the user

Read `docs/next-session.md`, the newest entries of `data/research_log.json` (`open_questions`,
`negative_searches`, `method_notes`) and the crops already in `data/media/`. Older open questions may
be answered by later entries, so check before listing one. Then propose:

| # | Question | Book and scan | What would answer it | Why now |
|---|---|---|---|---|

- Put the most valuable scan first: the portal may stop working at any moment.
- Prefer a name index to paging, and a death or marriage entry to an unindexed baptism search.
- Say whether a scan number is known or estimated.
- Put long searches without an index in a separate "not today" group.

The user drops, adds and reorders. Open nothing in an archive before they agree. Save the agreed list
to `docs/next-session.md`.

## 3. Open the window

```sh
node scripts/archive_browser.js open "<address of the first book or scan>"
```

This opens a visible Chromium window with its own profile. Tell the user it is open and what to do,
for example:

> The window is open on book 7883. Please:
> 1. finish the verification if one appears,
> 2. choose scan 3,
> 3. zoom in on the lower left quarter of the page,
> 4. write "open" here.

Give one step group at a time, always with the scan number, where to look on the page, the names and
spellings to look for, and what to do if the entry is not there.

The user may prefer their own browser. Then they send screenshots, and the rest stays the same.

## 4. Read

When the user says it is open:

```sh
node scripts/archive_browser.js shot mza.cz <scratchpad>/s003.png     # or: shot archives.cz …
```

1. Look at the picture. Check book, scan or page number, place and year before reading names. If they
   are not what you expected, say so first.
2. Enlarge parts of the saved picture locally. This costs the archive nothing:
   `magick s003.png -crop 420x240+500+225 +repage -filter Lanczos -resize 400% part.png`
3. If it is still not legible, ask the user to zoom on one named small area.
4. Report the reading, mark uncertain letters "(?)", and say what it means for the question.
5. Name the next scan. Work out how page numbers relate to scan numbers from pages already seen.

Never page, click, zoom, reload, fetch images or solve a verification yourself, and never write a
script that does. `archive_browser.js` has no such commands on purpose. If the user explicitly asks
you to do one step in the window, do that single step only.

## 5. When the portal struggles

Availability changes from day to day (evenings, holidays, maintenance), so there is no fixed number
of scans to count on, and a past number is not a promise. Watch the signals:

| Signal | Do |
|---|---|
| Tiles load slowly or partly | Smaller zoom areas, longer pauses, only the most important scans |
| 403, 429, 503, "too many requests", scan stays white, verification keeps spinning | Stop at that archive now, in every browser. No retry, no other network or VPN |
| 410 at MZA | An expired link: the user opens the same scan address once more |

After a stop:
1. Tell the user what happened and what was already read.
2. Record the time and signal in `method_notes` of the log entry.
3. Move the rest of the list to `docs/next-session.md`.
4. Continue offline (saved crops, data, another archive).

Next try: another day unless the portal names a time, starting with a single scan. Every page and
every zoom loads images, so keep zooms small even when everything works.

## 6. Finish

- Save each confirmed entry with the `record-finding` skill, ideally before opening the next scan.
- Log what was read, including searches that found nothing, with exact scans and years.
- Update `docs/next-session.md`, and tell the user the window can be closed.

## Portal notes

Checked in our sessions; the upstream file has the full rules.

| | ZA Opava | MZA Brno |
|---|---|---|
| Open a book | `https://digi.archives.cz/da/permalink?xid=<id>`. `vysledekDetail/…` links can show a different book | `https://www.mza.cz/actapublica/matrika/detail/<id>`; the id is not the book number |
| Open a scan | choose it in the drop-down | add `?image=<file>.jp2`; the file name ends in scan × 10 (scan 184 = `01840`) |
| Look for | the title and signature on the page | book number, and "Části matriky" for the range of each part |
| Known trouble | bot protection may refuse an automated browser. The front page says the site is not meant for automated viewing: tell the user and let them decide | one wide zoom in a large window requested 61 tiles and 22 failed with 503 (2026-12-27) |
