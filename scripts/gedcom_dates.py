"""Convert dates between the form used in the databases (see docs/data-model.md) and GEDCOM 5.5.1."""

from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.genealogy_guardrails import MONTHS, date_span  # noqa: E402

GEDCOM_MONTHS = [name.upper() for name in MONTHS]


def split_explanation(value: str) -> tuple[str, str]:
    """'1862 (est., age 22 in Nov 1884)' -> ('1862', 'est., age 22 in Nov 1884')."""
    match = re.fullmatch(r"(.*?)\s*(?:\((.*)\))?\s*", value.strip(), re.S)
    return match[1], match[2] or ""


def _exact_to_gedcom(text: str) -> str:
    """GEDCOM form of a single date, with only the precision that was written."""
    if match := re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", text):
        year, month, day = match.groups()
        parts = ([str(int(day))] if day else []) + ([GEDCOM_MONTHS[int(month) - 1]] if month else [])
        return " ".join([*parts, year])
    return text.upper()  # "12 Jul 1756", "Nov 1798"


def to_gedcom(value: str, period: bool = False) -> str:
    """GEDCOM date, or '' when there is none. ``period``: a range is a duration, not uncertainty."""
    text, explanation = split_explanation(value)
    if text == "young" or date_span(text) is None:
        return ""
    if " / " in text:  # alternatives
        years = re.findall(r"\d{4}", text)
        return f"BET {min(years)} AND {max(years)}"
    if match := re.fullmatch(r"(before|after) (.+)", text):
        return {"before": "BEF", "after": "AFT"}[match[1]] + " " + _exact_to_gedcom(match[2])
    approximate = re.match(r"(?:c\.|cca) ", text)
    if approximate:
        text = text[approximate.end():]
    match = (re.fullmatch(r"between (.+) and (.+)", text)
             or re.fullmatch(r"(\d{4}s?)\s*[-–]\s*(\d{4}s?)", text) or re.fullmatch(r"(\d{4}s)()", text))
    if match:
        first, last = match[1], match[2] or match[1]
        if last.endswith("s"):  # 1870s ends in 1879
            last = last[:3] + "9"
        words = ("FROM", "TO") if period and not approximate else ("BET", "AND")
        return f"{words[0]} {_exact_to_gedcom(first.rstrip('s'))} {words[1]} {_exact_to_gedcom(last)}"
    estimated = approximate or re.match(r"est\b", explanation)
    return ("ABT " if estimated else "") + _exact_to_gedcom(text)


def _exact_from_gedcom(text: str) -> str:
    match = re.fullmatch(r"(?:(?:(\d{1,2}) )?([A-Z]{3}) )?(\d{3,4})", text)
    if not match or (match[2] and match[2] not in GEDCOM_MONTHS):
        return ""
    day, month, year = match.groups()
    result = f"{int(year):04d}"
    if month:
        result += f"-{GEDCOM_MONTHS.index(month) + 1:02d}"
    if day:
        result += f"-{int(day):02d}"
    return result if date_span(result) else ""


def from_gedcom(value: str) -> str:
    """The date as we write it. A form that cannot be converted is kept, so the guardrails report it."""
    raw = " ".join(value.split())
    text = re.sub(r"^@#DGREGORIAN@ ", "", raw.upper())
    if match := re.fullmatch(r"(ABT|CAL|EST|BEF|AFT) (.+)", text):
        exact = _exact_from_gedcom(match[2])
        prefix = {"BEF": "before", "AFT": "after"}.get(match[1], "c.")
        return f"{prefix} {exact}" if exact else raw
    match = re.fullmatch(r"BET (.+) AND (.+)", text) or re.fullmatch(r"FROM (.+) TO (.+)", text)
    if match:
        first, last = _exact_from_gedcom(match[1]), _exact_from_gedcom(match[2])
        return f"between {first} and {last}" if first and last else raw
    return _exact_from_gedcom(text) or raw
