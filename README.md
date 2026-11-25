# Genealogy

Project layout:

- `app/` - local UIs: Flask editor, Streamlit viewer, templates, static assets, components
- `data/` - canonical data: `genealogy.json`, media, backups
- `sources/` - raw input files to import, such as GEDCOM exports
- `outputs/` - generated export files: CSV, GEDCOM, reports
- `docs/` - documentation (data model)
- `_site/` - generated read-only static site (not committed; see below)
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
- Local preview: `python3 scripts/genealogy_builder.py site`, then
  `python3 scripts/serve_docs.py` and open `http://127.0.0.1:8000`
  (not `file://`).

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
