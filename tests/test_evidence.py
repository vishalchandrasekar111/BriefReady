import json

import pytest

from engine import extractor
from engine.evidence import verify_requirement


@pytest.fixture
def candidate():
    return {
        "id": "req-001",
        "status": "Confirmed",
        "description": "online payments",
        "polarity": "inclusion",
        "reason": "The client states this requirement explicitly.",
        "source_id": "request",
        "quotation": "online payments",
        "start": 5,
        "end": 20,
    }


def test_verifies_exact_quotation_without_changing_candidate(candidate):
    result = verify_requirement(candidate, {"request": "Need online payments."})
    assert result["status"] == result["classification_status"] == "Confirmed"
    assert result["evidence_verification"] == {
        "status": "Verified",
        "reason": "The quotation exactly matches the source at the supplied offsets.",
        "utf16_start": 5,
        "utf16_end": 20,
    }
    assert result["eligible_for_clarity"]
    assert not result["requires_manual_review"]
    assert {key: result[key] for key in candidate} == candidate
    assert "evidence_verification" not in candidate


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"quotation": "offline payment"}, "does not exactly match"),
        ({"quotation": "Online payments"}, "does not exactly match"),
        ({"start": 4, "end": 19}, "does not exactly match"),
        ({"start": -1}, "within the source"),
        ({"end": 22}, "within the source"),
        ({"start": 20}, "within the source"),
        ({"start": 21}, "within the source"),
        ({"start": "5"}, "integer"),
        ({"start": True}, "integer"),
        ({"end": 20.0}, "integer"),
        ({"end": None}, "integer"),
        ({"quotation": ""}, "non-empty"),
        ({"quotation": " \t"}, "non-empty"),
        ({"quotation": None}, "non-empty"),
        ({"source_id": "unknown"}, "No source text"),
        ({"source_id": ""}, "No source text"),
        ({"source_id": None}, "No source text"),
    ],
)
def test_invalid_evidence_cannot_remain_confirmed(candidate, changes, reason):
    candidate.update(changes)
    result = verify_requirement(candidate, {"request": "Need online payments."})
    assert result["status"] == "Unclear"
    assert result["classification_status"] == "Confirmed"
    assert result["requires_manual_review"]
    assert not result["eligible_for_clarity"]
    evidence = result["evidence_verification"]
    assert evidence["status"] == "Invalid"
    assert reason in evidence["reason"]
    assert evidence["utf16_start"] is evidence["utf16_end"] is None
    for key in candidate.keys() - {"status"}:
        assert result[key] == candidate[key]
    assert candidate["status"] == "Confirmed"


def test_verification_can_be_rerun_after_explicit_evidence_correction(candidate):
    sources = {"request": "Need online payments."}
    invalid = verify_requirement({**candidate, "start": 4}, sources)
    assert verify_requirement(invalid, sources) == invalid
    corrected = verify_requirement({**invalid, "start": 5}, sources)
    assert corrected["status"] == "Confirmed"
    assert corrected["eligible_for_clarity"]
    assert not corrected["requires_manual_review"]


def test_repeated_quotation_uses_supplied_occurrence(candidate):
    result = verify_requirement(
        {**candidate, "start": 22, "end": 37},
        {"request": "Need online payments. online payments."},
    )
    assert result["evidence_verification"]["status"] == "Verified"
    assert result["evidence_verification"]["utf16_start"] == 22
    assert result["evidence_verification"]["utf16_end"] == 37


def test_missing_requirements_have_no_evidence_to_verify():
    missing = {"status": "Missing", "quotation": None, "start": None, "end": None}
    result = verify_requirement(missing, {})
    assert result["status"] == "Missing"
    assert result["eligible_for_clarity"]
    assert not result["requires_manual_review"]
    assert result["evidence_verification"]["status"] == "Not required"
    assert result["evidence_verification"]["utf16_start"] is None
    assert result["evidence_verification"]["utf16_end"] is None
    assert all(result[key] is None for key in ("quotation", "start", "end"))


