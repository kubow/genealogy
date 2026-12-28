"""Check that genealogy_guardrails.py reports each kind of mistake and accepts valid data.

Usage: python3 scripts/check_guardrails.py   (uses a small invented family, not the real databases)
"""
import copy
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.genealogy_guardrails import date_span, normalize_db, validate_db  # noqa: E402

VALID = {
    "people": [
        {"id": "P0001", "name": "Jan", "sex": "M", "birth_date": "c. 1820 (est.)", "death_date": "before 12 Jul 1890"},
        {"id": "P0002", "name": "Anna", "sex": "F", "birth_date": "1850-02-03", "death_date": "1850", "father": "P0001",
         "facts": [{"type": "origin", "value": "x", "date": "1850", "place": "", "source_id": "S0001", "evidence": ""}]},
    ],
    "events": [{"id": "E1", "event_type": "Birth", "date": "1850-02-03", "person_id": "P0002", "source_ids": ["S0001"]}],
    "sources": [{"id": "S0001", "title": "Register", "date": "1840-1860", "local_image": "media/crop.png"}],
}
MISTAKES = {  # expected message: (list, index, changes)
    "unknown source_id S9999": ("people", 1, {"facts": [{"type": "origin", "source_id": "S9999"}]}),
    "unreadable date '1850-13-40'": ("people", 1, {"birth_date": "1850-13-40"}),
    "unreadable date '32/13/abcd'": ("events", 0, {"date": "32/13/abcd"}),
    "unreadable date 'houses'": ("sources", 0, {"date": "houses"}),
    "is before birth": ("people", 1, {"death_date": "before 1849"}),
    "missing file media/nope.png": ("sources", 0, {"local_image": "media/nope.png"}),
    "unknown field 'brith_place'": ("people", 0, {"brith_place": "Zlín"}),
    "unknown field 'sorce_id'": ("people", 1, {"facts": [{"type": "origin", "sorce_id": "S0001"}]}),
    "unknown event_type 'Mariage'": ("events", 0, {"event_type": "Mariage"}),
}
READABLE = ["1756", "1756-07", "1756-07-12", "12 Jul 1756", "Nov 1798", "cca 1755 / cca 1760", "1790-10 (c. 13 Oct)",
            "c. 1775–1785 (est.: children born 1803–1821)", "between 1797 and Nov 1798 (widower)", "1830s-1879",
            "after 1949", "young (marked †)"]
UNREADABLE = ["1756-02-30", "1756-7-1", "1756-07-00", "30 Feb 1756", "1860-1850", "before", "before Easter", "c. ?", "175"]

with tempfile.TemporaryDirectory() as folder:
    data_dir = Path(folder)
    (data_dir / "media").mkdir()
    (data_dir / "media/crop.png").touch()
    assert validate_db(normalize_db(copy.deepcopy(VALID))[0], data_dir) == []
    for message, (kind, index, changes) in MISTAKES.items():
        db = copy.deepcopy(VALID)
        db[kind][index].update(changes)
        issues = validate_db(normalize_db(db)[0], data_dir)
        assert len(issues) == 1 and message in issues[0], (message, issues)

for text in READABLE:
    assert date_span(text), text
for text in UNREADABLE:
    assert date_span(text) is None, text
print(f"Guardrails reported all {len(MISTAKES)} mistakes and accepted valid data.")
