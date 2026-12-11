import json

import pytest

from engine.extractor import analyse_request


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        # Clear requests.
        ("Build a restaurant website with online table booking.",
         [("restaurant website", "Confirmed", "inclusion"),
          ("online table booking", "Confirmed", "inclusion")]),
        ("Build an inventory app with user login and PDF exports.",
         [("inventory app", "Confirmed", "inclusion"),
          ("user login", "Confirmed", "inclusion"),
          ("PDF exports", "Confirmed", "inclusion")]),
        ("Budget is ₹15,000. Deliver by December 13, 2026.",
         [("₹15,000", "Confirmed", "inclusion"),
          ("by December 13, 2026", "Confirmed", "inclusion")]),
        ("Budget: USD 2,500.50; deliver within three weeks.",
         [("USD 2,500.50", "Confirmed", "inclusion"),
          ("within three weeks", "Confirmed", "inclusion")]),
        ("We will provide the content. You will handle hosting. Pages must load in under 2 seconds.",
         [("We will provide the content", "Confirmed", "inclusion"),
          ("You will handle hosting", "Confirmed", "inclusion"),
          ("Pages must load in under 2 seconds", "Confirmed", "inclusion")]),
        # Vague requests.
        ("Build a modern restaurant website. I need it ASAP.",
         [("modern", "Unclear", "inclusion"), ("restaurant website", "Confirmed", "inclusion"),
          ("ASAP", "Unclear", "inclusion")]),
        ("Make a simple app, possibly with online payments.",
         [("simple", "Unclear", "inclusion"), ("app", "Confirmed", "inclusion"),
          ("online payments", "Unclear", "inclusion")]),
        ("The website should look attractive. Deliver it quickly.",
         [("website", "Confirmed", "inclusion"), ("attractive", "Unclear", "inclusion"),
          ("quickly", "Unclear", "inclusion")]),
        ("My budget is around €800.",
         [("€800", "Unclear", "inclusion")]),
        ("Deadline is TBD. Budget is flexible.",
         [("Deadline is TBD", "Unclear", "inclusion"),
          ("Budget is flexible", "Unclear", "inclusion")]),
        # Negation, uncertainty and contradictions.
        ("I don't need online payments.", [("online payments", "Confirmed", "exclusion")]),
        ("Maybe add online payments and user login.",
         [("online payments", "Unclear", "inclusion"),
          ("user login", "Unclear", "inclusion")]),
        ("No online payments or user login, but include a contact form.",
         [("online payments", "Confirmed", "exclusion"),
          ("user login", "Confirmed", "exclusion"),
          ("contact form", "Confirmed", "inclusion")]),
        ("I need online payments. I do not need online payments.",
         [("online payments", "Unclear", "inclusion"),
          ("online payments", "Unclear", "exclusion")]),
        ("Could we add an admin dashboard? Not only user login but also notifications.",
         [("admin dashboard", "Unclear", "inclusion"),
          ("user login", "Confirmed", "inclusion"),
          ("notifications", "Confirmed", "inclusion")]),
    ],
)
def test_labelled_requests(request_text, expected):
    result = analyse_request(request_text)
    extracted = [
        (row["description"], row["status"], row["polarity"])
        for row in result["requirements"]
        if row["status"] != "Missing"
    ]
    assert extracted == expected


def test_missing_decisions_depend_on_project_type():
    website = analyse_request("Build a modern restaurant website with online table booking.")
    missing = [row for row in website["requirements"] if row["status"] == "Missing"]
    assert {"Page scope", "Content responsibility", "Acceptance criteria"} <= {
        row["description"] for row in missing
    }
    assert all(row["quotation"] is row["start"] is row["end"] is row["polarity"] is None
               for row in missing)
    software = analyse_request("Build an app.")
    software_missing = {row["description"] for row in software["requirements"]
                        if row["status"] == "Missing"}
    assert "Software deliverables" in software_missing
    assert "Page scope" not in software_missing
    assert "Content responsibility" not in software_missing


def test_example_and_confirmed_budget_preserve_source():
    text = ("Build a modern restaurant website with online table booking. "
            "My budget is ₹15,000. I need it ASAP.")
    result = analyse_request(text)
    assert result["manual_review"] == []
    assert [(row["description"], row["status"]) for row in result["requirements"][:5]] == [
        ("modern", "Unclear"),
        ("restaurant website", "Confirmed"),
        ("online table booking", "Confirmed"),
        ("₹15,000", "Confirmed"),
        ("ASAP", "Unclear"),
    ]


def test_clear_request_covers_all_seven_categories():
    result = analyse_request(
        "Build a website with a homepage and search bar. Budget is GBP 900. "
        "Deliver no later than 2026-12-13. The client will provide the content. "
        "The developer will manage hosting. Pages must load within 2 seconds."
    )
    assert {row["category"] for row in result["requirements"] if row["status"] == "Confirmed"} == {
        "Project objective", "Scope and deliverables", "Functional requirements", "Deadline",
        "Budget", "Responsibilities", "Acceptance criteria",
    }
    assert all(row["polarity"] == "inclusion" for row in result["requirements"])


