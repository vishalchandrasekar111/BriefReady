"""Vocabulary shared by page and content suggestions and their answer handling."""

import re


_PAGE_COUNTS = {name: i for i, name in enumerate(("one", "two", "three", "four", "five"), 1)}
_PAGE_COUNT = re.compile(r"(\d{1,4}|one|two|three|four|five)\s+pages?", re.I)
_PAGE_NAME = re.compile(
    r"(?:home|about(?:\s+us)?|menu|contact(?:\s+us)?|gallery|services?|pricing|blog|"
    r"products?|faq|book(?:ing)?|testimonials?|reviews?|(?:our\s+)?team|"
    r"(?:our\s+)?story|reservations?|locations?|careers|events|news|portfolio|"
    r"shop|offers|specials|checkout|cart|landing)(?:\s*pages?)?",
    re.I,
)
_PAGE_LIST_SEP = re.compile(r"\s*(?:,\s*(?:and\s+)?|/\s*|\band\s*)\s*", re.I)
_CONTENT_ASSET = re.compile(r"\b(?:content|copy|text|photos|images)\b", re.I)
_CONTENT_ALIASES = {"text": "copy", "images": "photos"}


def page_count(text):
    match = _PAGE_COUNT.fullmatch(text.strip().rstrip("."))
    if not match:
        return None
    count = match[1].casefold()
    return int(count) if count.isdecimal() else _PAGE_COUNTS[count]


def page_parts(text):
    parts = [part.strip() for part in _PAGE_LIST_SEP.split(text.strip().rstrip(".")) if part.strip()]
    if parts and parts[-1].lower().endswith(" pages") and not _PAGE_NAME.fullmatch(parts[-1]):
        parts[-1] = parts[-1][:-6].strip()
    return parts if parts and all(_PAGE_NAME.fullmatch(part) for part in parts) else []


def page_key(page):
    name = " ".join(page.casefold().split()).replace("homepage", "home")
    name = re.sub(r"\s*pages?$", "", name)
    return {"about us": "about", "contact us": "contact"}.get(name, name)


def page_keys(text):
    return {page_key(part) for part in page_parts(text)}


def content_assets(text):
    assets = {match.group().casefold() for match in _CONTENT_ASSET.finditer(text)}
    return {_CONTENT_ALIASES.get(asset, asset) for asset in assets} or {"content"}


def joined_names(names):
    if len(names) < 2:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]
