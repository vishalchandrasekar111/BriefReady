"""Generalisation fixtures authored before implementing the new rules."""

from datetime import date
import re

import pytest

from engine.extractor import analyse_request

# A plus sign labels explicit inclusion, a minus sign labels explicit exclusion.
# The gate expectation is deliberately narrow: pass, block, or review profile.
CASES = [
 ("Launch an e-commerce website with product search and a shopping cart.", "+product search,+shopping cart", "pass"),
 ("Create a portfolio website. Add an enquiry form. Deadline: 30.12.2026.", "+enquiry form,+30.12.2026", "pass"),
 ("Need a gym website; members can book appointments.", "+gym website,+book appointments", "block"),
 ("Build a fitness website for my studio. No online payments. Include a contact form.", "+fitness website,-online payments,+contact form", "pass"),
 ("Build an educational website with student registration and a blog page.", "+educational website,+student registration,+blog page", "pass"),
 ("Healthcare appointment website, user login and appointment scheduling.", "+healthcare appointment website,+user login,+appointment scheduling", "pass"),
 ("Create a business landing page with a contact form, pls.", "+business landing page,+contact form", "pass"),
 ("Build a hotel website with room reservations. Bookings are automatically confirmed.", "+room reservations,+Bookings are automatically confirmed", "pass"),
 ("Develop a travel website with search and filtering. My budget is EUR 3,200.", "+travel website,+search,+filtering,+EUR 3,200", "pass"),
 ("Build an event management website with registration and email notifications.", "+event management website,+registration,+email notifications", "pass"),
 ("Build an inventory management application; inventory tracking and CSV exports.", "+inventory management application,+inventory tracking,+CSV exports", "pass"),
 ("Create a hospital management system with role-based access.", "+hospital management system,+role-based access", "pass"),
 ("Library management system with full-text search and PDF exports.", "+library management system,+full-text search,+PDF exports", "pass"),
 ("Build a student management application supporting profile management.", "+student management application,+profile management", "pass"),
 ("Build billing software with invoice generation. We can pay INR 55000.", "+billing software,+invoice generation,+INR 55000", "pass"),
 ("Build invoicing software with recurring invoices. No PayPal.", "+invoicing software,+recurring invoices,-PayPal", "pass"),
 ("Build employee management software with reports and role-based access.", "+employee management software,+reports,+role-based access", "pass"),
 ("Develop a task management application with scheduling and push notifications.", "+task management application,+scheduling,+push notifications", "pass"),
 ("Create a mobile application with secure login and file uploads.", "+mobile application,+secure login,+file uploads", "pass"),
 ("Build a data dashboard with analytics and CSV exports.", "+data dashboard,+analytics,+CSV exports", "pass"),
 ("Develop custom business software with an admin dashboard.", "+custom business software,+admin dashboard", "pass"),
 ("A fast business website with a contact form. Need it done in 2 weeks.", "+contact form,+in 2 weeks", "pass"),
 ("Make a simple library management system with registration.", "+library management system,+registration", "pass"),
 ("Build a professional-looking company website with a contact form.", "+company website,+contact form", "pass"),
 ("A mobile-friendly portfolio website. Include contact forms.", "+mobile-friendly,+contact forms", "pass"),
 ("Build a hotel website, a contact form, and no payments. Choose a suitable technology stack.", "+hotel website,-payments,+Choose a suitable technology stack", "pass"),
 ("Build a retail website with a contact form. Launch by 12/30/2026.", "+retail website,+12/30/2026", "pass"),
 ("Build an accounting application with reports. Need it next week.", "+accounting application,+reports", "block"),
 ("Build a gym website with a contact form. Need it with 10 days.", "+gym website,+contact form", "block"),
 ("Build a portfolio website with a contact form. Delivery should be in 10 days.", "+contact form,+in 10 days", "pass"),
 ("Build a portfolio website with a contact form. Maintenance lasts 2 months.", "+portfolio website,+contact form", "pass"),
 ("Build a business website with a contact form. Subscriptions expire on 30.12.2026.", "+business website,+contact form", "pass"),
 ("🧾 Build billing software with PDF exports. Hosting costs $15 per month; project budget is $500.", "+billing software,+PDF exports,+$500", "pass"),
 ("Build an e-commerce website with shopping carts. Budget is ₹45,000 or ₹55,000.", "+e-commerce website,+shopping carts", "block"),
 ("Build a company website with login. Add login. No login.", "+company website", "block"),
 ("Build a school website with a contact form. Maybe add online payments.", "+school website,+contact form", "pass"),
 ("BUILD A PORTFOLIO WEBSITE WITH A CONTACT FORM! You can decide the page structure.", "+PORTFOLIO WEBSITE,+CONTACT FORM,+You can decide the page structure", "pass"),
 ("Build a company website and a mobile application with push notifications.", "+company website,+mobile application,+push notifications", "review"),
 ("Move an old leather binding to a museum display.", "", "review"),
 ("Build a restaurant website with a contact form. The QR plaque should use embossed Braille.", "+restaurant website,+contact form", "pass"),
]

def review(case):
    text, expectations, expected_gate = case
    result = analyse_request(text, today=lambda: date(2026, 12, 11))
    positives = {row["description"] for section in result["project_brief"]["categories"].values()
                 for row in section["confirmed_requirements"]}
    negatives = {row["description"] for row in result["project_brief"]["confirmed_exclusions"]}
    gate = result["critical_gate"]
    actual_gate = "review" if gate["requires_manual_review"] else "pass" if gate["status"] == "Passed" else "block"
    verified = all(text[r["start"]:r["end"]] == r["quotation"] and
                   r["evidence_verification"]["status"] == "Verified"
                   for r in result["requirements"] if r["status"] != "Missing")
    missing = [x for x in re.split(r",(?=[+-])", expectations) if x and not any(
        x[1:].casefold() in word.casefold() for word in (positives if x[0] == "+" else negatives))]
    return result, positives, negatives, actual_gate, verified, missing

@pytest.mark.parametrize("case", [
    pytest.param(case, id=f"G{i:02d}", marks=pytest.mark.xfail(
        reason="A generic mobile product with login and uploads still asks for a business purpose.", strict=True
    )) if i == 19 else pytest.param(case, id=f"G{i:02d}")
    for i, case in enumerate(CASES, 1)
])
def test_generalisation_fixture(case):
    _, _, _, gate, evidence, missing = review(case)
    assert not missing and gate == case[2] and evidence, (missing, gate, evidence)