def test_partial_matches_preserve_unrecognised_text_and_exact_offsets():
    original = "  🍽️ Build a website with online table booking and encode recipes into QR art.\r\nBudget: ₹15,000.  "
    result = analyse_request(original, source_id="email-1")
    assert result["original_request"] == original
    review = result["manual_review"]
    assert any("encode recipes into QR art" in item["quotation"] for item in review)
    assert all(item["status"] == "Not analysed — requires manual review" for item in review)
    rows = result["requirements"]
    assert len({row["id"] for row in rows}) == len(rows)
    for item in rows + review:
        assert item["source_id"] == "email-1"
        if item["quotation"] is not None:
            assert 0 <= item["start"] < item["end"] <= len(original)
            assert original[item["start"]:item["end"]] == item["quotation"]
    booking = next(row for row in rows if row["description"] == "online table booking")
    assert booking["start"] == original.index("online table booking")
    assert json.loads(json.dumps(result)) == result


def test_unrecognised_project_text_and_product_price_require_review():
    result = analyse_request("Encode recipes into QR art. Add a $5 shipping fee.")
    assert [item["quotation"] for item in result["manual_review"]] == [
        "Encode recipes into QR art", "Add a $5 shipping fee"
    ]
    assert all(row["status"] == "Missing" for row in result["requirements"])


@pytest.mark.parametrize("text", ["", " \n\t"])
def test_blank_text_is_invalid(text):
    with pytest.raises(ValueError):
        analyse_request(text)


@pytest.mark.parametrize("text", [None, 23, ["Build a website"]])
def test_non_string_text_is_invalid(text):
    with pytest.raises(TypeError):
        analyse_request(text)


def test_blank_source_identifier_is_invalid():
    with pytest.raises(ValueError):
        analyse_request("Build a website.", " ")


def test_numeric_lists_keep_the_whole_currency_amount_and_do_not_invent_a_budget():
    numbers = ",".join(["1"] * 4500)
    result = analyse_request(numbers + ". Budget: 1,15,000 INR.")
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["quotation"] == "1,15,000 INR"
    assert result["manual_review"][0]["quotation"] == numbers


def test_long_coordinated_list_keeps_the_first_cue_and_deduplicates_scoring():
    request_text = "Maybe add " + " and ".join(["online payments"] * 120) + " or a contact form, possibly."
    result = analyse_request(request_text)
    features = [row for row in result["requirements"] if row["category"] == "Functional requirements"]
    assert len(features) == 121
    assert all(row["status"] == "Unclear" and row["start"] == 0 for row in features)
    assert features[-1]["quotation"] == request_text[:-1]
    assert len(result["clarity_score"]["categories"]["Functional requirements"]["decisions"]) == 2


@pytest.mark.parametrize(
    ("request_text", "expected", "expected_review"),
    [
        ("I want online payments, actually skip Razorpay",
         [("online payments", "Confirmed", "inclusion"),
          ("Razorpay", "Confirmed", "exclusion")], []),
        ("Use Stripe for online payments, actually skip Stripe.",
         [("Use Stripe for online payments", "Unclear", "inclusion"),
          ("Stripe", "Unclear", "exclusion")], []),
        ("No Stripe, use PayPal for online payments.",
         [("Stripe", "Confirmed", "exclusion"),
          ("use PayPal for online payments", "Confirmed", "inclusion")], []),
        ("Build a website with online payments, not Stripe, and user login.",
         [("website", "Confirmed", "inclusion"),
          ("online payments", "Confirmed", "inclusion"),
          ("Stripe", "Confirmed", "exclusion"),
          ("user login", "Confirmed", "inclusion")], []),
        ("No mobile app needed",
         [("mobile app", "Confirmed", "exclusion")], []),
        ("Build a restaurant website with online table booking, skip online payments.",
         [("restaurant website", "Confirmed", "inclusion"),
          ("online table booking", "Confirmed", "inclusion"),
          ("online payments", "Confirmed", "exclusion")], []),
        ("We want user login, avoid live chat.",
         [("user login", "Confirmed", "inclusion"),
          ("live chat", "Confirmed", "exclusion")], []),
        ("Build a website with a homepage, skip the blog page.",
         [("website", "Confirmed", "inclusion"),
          ("homepage", "Confirmed", "inclusion"),
          ("blog page", "Confirmed", "exclusion")], []),
        ("Budget is Rs. 15,000, maybe 20,000",
         [("Rs. 15,000", "Unclear", "inclusion")], ["20,000"]),
        ("Budget is Rs. 15,000, maybe 20,000, and deliver within 3 weeks.",
         [("Rs. 15,000", "Unclear", "inclusion"),
          ("within 3 weeks", "Confirmed", "inclusion")], ["20,000, and deliver"]),
        ("Deliver by 2026-12-20 or maybe 2026-12-25.",
         [("by 2026-12-20", "Confirmed", "inclusion"), ("2026-12-25", "Unclear", "inclusion")], []),
    ],
)
def test_compound_negations_and_hedged_alternatives(request_text, expected, expected_review):
    result = analyse_request(request_text)
    extracted = [
        (row["description"], row["status"], row["polarity"])
        for row in result["requirements"]
        if row["status"] != "Missing"
    ]
    assert extracted == expected
    assert [item["quotation"] for item in result["manual_review"]] == expected_review


def test_markup_and_email_angles_stay_verbatim_in_manual_review():
    text = "Contact <client@domain.com> or <script>alert(1)</script> for details."
    result = analyse_request(text)
    assert result["original_request"] == text
    assert [item["quotation"] for item in result["manual_review"]] == [
        "Contact <client@domain.com> or <script>alert(1)</script> for details"
    ]
    item = result["manual_review"][0]
    assert text[item["start"]:item["end"]] == item["quotation"]
