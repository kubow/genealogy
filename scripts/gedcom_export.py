"""Export a family database to GEDCOM 5.5.1 for MyHeritage, Gramps and similar programs.

Usage: python3 scripts/gedcom_export.py [--file data/lovecky.json] [--out outputs/lovecky.ged] [--hide-living]
       python3 scripts/gedcom_export.py --add data/lovecky.json --max-people 245 --out outputs/combined.ged

--add joins a second database to the first through the people both contain. Its other ids get the prefix L,
because both databases number their records independently. --max-people keeps the file within the limit of a
MyHeritage plan (Basic: 250): the first database is complete, then the nearest relatives from the second.

--hide-living replaces possibly living people by "Living person" and leaves out everything about them,
including the sources that name them. Use it for files given to other people.

What the target programs need (found out by the authors of github.com/sarsonj/rodokmen-skill, MIT):
UTF-8 with BOM and CRLF line ends for Family Tree Builder, and the married name as _MARNM.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.gedcom_dates import GEDCOM_MONTHS, split_explanation, to_gedcom  # noqa: E402
from scripts.genealogy_guardrails import date_span  # noqa: E402

LIVING_YEARS = 100  # without a known death, people born within this many years may be alive
PARENT_AGE = 12     # youngest age of a parent, used to limit an unknown birth year
QUALITY = {"high": "3", "medium-high": "3", "medium": "2", "low": "1", "unverified": "0"}
BIRTHS, DEATHS = {"birth", "birth/baptism"}, {"death"}
OTHER_EVENTS = {"baptism": "CHR", "burial": "BURI"}
# Facts whose GEDCOM tag takes the value itself, with its length limit
VALUE_FACTS = {"occupation": ("OCCU", 90), "religion": ("RELI", 90), "property": ("PROP", 248)}


def text_lines(level: int, tag: str, value: str) -> list[str]:
    """One tag with its value, split by CONT (new line) and CONC (line longer than GEDCOM allows)."""
    out: list[str] = []
    for number, line in enumerate(value.replace("\r", "").split("\n")):
        head = f"{level} {tag}" if number == 0 else f"{level + 1} CONT"
        line = line.strip().replace("@", "@@")
        while True:
            cut = len(line)
            if cut > 200:  # never cut next to a space: programs drop spaces at the ends of lines
                cut = 200
                while cut > 100 and (line[cut - 1] in " @" or line[cut] in " @"):
                    cut -= 1
            out.append(f"{head} {line[:cut]}".rstrip())
            line, head = line[cut:], f"{level + 1} CONC"
            if not line:
                break
    return out


def name_parts(person: dict[str, Any]) -> tuple[str, str, str, list[str]]:
    """Given name, birth surname, married surname and notes about uncertain readings.

    ``name`` is normally the given name only, but imported people carry the full name there.
    """
    notes: list[str] = []

    def surname(field: str) -> str:
        raw = (person.get(field) or "").strip()
        # "Dozal / Doložal (Doležal?)" -> "Dozal"; a slash would end the surname in GEDCOM
        clean = re.sub(r"\(.*?\)", "", raw).split("/")[0].replace("?", "").strip()
        if clean != raw:
            notes.append(f"Surname as read: {raw}")
        return clean

    birth, married = surname("birth_surname"), surname("married_surname")
    given = " ".join((person.get("name") or "").replace("/", " ").split())
    words = given.split()
    if len(words) > 1 and words[-1].casefold() in {birth.casefold(), married.casefold()}:
        given = " ".join(words[:-1])
    elif len(words) > 1 and not birth and not married and not words[-1].endswith(")"):
        given, birth = " ".join(words[:-1]), words[-1]
    return given, birth, married, notes


class Exporter:
    def __init__(self, db: dict[str, list[dict[str, Any]]], hide_living: bool = False, today: dt.date | None = None):
        self.today = today or dt.date.today()
        self.people = {p["id"]: p for p in db["people"] if p.get("id")}
        self.sources = {s["id"]: s for s in db["sources"] if s.get("id")}
        self.events_of: dict[str, list[dict[str, Any]]] = {}
        self.marriages: list[dict[str, Any]] = []
        for event in db["events"]:
            kind = (event.get("event_type") or "").lower()
            if kind == "marriage":
                self.marriages.append(event)
            elif kind != "researchtask" and event.get("person_id") in self.people:
                self.events_of.setdefault(event["person_id"], []).append(event)
        self.children: dict[str, list[str]] = {}
        for person in self.people.values():
            for key in ("father", "mother"):
                if person.get(key) in self.people:
                    self.children.setdefault(person[key], []).append(person["id"])
        self._born_by: dict[str, int | None] = {}
        self.living = {pid for pid in self.people if self.may_be_living(pid)}
        self.hidden = self.living if hide_living else set()
        self.private_sources = self.sources_of_hidden()
        self.families = self.build_families()
        self.cited: set[str] = set()

    # --- living people ---

    def born_by(self, pid: str) -> int | None:
        """Latest possible year of birth, judged from the person's own dates and from descendants."""
        if pid not in self._born_by:
            self._born_by[pid] = None  # stops at a loop in the data
            person = self.people[pid]
            dates = [person.get("birth_date"), *(e.get("date") for e in self.events_of.get(pid, [])),
                     *(e.get("date") for e in self.marriages if pid in (e.get("groom_id"), e.get("bride_id")))]
            spans = [date_span(value) for value in dates if value]
            years = [span[1].year for span in spans if span and span[1] != dt.date.max]
            years += [year - PARENT_AGE for child in self.children.get(pid, []) if (year := self.born_by(child))]
            self._born_by[pid] = min(years, default=None)
        return self._born_by[pid]

    def may_be_living(self, pid: str) -> bool:
        ended = DEATHS | {"burial"}
        if (self.people[pid].get("death_date")
                or any((e.get("event_type") or "").lower() in ended for e in self.events_of.get(pid, []))
                or any(f.get("type") in ended for f in self.people[pid].get("facts") or [])):
            return False
        year = self.born_by(pid)
        return year is None or year > self.today.year - LIVING_YEARS

    def sources_of_hidden(self) -> set[str]:
        """Sources naming a hidden person: their titles and transcriptions would reveal the details."""
        used: set[str] = set()
        for pid in self.hidden:
            used |= {f.get("source_id") for f in self.people[pid].get("facts") or []}
            events = self.events_of.get(pid, []) + [e for e in self.marriages if pid in (e.get("groom_id"), e.get("bride_id"))]
            used |= {source_id for e in events for source_id in e.get("source_ids") or []}
        return used - {None, ""}

    # --- families ---

    def build_families(self) -> dict[tuple[str, str], dict[str, Any]]:
        """Families by (husband, wife); either may be '' when unknown."""
        families: dict[tuple[str, str], dict[str, Any]] = {}

        def family(record: dict[str, Any], husband_key: str, wife_key: str) -> dict[str, Any] | None:
            pair = tuple(record.get(key) if record.get(key) in self.people else "" for key in (husband_key, wife_key))
            return families.setdefault(pair, {"children": [], "marriages": []}) if any(pair) else None

        for event in self.marriages:
            if (entry := family(event, "groom_id", "bride_id")) is not None:
                entry["marriages"].append(event)
        for person in self.people.values():
            if (entry := family(person, "father", "mother")) is not None:
                entry["children"].append(person["id"])
        for number, entry in enumerate(families.values(), start=1):
            entry["xref"] = f"@F{number:04d}@"
            entry["children"].sort(key=self.birth_order)
        return families

    def birth_order(self, pid: str) -> dt.date:
        span = date_span(self.people[pid].get("birth_date") or "")
        return span[0] if span else dt.date.max

    # --- parts of records ---

    def citations(self, source_ids: list[str]) -> list[str]:
        out = []
        for source_id in dict.fromkeys(source_ids):
            if source_id not in self.sources or source_id in self.private_sources:
                continue
            self.cited.add(source_id)
            out.append(f"2 SOUR @{source_id}@")
            if quality := QUALITY.get(self.sources[source_id].get("reliability") or ""):
                out.append(f"3 QUAY {quality}")
        return out

    @staticmethod
    def note_lines(level: int, notes: list[str]) -> list[str]:
        out = []
        for note in dict.fromkeys(note.strip() for note in notes if note and note.strip()):
            out += text_lines(level, "NOTE", note)
        return out

    def event(self, tag: str, date: str, place: str, notes: list[str], source_ids: list[str]) -> list[str]:
        gedcom_date = to_gedcom(date)
        if date and (not gedcom_date or split_explanation(date)[1]):
            notes = [f"Date as recorded: {date}", *notes]
        out = [f"1 {tag}" if gedcom_date or place else f"1 {tag} Y"]
        if gedcom_date:
            out.append(f"2 DATE {gedcom_date}")
        if place:
            out += text_lines(2, "PLAC", place)
        return out + self.note_lines(2, notes) + self.citations(source_ids)

    @staticmethod
    def doubt(record: dict[str, Any]) -> list[str]:
        confidence = record.get("confidence") or ""
        return [f"Confidence: {confidence}"] if confidence not in ("", "confirmed") else []

    def main_event(self, person: dict[str, Any], tag: str, prefix: str, kinds: set[str]) -> list[str]:
        """BIRT or DEAT: the person's own date and place, with notes and sources of matching events and facts."""
        date, place = person.get(f"{prefix}_date") or "", person.get(f"{prefix}_place") or ""
        events = [e for e in self.events_of.get(person["id"], []) if (e.get("event_type") or "").lower() in kinds]
        facts = [f for f in person.get("facts") or [] if f.get("type") == prefix]
        date = date or next((e["date"] for e in events if e.get("date")), "")
        place = place or next((e["place"] for e in events if e.get("place")), "")
        if not (date or place or events or facts):
            return []
        exact, explanation = split_explanation(date)
        notes, source_ids = [], []
        for event in events:
            if event.get("date") and to_gedcom(event["date"]) != to_gedcom(exact):
                notes.append(f"Another record gives {event['date']}")
            notes += [event.get("notes") or "", *self.doubt(event)]
            source_ids += event.get("source_ids") or []
        for fact in facts:
            notes.append(fact.get("value") or "")
            source_ids.append(fact.get("source_id") or "")
        if tag == "BIRT" and explanation == "baptism":  # the birth itself is not recorded, it was shortly before
            return [f"1 {tag}", f"2 DATE ABT {to_gedcom(exact)}", *(text_lines(2, "PLAC", place) if place else []),
                    "2 NOTE Only the date of baptism is known.", *self.event("CHR", exact, place, notes, source_ids)]
        return self.event(tag, date, place, notes, source_ids)

    def fact(self, fact: dict[str, Any]) -> list[str]:
        kind, value = fact.get("type") or "note", (fact.get("value") or "").strip()
        plain = re.sub(r"^(?:worked|named) as ", "", value)
        detail = value
        if kind == "burial":
            out = ["1 BURI"]
        elif kind == "residence":
            out = ["1 RESI"]
        elif kind in VALUE_FACTS and len(plain) <= VALUE_FACTS[kind][1]:
            out, detail = text_lines(1, VALUE_FACTS[kind][0], plain), ""
        else:  # not FACT: Family Tree Builder silently drops it on import
            out = ["1 EVEN", f"2 TYPE {kind.capitalize()}"]
        if date := to_gedcom(fact.get("date") or "", period=True):
            out.append(f"2 DATE {date}")
        if fact.get("place"):
            out += text_lines(2, "PLAC", fact["place"])
        return out + self.note_lines(2, [detail]) + self.citations([fact.get("source_id") or ""])

    # --- records ---

    def individual(self, person: dict[str, Any]) -> list[str]:
        pid = person["id"]
        out = [f"0 @{pid}@ INDI"]
        sex = [f"1 SEX {person['sex']}"] if person.get("sex") in ("M", "F", "U") else []
        links = [f"1 FAMC {f['xref']}" for f in self.families.values() if pid in f["children"]]
        links += [f"1 FAMS {f['xref']}" for pair, f in self.families.items() if pid in pair]
        if pid in self.hidden:
            return [*out, "1 RESN privacy", "1 NAME Living person", *sex, *links]
        given, birth, married, notes = name_parts(person)
        surname = birth or married
        out += text_lines(1, "NAME", f"{given} /{surname}/".strip() if surname else given)
        if given:
            out += text_lines(2, "GIVN", given)
        if surname:
            out += text_lines(2, "SURN", surname)
        if birth and married and birth != married:
            out += text_lines(2, "_MARNM", married)
        out += sex
        out += self.main_event(person, "BIRT", "birth", BIRTHS) + self.main_event(person, "DEAT", "death", DEATHS)
        for event in self.events_of.get(pid, []):
            if tag := OTHER_EVENTS.get((event.get("event_type") or "").lower()):
                out += self.event(tag, event.get("date") or "", event.get("place") or "",
                                  [event.get("notes") or "", *self.doubt(event)], event.get("source_ids") or [])
        for fact in person.get("facts") or []:
            if fact.get("type") not in ("birth", "death"):
                out += self.fact(fact)
        if person.get("aliases"):
            notes.append("Also recorded as: " + ", ".join(person["aliases"]))
        notes += self.doubt(person)
        notes += [part for part in (person.get("notes") or "").split("\n\n")
                  if not re.match(r"\s*(?:Imported from GEDCOM|Merged duplicate)", part)]
        return [*out, *links, f"1 REFN {pid}", *self.note_lines(1, notes)]

    def family(self, pair: tuple[str, str], entry: dict[str, Any]) -> list[str]:
        out = [f"0 {entry['xref']} FAM"]
        out += [f"1 {tag} @{pid}@" for tag, pid in zip(("HUSB", "WIFE"), pair) if pid]
        out += [f"1 CHIL @{child}@" for child in entry["children"]]
        for event in entry["marriages"] if not self.hidden & set(pair) else []:
            if event.get("provenance") == "myheritage" and not (event.get("date") or event.get("place")):
                continue  # the import records every couple as a marriage; that alone does not prove a wedding
            out += self.event("MARR", event.get("date") or "", event.get("place") or "",
                              [event.get("notes") or "", *self.doubt(event)], event.get("source_ids") or [])
        return out

    @staticmethod
    def source(source: dict[str, Any]) -> list[str]:
        details = (("Type", source.get("type")), ("Parish", source.get("parish")), ("Date", source.get("date")),
                   ("Link", source.get("image_url") or source.get("archive_url")))
        summary = "\n".join(f"{label}: {value}" for label, value in details if value)
        return [f"0 @{source['id']}@ SOUR", *text_lines(1, "TITL", source.get("title") or source["id"]),
                *Exporter.note_lines(1, [summary, source.get("notes") or ""]), f"1 REFN {source['id']}"]

    def build(self) -> str:
        out = ["0 HEAD", "1 SOUR GENEALOGY_BUILDER", "2 NAME Genealogy builder",
               f"1 DATE {self.today.day} {GEDCOM_MONTHS[self.today.month - 1]} {self.today.year}", "1 SUBM @U1@",
               "1 GEDC", "2 VERS 5.5.1", "2 FORM LINEAGE-LINKED", "1 CHAR UTF-8", "1 LANG Czech",
               "0 @U1@ SUBM", "1 NAME Family tree"]
        for person in self.people.values():
            out += self.individual(person)
        for pair, entry in self.families.items():
            out += self.family(pair, entry)
        for source_id in sorted(self.cited):
            out += self.source(self.sources[source_id])
        return "\n".join([*out, "0 TRLR"]) + "\n"


