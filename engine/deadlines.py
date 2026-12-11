"""Recognise and interpret delivery timing without inventing calendar details."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

_IST = timezone(timedelta(hours=5, minutes=30))
_MONTHS = "Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
_MONTH_NUMBERS = {name: i for i, name in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1
)}
_ISO = r"\d{4}-\d{2}-\d{2}"
_NUMERIC = r"(\d{1,2})([./-])(\d{1,2})(?:\2(\d{2,4}))?"
# Use a backreference-free token pattern when combining the alternatives below.
_NUMERIC_TOKEN = r"\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?"
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_TEXT_DATE = rf"(?:{_DAY}\s+(?:{_MONTHS})(?:\s+\d{{2,4}})?|(?:{_MONTHS})\s+{_DAY}(?:,?\s+\d{{2,4}})?)"
_ABSOLUTE = rf"(?:{_ISO}|{_NUMERIC_TOKEN}|{_TEXT_DATE})"
_WEEKDAY = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
_RELATIVE = rf"(?:tomorrow|next\s+(?:{_WEEKDAY}|week|month|year)|(?:the\s+)?(?:end|middle)\s+of\s+(?:this|next|the)\s+(?:week|month|year))"
_APPROXIMATE = rf"(?:around|about|approximately|roughly)\s+{_ABSOLUTE}|(?:the\s+)?(?:end|middle)\s+of\s+(?:{_MONTHS})"
_NUMBERS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_DURATION = rf"(\d+|{'|'.join(_NUMBERS)}|an?)\s+(business\s+)?(days?|weeks?|months?)"
_ANCHOR = r"(?:\s+(?:from|after)\s+(?:(?:project\s+)?kickoff|contract signing|client approval|today|tomorrow))?"
_URGENCY = r"(?:ASAP|as soon as possible|quickly|urgently|soon|deadline\s*(?:is|:)?\s*(?:TBD|undecided|unknown|flexible))"
_PREFIX = r"(?:no later than|by|before|due(?:\s+on)?|on|with)"
DEADLINE_PATTERN = re.compile(
    rf"\b(?:{_URGENCY}|(?:{_PREFIX}\s+)?(?:{_APPROXIMATE}|{_RELATIVE}|{_ABSOLUTE})"
    rf"|(?:(?:within|in|with)\s+)?{_DURATION}{_ANCHOR})\b", re.I,
)
_BARE_ISO_DATE = re.compile(rf"\b{_ISO}\b")


def today_ist(clock=datetime.now) -> date:
    return clock(_IST).date()


@dataclass(frozen=True)
class Deadline:
    kind: str
    value: str | None = None
    reason: str | None = None
    detail: str | None = None


def _calendar(wording, today):
    if re.fullmatch(_ISO, wording):
        year, month, day = map(int, wording.split("-"))
    elif re.fullmatch(_NUMERIC_TOKEN, wording):
        match = re.fullmatch(_NUMERIC, wording)
        if match is None:
            return Deadline("specified", reason="Use one consistent date separator.", detail="Calendar date")
        first, _, second, year = match.groups()
        day, month = int(first), int(second)
        if day <= 12 and month > 12:
            day, month = month, day
        if 1 <= day <= 12 and 1 <= month <= 12 and day != month:
            return Deadline("specified", reason="The date is ambiguous between DD/MM and MM/DD.", detail="Date format")
    else:
        month_match = re.search(rf"\b(?:{_MONTHS})\b", wording, re.I)
        month = _MONTH_NUMBERS[month_match.group()[:3].lower()]
        day, *years = map(int, re.findall(r"\d+", wording))
        year = years[0] if years else None
    if year is not None and len(str(year)) != 4:
        return Deadline("specified", reason="Please include the four-digit delivery year.", detail="Year")
    try:
        parsed = date(int(year) if year is not None else 2000, month, day)
    except ValueError:
        return Deadline("specified", reason=f"The date {wording} is not a valid calendar date.", detail="Calendar date")
    if year is None:
        return Deadline("specified", reason="No year given; please include the year.", detail="Year")
    if parsed < today:
        return Deadline("specified", reason=f"The date {wording} is in the past. Provide a current or future delivery date.",
                        detail="Delivery date")
    return Deadline("specified", parsed.isoformat())


def interpret_deadline(wording: str, today: date) -> Deadline | None:
    """Interpret one bounded timing phrase from either analysis or an approved answer."""
    wording = wording.strip().rstrip(".")
    wording = re.sub(r"^deadline\s*(?:is\s+|:\s*)", "", wording, flags=re.I) if not re.fullmatch(_URGENCY, wording, re.I) else wording
    if not DEADLINE_PATTERN.fullmatch(wording):
        return None
    if re.fullmatch(_URGENCY, wording, re.I):
        return Deadline("urgency", reason="The request expresses urgency without a delivery date or duration.")
    duration = re.fullmatch(rf"(?:(within|in|with)\s+)?{_DURATION}({_ANCHOR})", wording, re.I)
    if duration:
        connector, count, business, unit, anchor = duration.groups()
        amount = int(count) if count.isdecimal() else 1 if count.lower() in {"a", "an"} else _NUMBERS.index(count.lower())
        if not amount:
            return Deadline("duration", reason="Confirm a positive delivery duration.", detail="Duration")
        if (connector or "").lower() == "with":
            return Deadline("duration", reason="Confirm whether this means delivery within the stated duration, and agree when it starts.",
                            detail="Duration and start point")
        return Deadline("duration", f"{amount} {'business ' if business else ''}{unit.lower().rstrip('s')}{anchor.lower()}")
    date_text = re.sub(rf"^{_PREFIX}\s+", "", wording, flags=re.I)
    if re.fullmatch(_RELATIVE, date_text, re.I):
        return Deadline("relative", reason="Confirm the calendar date for this relative deadline.", detail="Calendar date")
    if re.fullmatch(_APPROXIMATE, date_text, re.I):
        return Deadline("approximate", reason="Confirm the exact delivery date.", detail="Exact delivery date")
    return _calendar(date_text, today)
