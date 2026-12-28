# Genealogy

Project layout:

- `app/` - local UIs: Flask editor, Streamlit viewer, templates, static assets, components
- `data/` - canonical data: `genealogy.json`, media, backups
- `sources/` - raw input files to import, such as GEDCOM exports
- `outputs/` - generated export files: CSV, GEDCOM, reports
- `docs/` - documentation (data model)
- `_site/` - generated read-only static site (not committed; see below)
- `.claude/skills/` - instructions for Claude Code: archive sessions, recording findings, data and checks, exports
- `scripts/` - maintenance and build scripts:
  `genealogy_builder.py build` = regenerate `outputs/` and the static site in `_site/`
  `genealogy_builder.py site` = regenerate only the static site in `_site/`
  `check_static_api.py` = check the static site's in-browser API matches Flask
  `genealogy_builder.py duplicate-report` = write likely duplicate person pairs for review
  `genealogy_builder.py sync-report --file sources/<file>.ged` = preview GEDCOM matches
  `genealogy_builder.py import-gedcom --file sources/<file>.ged --mode merge` = import GEDCOM
  `genealogy_builder.py wizard` = manual editing helper
  `genealogy_guardrails.py check` = validate canonical JSON structure
  `genealogy_guardrails.py fix` = normalize canonical JSON and write it back safely
  `gedcom_export.py` = GEDCOM 5.5.1 for MyHeritage or Gramps (`--file`, `--add`, `--max-people`, `--hide-living`)
  `check_gedcom.py` = test the GEDCOM export and import
  `life_cards.py` = Czech life-story cards as PDF (`--bw` for black-and-white printers)
  `fan_chart.py` = fan chart of one person as HTML (`--print` adds A2 and A3 SVG/PDF)
  `archive_browser.js` = visible browser for reading archive scans together with an agent

Main files:

- canonical database: `data/genealogy.json`
- Flask app: `python3 -m app.flask_app`
- Streamlit app: `streamlit run app/streamlit_app.py`

Both local apps list every family database (a JSON file with a `people` list)
placed directly in `data/`; other JSON such as `research_log.json` is skipped.
Choose the file from the **Data file** selector to browse it; Flask edits are saved back to
the selected file. The default `genealogy.json` remains the canonical file used
by the builder and static-site export.

Typical flow:

1. Put source GEDCOM files into `sources/`.
2. Run `sync-report`.
3. Run `import-gedcom`.
4. Run `build`.

JSON guard rails:

- `python3 scripts/genealogy_guardrails.py check`
- `python3 scripts/genealogy_guardrails.py fix`
- `python3 scripts/check_guardrails.py` = test that the guard rails still catch each kind of mistake
- JSON is stored as readable UTF-8 (`š`, not `\u0161`). Scripts that edit a database should
  write it with `save_db()` from `scripts/genealogy_builder.py`, so diffs stay small.

Read-only static site (GitHub Pages):

- It is the Flask frontend in read-only mode: `app/static/static_api.js`
  answers the read-only `/api/*` requests in the browser from the published
  JSON, so there is no server. Editing and the review queue are hidden.
- Only `data/genealogy.json` is published (`STATIC_DATA_FILES` in
  `scripts/genealogy_builder.py`), with source scans (images/PDF) it links to.
  Raw exports such as GEDCOM files are not published.
- `.github/workflows/pages.yml` checks the JS API against Flask, builds `_site/`
  and deploys it on every push to `main` that touches the app, scripts or
  canonical data. Pages must be set to Settings -> Pages -> Source: GitHub Actions.
- When you change graph or payload logic in `app/genealogy_core.py` or
  `app/flask_app.py`, mirror it in `static_api.js`; the check fails otherwise.
- Dev preview: `python3 scripts/serve_docs.py` and open `http://127.0.0.1:8000`
  (not `file://`). It builds `_site/`, then rebuilds it whenever `app/static/`,
  `app/templates/`, `scripts/genealogy_builder.py`, `data/genealogy.json` or
  `data/media/` change, and reloads the open tab after each rebuild.
  Options: `--port`, `--host`, `--no-watch` (serve an existing `_site/` as-is).
- Both at once (one command, e.g. for an IDE's single dev-server slot):
  `python3 scripts/dev.py` runs the Flask editor on `:5000` and the static preview on
  `:8000`, with output prefixed `[flask]` / `[site]`; stopping it stops both.
  Options: `--flask-port`, `--site-port`, `--host`.

Install and run:

- `python3 -m pip install -r requirements.txt`
- `python3 -m app.flask_app`
- `streamlit run app/streamlit_app.py`


## Sources

- [Archiv hlavního města Prahy](https://www.ahmp.cz/)
- [Moravský Zemský Archiv Matriky](https://www.mza.cz/actapublica/matrika/hledani)
- [Národní archiv](https://www.nacr.cz/)
- [Státní oblastní archiv v Hradci Králové](https://aron.vychodoceskearchivy.cz/)
- [Státní oblastní archiv v Litoměřicích](https://www.soalitomerice.cz/?lang=cz)
- [Státní oblastní archiv v Plzni](https://www.soaplzen.cz/)
- [Státní oblastní archiv v Praze](https://www.soapraha.cz/)
- [Státní oblastní archiv v Třeboni](https://www.ceskearchivy.cz/)
- [Zemský Archiv v Opavě](https://digi.archives.cz/da/)


[Genea - genealogie, stránky o genealogii](http://www.genea.cz/)

## Frontend rendering

Flask and the static site load Cytoscape from `app/static/vendor/` before
`app.js`; neither requires a CDN. Include the vendor files when committing
frontend changes. The static build publishes only Cytoscape core.

The **Generations** tree uses the custom family layout in `app/static/app.js`,
Cytoscape person cards, and SVG family connectors. The **Force** layout uses
Cytoscape's built-in `cose` engine. The star view uses preset positions and the
fan view uses SVG. Saved settings using the former `dagre` name migrate to
`generations` automatically.

Streamlit's separate component loads Cytoscape, Dagre, and the Dagre adapter
sequentially from `app/components/clickable_cytoscape/vendor/`.

Frontend checks (also run during Pages builds):

```sh
node scripts/check_frontend_navigation.js
node scripts/check_tree_layout.js
node scripts/check_frontend_runtime.js
python3 scripts/genealogy_builder.py site
python3 scripts/check_frontend_assets.py
```
