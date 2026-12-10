"""Verify exact source quotations and prepare offsets for highlighting."""

from collections.abc import Mapping


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le", errors="surrogatepass")) // 2


def _check_evidence(requirement: Mapping, sources: Mapping[str, str], status: str) -> dict:
    result = {"status": "Invalid", "utf16_start": None, "utf16_end": None}
    source_id = requirement.get("source_id")
    quotation = requirement.get("quotation")
    start = requirement.get("start")
    end = requirement.get("end")

    if status == "Missing":
        if any(value is not None for value in (quotation, start, end)):
            return {**result, "reason": "Missing requirements must have null quotations and offsets."}
        return {**result, "status": "Not required", "reason": "Missing requirements have no supporting quotation."}

    source = sources.get(source_id) if isinstance(source_id, str) and source_id.strip() else None
    if not isinstance(source, str):
        return {**result, "reason": "No source text exists for the supplied source identifier."}
    if not isinstance(quotation, str) or not quotation.strip():
        return {**result, "reason": "A non-empty supporting quotation is required."}
    # bool is an int subclass in Python, but it is not a character position.
    if type(start) is not int or type(end) is not int:
        return {**result, "reason": "Start and end must be integer character offsets."}
    if not 0 <= start < end <= len(source):
        return {**result, "reason": "The offsets must select a non-empty span within the source."}
    if source[start:end] != quotation:
        return {**result, "reason": "The quotation does not exactly match the source at the supplied offsets."}

    utf16_start = _utf16_length(source[:start])
    return {
        "status": "Verified",
        "reason": "The quotation exactly matches the source at the supplied offsets.",
        "utf16_start": utf16_start,
        "utf16_end": utf16_start + _utf16_length(quotation),
    }


def verify_requirement(requirement: Mapping, sources: Mapping[str, str]) -> dict:
    """Return a verified copy, preserving the classifier's status and evidence.

    Use the effective status for deliverables and the eligibility flag for
    scoring. Invalid candidates stay visible for manual review.
    """
    classification_status = requirement.get("classification_status", requirement["status"])
    evidence = _check_evidence(requirement, sources, classification_status)
    invalid = evidence["status"] == "Invalid"
    return {
        **requirement,
        "classification_status": classification_status,
        "status": "Unclear" if invalid else classification_status,
        "evidence_verification": evidence,
        "requires_manual_review": invalid,
        "eligible_for_clarity": not invalid,
    }