def mentions_of_hidden(exporter: Exporter, text: str) -> dict[str, list[str]]:
    """Hidden people whose full name still appears in the file: name -> ids of the records.

    It may be a namesake, and a first name alone is not noticed, so this only says where to look.
    """
    records = re.split(r"\n(?=0 )", re.sub(r"\n\d CONC ", "", text))
    found: dict[str, list[str]] = {}
    for pid in sorted(exporter.hidden):
        given, birth, married, _ = name_parts(exporter.people[pid])
        for name in dict.fromkeys(f"{given} {surname}" for surname in (birth, married) if given and surname):
            ids = [record.split()[1].strip("@") for record in records if name.casefold() in record.casefold()]
            if ids:
                found[name] = ids
    return found


def combine(first: dict[str, Any], second: dict[str, Any], max_people: int = 0) -> dict[str, list[dict[str, Any]]]:
    """Join two databases through people with the same id, name and birth surname."""
    def identity(person: dict[str, Any]) -> tuple[str, ...]:
        return person["id"], person.get("name") or "", person.get("birth_surname") or ""

    second = json.loads(json.dumps(second))  # a copy, the ids are changed below
    shared = {p["id"] for p in second["people"]} & {i[0] for i in {identity(p) for p in first["people"]}
                                                  & {identity(p) for p in second["people"]}}
    if not shared:
        raise ValueError("The databases have no person in common")
    people_ids = {p["id"]: p["id"] if p["id"] in shared else "L" + p["id"] for p in second["people"]}
    for person in second["people"]:
        person["id"] = people_ids[person["id"]]
        for key in ("father", "mother"):
            person[key] = people_ids.get(person.get(key) or "", "")
        for fact in person.get("facts") or []:
            fact["source_id"] = "L" + fact["source_id"] if fact.get("source_id") else ""
    for event in second["events"]:
        event["id"] = "L" + event["id"]
        event["source_ids"] = ["L" + source_id for source_id in event.get("source_ids") or []]
        for key in ("person_id", "groom_id", "bride_id"):
            if event.get(key):
                event[key] = people_ids.get(event[key], "")
    for source in second["sources"]:
        source["id"] = "L" + source["id"]

    # Nearest relatives first, so that a limited file never contains unconnected people
    near: dict[str, set[str]] = {}
    links = [(p["id"], p[key]) for p in second["people"] for key in ("father", "mother")]
    links += [(p["father"], p["mother"]) for p in second["people"]]
    links += [(e.get("groom_id"), e.get("bride_id")) for e in second["events"]]
    for a, b in links:
        if a and b:
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    order, seen = sorted(shared), set(shared)
    for pid in order:  # grows while it is read
        new = sorted(near.get(pid, set()) - seen)
        order += new
        seen |= set(new)
    if not max_people:
        order += [p["id"] for p in second["people"] if p["id"] not in seen]
    added = [pid for pid in order if pid not in shared]
    if max_people:
        added = added[:max(0, max_people - len(first["people"]))]
    kept = set(added) | shared

    by_id = {p["id"]: p for p in second["people"]}
    people = []
    for person in first["people"]:
        if person["id"] in shared:
            other = by_id[person["id"]]
            person = {**other, **{key: value for key, value in person.items() if value},
                      "facts": (person.get("facts") or []) + (other.get("facts") or [])}
        people.append(person)
    people += [by_id[pid] for pid in added]
    events = [e for e in second["events"]
              if {e.get(key) for key in ("person_id", "groom_id", "bride_id")} - {None, ""} <= kept]
    return {"people": people, "events": first["events"] + events, "sources": first["sources"] + second["sources"]}


