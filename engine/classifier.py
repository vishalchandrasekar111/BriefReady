"""Classify individual requirements without resolving whole categories."""


def classify(cues: set[str], exclusion: bool) -> tuple[str, str]:
    if "question" in cues:
        return "Unclear", "The client phrases this as a question."
    if "uncertainty" in cues:
        return "Unclear", "The wording is conditional, tentative or unspecified."
    if "vagueness" in cues:
        return "Unclear", "The wording lacks a measurable or specific decision."
    if exclusion:
        return "Confirmed", "The client explicitly excludes this requirement."
    return "Confirmed", "The client states this requirement explicitly."