@pytest.mark.parametrize(("key", "value"), [("quotation", "extra"), ("start", 0), ("end", 1)])
def test_missing_candidate_with_evidence_is_flagged(key, value):
    missing = {"status": "Missing", "quotation": None, "start": None, "end": None}
    missing[key] = value
    result = verify_requirement(missing, {})
    assert result["classification_status"] == "Missing"
    assert result["requires_manual_review"]
    assert not result["eligible_for_clarity"]
    assert result["evidence_verification"]["status"] == "Invalid"
    assert result[key] == value


def test_rupee_symbol_has_the_same_width_in_both_offset_systems(candidate):
    result = verify_requirement(
        {**candidate, "quotation": "₹15,000", "start": 8, "end": 15},
        {"request": "Budget: ₹15,000."},
    )
    assert result["evidence_verification"]["status"] == "Verified"
    assert result["evidence_verification"]["utf16_start"] == 8
    assert result["evidence_verification"]["utf16_end"] == 15


def test_emoji_before_and_inside_quotation_shifts_utf16_offsets(candidate):
    source = "😀 A🧑‍💻B."
    result = verify_requirement(
        {**candidate, "quotation": "A🧑‍💻B", "start": 2, "end": 7},
        {"request": source},
    )
    assert (result["start"], result["end"]) == (2, 7)
    evidence = result["evidence_verification"]
    assert (evidence["utf16_start"], evidence["utf16_end"]) == (3, 10)
    encoded = source.encode("utf-16-le")
    assert encoded[3 * 2:10 * 2].decode("utf-16-le") == result["quotation"]


def test_multiple_sources_are_looked_up_by_id(candidate):
    sources = {"request": "Need online payments.", "reply": "Skip online payments."}
    evidence = {**candidate, "quotation": "Need online payments", "start": 0, "end": 20}
    assert verify_requirement(evidence, sources)["status"] == "Confirmed"
    wrong_source = verify_requirement({**evidence, "source_id": "reply"}, sources)
    assert wrong_source["status"] == "Unclear"
    reply = verify_requirement(
        {**evidence, "source_id": "reply", "quotation": "Skip online payments",
         "polarity": "exclusion", "status": "Unclear"},
        sources,
    )
    assert reply["evidence_verification"]["status"] == "Verified"
    assert reply["status"] == "Unclear"
    assert reply["eligible_for_clarity"]


def test_analysis_verifies_every_requirement_and_preserves_original_request():
    text = "  😀 Build a modern website.\r\nBudget: ₹15,000.  "
    result = extractor.analyse_request(text, source_id="email-1")
    assert result["original_request"] == text
    assert result["source_id"] == "email-1"
    assert {row["status"] for row in result["requirements"]} == {"Confirmed", "Unclear", "Missing"}
    for row in result["requirements"]:
        assert row["source_id"] == "email-1"
        evidence = row["evidence_verification"]
        if row["status"] == "Missing":
            assert evidence["status"] == "Not required"
        else:
            assert evidence["status"] == "Verified"
            assert text[row["start"]:row["end"]] == row["quotation"]
            assert evidence["utf16_start"] == row["start"] + 1
            assert evidence["utf16_end"] == row["end"] + 1
    assert json.loads(json.dumps(result)) == result


def test_analysis_keeps_failed_evidence_for_manual_review(monkeypatch):
    extraction_evidence = extractor._evidence

    def incorrect_evidence(text, source_id, start=None, end=None):
        evidence = extraction_evidence(text, source_id, start, end)
        if evidence["quotation"] == "online payments":
            evidence["quotation"] = "invented quotation"
        return evidence

    monkeypatch.setattr(extractor, "_evidence", incorrect_evidence)
    result = extractor.analyse_request("I need online payments.")
    feature = next(row for row in result["requirements"] if row["description"] == "online payments")
    assert feature["status"] == "Unclear"
    assert feature["classification_status"] == "Confirmed"
    assert feature["quotation"] == "invented quotation"
    assert feature["requires_manual_review"]
    assert not feature["eligible_for_clarity"]