def write_gedcom(db: dict[str, list[dict[str, Any]]], path: Path, hide_living: bool = False) -> Exporter:
    exporter = Exporter(db, hide_living)
    text = exporter.build()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\ufeff" + text.replace("\n", "\r\n")).encode("utf-8"))
    return exporter


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a family database to GEDCOM 5.5.1")
    parser.add_argument("--file", default=str(ROOT / "data/genealogy.json"), help="database to export")
    parser.add_argument("--out", help="output file (default: outputs/<database name>.ged)")
    parser.add_argument("--add", help="second database, joined through the people both contain")
    parser.add_argument("--max-people", type=int, default=0, help="limit for the combined file")
    parser.add_argument("--hide-living", action="store_true", help="leave out details of possibly living people")
    args = parser.parse_args()
    path = Path(args.file)
    out = Path(args.out) if args.out else ROOT / "outputs" / f"{path.stem}.ged"
    db = json.loads(path.read_text(encoding="utf-8"))
    if args.add:
        db = combine(db, json.loads(Path(args.add).read_text(encoding="utf-8")), args.max_people)
    exporter = write_gedcom(db, out, args.hide_living)
    print(f"Wrote {out}: {len(exporter.people)} people, {len(exporter.families)} families, "
          f"{len(exporter.cited)} sources.")
    state = "hidden" if args.hide_living else "included in full; use --hide-living for files you give away"
    print(f"Possibly living people: {len(exporter.living)} ({state}).")
    if args.hide_living:
        for name, ids in mentions_of_hidden(exporter, out.read_text(encoding="utf-8-sig")).items():
            print(f"  Still mentioned, or a namesake: {name} in {', '.join(ids)}")
        print("Read the notes in the file before giving it away; first names and dates may remain there.")


if __name__ == "__main__":
    main()
