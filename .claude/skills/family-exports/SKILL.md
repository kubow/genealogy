---
name: family-exports
description: Produce printable and shareable outputs from the family databases - Czech life-story cards (medailonky) as PDF in colour or for black-and-white printers, fan charts (vějíř předků) in HTML, SVG and PDF at A2/A3, CSV exports, and the static website. Use when the user asks to export, print, regenerate or update a PDF, chart, tree poster or the site, or after data shown in those outputs has changed.
---

# Family exports

Everything goes to `outputs/`, which Git ignores. Files there may carry manual touches, so compare
before overwriting and keep the old copy in the scratchpad.

| Output | Command |
|---|---|
| Life cards, colour | `python3 scripts/life_cards.py` → `outputs/lovecky_medailonky.pdf` |
| Life cards, black and white | `python3 scripts/life_cards.py --bw` → `outputs/lovecky_medailonky_cb.pdf` |
| Fan chart, HTML + A2 and A3 | `python3 scripts/fan_chart.py data/lovecky.json <person id> outputs/fan_<name>.html --generations 8 --print` |
| GEDCOM for MyHeritage or Gramps | see the `gedcom-exchange` skill |
| CSV, GEDCOM, overview and site | `python3 scripts/genealogy_builder.py build` (`genealogy.json` only) |
| Site only | `python3 scripts/genealogy_builder.py site` → `_site/`; preview with `python3 scripts/serve_docs.py` |

Needed: a Chromium build (`--browser PATH`, or Playwright's), Pillow for the cards, `rsvg-convert` and
the Noto Serif font for the fan sheets.

## Life cards

- Written for the Lovecký family. The stories are Czech texts in `scripts/life_cards_cs.py` (`BIOS`,
  `DATES`, `NAMES`); names, relations, dates and sources come from the database.
- **When data changes, update the matching story too**, otherwise text and data disagree.
- Another family needs its own `ROOTS`, `LINES`, `BW_LINES`, `PORTRAITS`, titles and stories. Agree on
  that with the user first; it is mostly writing work.
- Stories say only what the records support. Uncertain readings keep a question mark, and links that
  are only probable stay marked as unproven.
- The black-and-white edition shows family lines by letter and edge pattern, without tints or grey text.

## Fan charts

- Generations used so far: 8 for `P0247` (Alena Kozumplíková) and `P0248` (Veronika Jandásková), 6 for
  `P0092` (Alena Lovecká Sládková).
- The A3 sheet of `P0092` has a manual line break: "Drahomíra Sládková" / "(Svobodová)". Regenerating
  removes it; restore it in the SVG and convert again with `rsvg-convert -f pdf`.

## Before handing over

1. Run `python3 scripts/genealogy_guardrails.py check --file <database>` first.
2. Check the page count and size with `pdfinfo`.
3. Render pages with `pdftoppm -r 80 -png` and look at them: overflowing text, a nearly empty last page,
   cut names, portraits too dark in black and white.
4. Regenerate every output that shows the changed data, and tell the user which files changed.

Printed files may include living relatives. The website publishes only `genealogy.json`; adding another
database to `STATIC_DATA_FILES` makes it public, so that is the user's decision.
