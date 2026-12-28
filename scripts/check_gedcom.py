"""Check the GEDCOM export and import on an invented family, and the export of the real databases.

Usage: python3 scripts/check_gedcom.py
Covers line syntax, level nesting, length limits, pointers and family links in both directions.
It is not a full validator of the GEDCOM 5.5.1 grammar.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.gedcom_dates import from_gedcom, to_gedcom  # noqa: E402
from scripts.gedcom_export import Exporter, combine, mentions_of_hidden, name_parts, write_gedcom  # noqa: E402
from scripts.genealogy_builder import parse_gedcom  # noqa: E402

LINE = re.compile(r"(\d) (?:(@[A-Z0-9]+@) )?([A-Z_]+)(?: (.*))?")
MONTH = "(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)"
EXACT = rf"(?:(?:\d{{1,2}} )?{MONTH} )?\d{{4}}"
DATE = re.compile(rf"(?:(?:ABT|BEF|AFT) )?{EXACT}|BET {EXACT} AND {EXACT}|FROM {EXACT} TO {EXACT}")


def check_structure(text: str) -> None:
    lines = [LINE.fullmatch(line) for line in text.splitlines()]
    assert all(lines), text.splitlines()[lines.index(None)]
    assert all(len(line) <= 255 for line in text.splitlines())
    assert lines[0][3] == "HEAD" and lines[-1][3] == "TRLR"
    level, record, defined, links = -1, "", set(), []
    for match in lines:
        assert int(match[1]) <= level + 1, match[0]
        level = int(match[1])
        if level == 0:
            record = match[2] or match[3]
            assert record not in defined, record
            defined.add(record)
        elif pointer := re.fullmatch(r"@[A-Z0-9]+@", match[4] or ""):
            links.append((record, match[3], pointer[0]))
        if match[3] == "DATE":
            assert DATE.fullmatch(match[4] or ""), match[0]
    assert all(target in defined for _, _, target in links)
    family = {(f, p) for f, tag, p in links if tag in ("HUSB", "WIFE")}, {(f, p) for f, tag, p in links if tag == "CHIL"}
    person = {(f, p) for p, tag, f in links if tag == "FAMS"}, {(f, p) for p, tag, f in links if tag == "FAMC"}
    assert family == person


DATES = {"1756": "1756", "1756-07": "JUL 1756", "1756-07-12": "12 JUL 1756", "before 12 Jul 1756": "BEF 12 JUL 1756",
         "c. 1819 (age 19 at marriage 1838)": "ABT 1819", "1862 (est., age 22 in Nov 1884)": "ABT 1862",
         "c. 1775–1785 (est.: children)": "BET 1775 AND 1785", "cca 1755 / cca 1760": "BET 1755 AND 1760",
         "between 1797 and Nov 1798 (widower)": "BET 1797 AND NOV 1798", "1870s": "BET 1870 AND 1879",
         "after 1949": "AFT 1949", "young (marked †)": "", "": ""}
for ours, gedcom in DATES.items():
    assert to_gedcom(ours) == gedcom, (ours, to_gedcom(ours))
assert to_gedcom("1848–1858", period=True) == "FROM 1848 TO 1858"
for gedcom, ours in {"ABT 1850": "c. 1850", "BEF 3 MAR 1850": "before 1850-03-03", "MAR 1850": "1850-03", "AFT 1850": "after 1850",
                     "BET 1850 AND 1855": "between 1850 and 1855", "3 MAR 1850": "1850-03-03", "(unknown)": "(unknown)"}.items():
    assert from_gedcom(gedcom) == ours, (gedcom, from_gedcom(gedcom))

assert name_parts({"name": "Maria Anna", "birth_surname": "Nováková"})[:2] == ("Maria Anna", "Nováková")
assert name_parts({"name": "Georg (Jiří)", "birth_surname": "Novák"})[:2] == ("Georg (Jiří)", "Novák")
assert name_parts({"name": "Jan Novák", "birth_surname": "Novák"})[:2] == ("Jan", "Novák")
assert name_parts({"name": "Jan Novák"})[:2] == ("Jan", "Novák")
assert name_parts({"name": "Rosina", "birth_surname": "Dozal / Doložal (Doležal?)"})[1] == "Dozal"

DB = {
    "people": [
        {"id": "P1", "name": "Jan", "birth_surname": "Novák", "sex": "M", "birth_date": "c. 1820", "death_date": "before 1890"},
        {"id": "P2", "name": "Maria Anna", "birth_surname": "Malá", "married_surname": "Nováková", "sex": "F",
         "birth_date": "1825-04-15 (baptism)", "death_date": "1890", "notes": "a@b " + "long note " * 60,
         "facts": [{"type": "occupation", "value": "worked as midwife", "date": "1850", "source_id": "S1"},
                   {"type": "origin", "value": "from Lhota", "source_id": "S1"}]},
        {"id": "P3", "name": "Josef", "birth_surname": "Novák", "sex": "M", "birth_date": "1850-01-02", "father": "P1", "mother": "P2",
         "facts": [{"type": "death", "value": "marked as deceased", "date": "", "source_id": "S1"}]},
        {"id": "P4", "name": "Eva", "birth_surname": "Tajná", "sex": "F", "birth_date": "1990-05-06", "father": "P3"},
    ],
    "events": [
        {"id": "E1", "event_type": "Marriage", "date": "1849-02-03", "place": "Lhota", "groom_id": "P1", "bride_id": "P2", "source_ids": ["S1"]},
        {"id": "E2", "event_type": "Birth", "date": "1990-05-06", "person_id": "P4", "source_ids": ["S2"]},
        {"id": "E3", "event_type": "ResearchTask", "notes": "find Eva Tajná", "source_ids": ["S2"]},
    ],
    "sources": [{"id": "S1", "title": "Register", "reliability": "high"}, {"id": "S2", "title": "Certificate of Eva Tajná"}],
}
exporter = Exporter(DB, today=dt.date(2026, 1, 1))
text = exporter.build()
check_structure(text)
assert exporter.living == {"P4"}
assert "1 FACT" not in text  # Family Tree Builder drops it
for expected in ("1 NAME Maria Anna /Malá/", "2 _MARNM Nováková", "1 CHR\n2 DATE 15 APR 1825", "1 OCCU midwife", "1 DEAT Y", "1 EVEN\n2 TYPE Origin\n2 NOTE from Lhota\n2 SOUR @S1@",
                 "1 MARR\n2 DATE 3 FEB 1849\n2 PLAC Lhota\n2 SOUR @S1@\n3 QUAY 3", "1 NOTE a@@b long note"):
    assert expected in text, expected
hidden = Exporter(DB, hide_living=True, today=dt.date(2026, 1, 1)).build()
check_structure(hidden)
assert mentions_of_hidden(Exporter(DB, True, dt.date(2026, 1, 1)), hidden + "0 @X@ NOTE Eva Tajná") == {"Eva Tajná": ["X"]}
assert "Living person" in hidden and not re.search("Eva|Tajná|1990", hidden)

SECOND = {
    "people": [{"id": "P4", "name": "Eva", "birth_surname": "Tajná", "mother": "P1", "facts": []},
               {"id": "P1", "name": "Jiná", "birth_surname": "Osoba", "mother": "P2", "facts": [{"type": "note", "value": "x", "source_id": "S1"}]},
               {"id": "P2", "name": "Vzdálená", "birth_surname": "Osoba"}],
    "events": [{"id": "E1", "event_type": "Birth", "person_id": "P2", "date": "1900", "source_ids": ["S1"]}],
    "sources": [{"id": "S1", "title": "Other register"}],
}
both = combine(DB, SECOND)
assert [p["id"] for p in both["people"]] == ["P1", "P2", "P3", "P4", "LP1", "LP2"]
assert both["people"][3]["father"] == "P3" and both["people"][3]["mother"] == "LP1"
assert [p["id"] for p in combine(DB, SECOND, 5)["people"]] == ["P1", "P2", "P3", "P4", "LP1"]
check_structure(Exporter(both).build())
check_structure(Exporter(combine(DB, SECOND, 5)).build())

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "family.ged"
    write_gedcom(DB, path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf0 HEAD\r\n")
    people, _ = parse_gedcom(path)
    back = {p["xref"]: p for p in people}
    assert back["@P2@"]["name"] == "Maria Anna Malá" and back["@P2@"]["married_surname"] == "Nováková"
    assert back["@P1@"]["birth_date"] == "c. 1820" and back["@P1@"]["death_date"] == "before 1890"
    assert back["@P3@"]["deceased"] and not back["@P4@"]["deceased"]
    for database in sorted((ROOT / "data").glob("*.json")):
        db = json.loads(database.read_text(encoding="utf-8"))
        if isinstance(db, dict) and db.get("people"):
            for hide in (False, True):
                check_structure(Exporter(db, hide_living=hide).build())
print("GEDCOM export and import checks passed.")
