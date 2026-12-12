"""Extract rule matches and review gaps while retaining original source offsets."""

import json
import re
from pathlib import Path

from .brief_generator import generate_project_review
from .classifier import classify
from .clarity_score import calculate_clarity_score
from .critical_gate import evaluate_critical_gate
from .scope_details import page_count, page_keys, page_parts
from .deadlines import DEADLINE_PATTERN, interpret_deadline, today_ist
from .evidence import verify_requirement


_LIBRARY = json.loads(
    (Path(__file__).resolve().parents[1] / "rules" / "requirements.json")
    .read_text(encoding="utf-8")
)
_RULES = [
    (rule, DEADLINE_PATTERN if rule["id"] == "deadline" else re.compile(rule["pattern"], re.IGNORECASE))
    for rule in _LIBRARY["rules"]
]
_CONTEXT = {
    name: re.compile(pattern, re.IGNORECASE)
    for name, pattern in _LIBRARY["context"].items()
}
# Keep decimals and currency abbreviations intact. Break at contrast and at
# conjunctions that introduce a fresh instruction or change its polarity.
_BOUNDARY = re.compile(
    r"[!?;\r\n]+|(?<!\bRs)(?<!\bMr)(?<!\bMs)\.(?=\s|$)"
    r"|\b(?:but|however)\b"
    r"|\b(?:and|or)\s+(?=(?:I|we|you|the client|the developer|"
    r"no|not|without|exclude|include|add|omit|skip|avoid|drop|remove)\b)",
    re.IGNORECASE,
)
_CONTINUATION = re.compile(
    r"\s*(?:,\s*(?:(?:and|or)\s+)?|(?:and|or)\s+)(?:(?:a|an|the)\s+)?\s*",
    re.IGNORECASE,
)
_TRAILING_HEDGE = re.compile(
    r"(?:,?\s*\bor\b)?\s*[,(-]?\s*(?:maybe|possibly|perhaps|if possible|if needed)\b",
    re.IGNORECASE,
)
_TRAILING_CONNECTOR = re.compile(r"\s*(?:(?:a|an|the|with|for|to|of)\s+)*", re.IGNORECASE)
_PAYMENT_PROVIDER_NAME = re.compile(r"\b(?:Stripe|Razorpay|PayPal|Square)\b", re.IGNORECASE)
_BUDGET_CONTEXT = re.compile(
    r"\b(?:budget|project cost|spend|afford|allocated|"
    r"(?:I|we|(?:the\s+)?client)\s+(?:(?:will|can|could|would)\s+)?pay)\b",
    re.IGNORECASE,
)
_CURRENCY_MARKER = re.compile(
    r"(?:US\$|CA\$|AU\$|S\$|[$€£₹¥]|\b(?:INR|USD|EUR|GBP|CAD|AUD|SGD|AED|JPY|Rs\.?|rupees?)(?!\w))",
    re.IGNORECASE,
)
_NON_PROJECT_COST_WORD = re.compile(
    r"\b(?:hosting|domain|maintenance|support|shipping|fees?|subscription|renewal|"
    r"SEO|ads|monthly|yearly|per\s+month|costing)\b",
    re.IGNORECASE,
)
_TRAILING_NON_PROJECT_COST = re.compile(
    r"^\s*(?:(?:for|on)\s+(?:a\s+|the\s+)?(?:hosting|domain|maintenance|support|shipping|"
    r"fees?|subscription|renewal|SEO|ads)\b|(?:a|per)\s+(?:month|year|booking|user|item)\b|"
    r"(?:monthly|yearly|per\s+month|shipping\s+fee)\b)",
    re.IGNORECASE,
)
_USER_ACTIVITY = re.compile(
    r"\b(?:customers?|users?|guests?|staff|admins?|visitors?)\s+"
    r"(?:(?:can|will|must|should|may)\s+)?"
    r"(?:pay|book|cancel|confirm|approve|receive|wait|respond|register|spend)s?\b",
    re.IGNORECASE,
)
_PROJECT_DELIVERY = re.compile(
    r"\b(?:deadline|deliver(?:ed|y)?|launch|go live|finish|complete|need (?:it|this|that))\b",
    re.IGNORECASE,
)
_OPERATIONAL_TIME = re.compile(
    r"\b(?:(?:customer|order|parcel|service)\s+delivery\b|(?:customer|service|payment|invoice|booking|reservation|subscription|renewal|shipping)"
    r"\s+(?:deadline|dates?|window|period|is due|due|closes?|renews?)|"
    r"(?:bookings?|reservations?|subscriptions?|appointments?)\s+(?:close|open|renew|expire|end))\b",
    re.IGNORECASE,
)
_OPTIONAL_FEATURE = re.compile(r"\s+(?:is|are)\s+optional\b", re.I)
_GENERIC_PRODUCT = re.compile(r"(?:web\s*sites?|apps?|applications?|software|platforms?)", re.I)
_PRODUCT_REFERENCE = re.compile(r"\b(?:the|this|existing|our)\s*$", re.I)
_HYPOTHETICAL = re.compile(r"\b(?:if|when)\s+(?:we|i|you|the client)\s+(?:ever\s+)?(?:need|want|decide|choose|add)\b", re.I)
_TRAILING_DECISION_CONTEXT = {
    "budget": re.compile(
        r"(?:(?:\s*[,:-]\s*|\s+)(?:(?:my|our|the)\s+)?(?:budget|project cost)(?:\s+(?:is|of|for))?|"
        r"(?:\s*[,:-]\s*|\s+)for)\s*[:\-]?\s*$",
        re.IGNORECASE,
    ),
    "deadline": re.compile(
        r"(?:\s*[,:-]\s*|\s+)(?:(?:the)\s+)?deadline(?:\s+is)?\s*[:\-]?\s*$",
        re.IGNORECASE,
    ),
}
_MONEY_ONLY = re.compile(r"^[\s:–-]*$")
_SINGLE_DECISIONS = {"budget", "deadline"}


def _clauses(text):
    start = 0
    for boundary in _BOUNDARY.finditer(text):
        end = boundary.end() if boundary.group().startswith("?") else boundary.start()
        yield start, end
        start = boundary.end()
    yield start, len(text)


def _evidence(text, source_id, start=None, end=None):
    return {
        "quotation": text[start:end] if start is not None else None,
        "source_id": source_id,
        "start": start,
        "end": end,
    }


def _matches(clause):
    matches = [
        (match, rule)
        for rule, pattern in _RULES
        for match in pattern.finditer(clause)
    ]
    # Prefer the more specific span when two rules cover the same wording.
    matches.sort(key=lambda item: (item[0].start(), -len(item[0].group())))
    end = 0
    for match, rule in matches:
        if match.start() >= end:
            yield match, rule
            end = match.end()


def _local_cues(window):
    cues = {
        name: pattern.search(window)
        for name, pattern in _CONTEXT.items()
        if name not in {"filler", "question"}
    }
    # Mask non-exclusion uses without shifting the evidence offsets.
    cues["negation"] = _CONTEXT["negation"].search(
        re.sub(r"\b(?:not\s+(?:only|sure|certain)|no\s+later\s+than)\b",
               lambda match: " " * len(match.group()), window, flags=re.IGNORECASE)
    )
    return {name: match for name, match in cues.items() if match}


def _feature_key(wording):
    return re.sub(r"\bpayments$", "payment", " ".join(wording.casefold().split()))


def _budget_match(match, previous_budget_end=0):
    clause = match.string
    start, end = match.span()
    local_prefix = clause[previous_budget_end:start]
    suffix = clause[end:]
    if _TRAILING_NON_PROJECT_COST.match(suffix):
        return False
    budget_cues = list(_BUDGET_CONTEXT.finditer(clause[previous_budget_end:end]))
    anchor = budget_cues[-1].end() if budget_cues else 0
    between = clause[previous_budget_end + anchor:start] if anchor <= len(local_prefix) else ""
    if _USER_ACTIVITY.search(between):
        return False
    if re.match(r"\s+(?:budget|project cost)\b", suffix, re.IGNORECASE):
        immediate_phrase = re.split(r"[,;]|\b(?:and|with|plus)\b", local_prefix, flags=re.IGNORECASE)[-1]
        return not _NON_PROJECT_COST_WORD.search(immediate_phrase)
    if _NON_PROJECT_COST_WORD.search(between):
        return False
    if budget_cues or previous_budget_end > 0:
        return True
    has_currency = bool(_CURRENCY_MARKER.search(match.group()))
    if not has_currency:
        return False
    if re.search(r"\bfor\s+$", local_prefix, re.IGNORECASE):
        return True
    return bool(_MONEY_ONLY.fullmatch(local_prefix + suffix))


def _deadline_match(match, explicit_project=False):
    clause = match.string
    prefix = clause[:match.start()]
    local = re.split(r",|\band\b", prefix, flags=re.I)[-1]
    suffix = clause[match.end():]
    same_part = re.split(r",|\band\b", suffix, maxsplit=1, flags=re.I)[0]
    context = local + match.group() + same_part
    if _USER_ACTIVITY.search(local) or _OPERATIONAL_TIME.search(context):
        return False
    if re.search(
        r"\b(?:subscriptions?|renewals?|expir(?:es?|y|ation)|maintenance|support|refunds?|"
        r"cancellations?|shipping|invoices?|appointments?)\b", local, re.I,
    ) and not _PROJECT_DELIVERY.search(local):
        return False
    if re.search(r"^\s*(?:for|per)\s+(?:a\s+)?(?:customer|booking|maintenance|subscription)\b", suffix, re.I):
        return False
    wording = match.group()
    return (
        not clause[:match.start()].strip(" :,-") and not suffix.strip(" :,-")
        or bool(_PROJECT_DELIVERY.search(prefix))
        or (explicit_project or re.search(r"\b(?:need|want|require)\b", prefix, re.I))
        and bool(re.match(r"(?:by|before|within|in|no later than)\b", wording, re.I))
        or bool(re.fullmatch(r"ASAP|as soon as possible|quickly|urgently|soon|deadline.*", wording, re.I))
    )


def _is_product_reference(clause, match, rule, requirements):
    return (
        rule["decision"] == "objective"
        and _GENERIC_PRODUCT.fullmatch(match.group())
        and _PRODUCT_REFERENCE.search(clause[:match.start()])
        and any(row.get("project_type") == rule["project_type"]
                and row["status"] == "Confirmed" and row["polarity"] == "inclusion"
                for row in requirements)
    )


_OR = re.compile(r"\s*,?\s*or\s+(?:(?:maybe|possibly|perhaps)\s+)?", re.I)
_REVIEW_FILLER = re.compile(r"^(?:use|launch|(?:the|our|my) project|build a)$", re.I)


def _group_alternatives(rows, text):
    previous = None
    for row in rows:
        kind = row["requirement_kind"]
        if (previous and previous["requirement_kind"] == kind
                and kind in {"budget", "deadline", "payment_provider", "technology"}
                and all(r["polarity"] == "inclusion" and not r.get("delegated") for r in (previous, row))
                and _OR.fullmatch(text[previous["end"]:row["start"]] +
                                  text[row["start"]:row["end"] - len(row["description"])])):
            for candidate in (previous, row):
                candidate.update(status="Unclear", alternative_choice=True,
                                 decision_id=kind, reason="Choose one of the stated alternatives.")
        previous = row


def _reconcile_page_count(rows):
    pages = [row for row in rows if row["requirement_kind"] == "pages"
             and row["status"] == "Confirmed" and row["polarity"] == "inclusion"]
    counts = [row for row in pages if page_count(row["description"]) is not None]
    named = [row for row in pages if page_keys(row["description"])]
    if not counts or not named:
        return
    names = set().union(*(page_keys(row["description"]) for row in named))
    if len(names) == 1 and not all(page_count(row["description"]) == 1 for row in counts):
        return
    for row in [*counts, *named]:
        row["decision_id"] = "pages"
    if any(page_count(row["description"]) != len(names) for row in counts):
        for row in [*counts, *named]:
            row.update(status="Unclear", reason="The stated page count disagrees with the named pages.")
    else:
        for row in counts:
            row["page_count_matched"] = True


def _review_gap(text, source_id, start, end, review, next_decision=None):
    gap = text[start:end]
    if _REVIEW_FILLER.fullmatch(gap.strip(" \t,:-")):
        return
    context_pattern = _TRAILING_DECISION_CONTEXT.get(next_decision)
    if context_pattern:
        trailing_ctx = context_pattern.search(gap)
        if trailing_ctx:
            end = start + trailing_ctx.start()
            gap = text[start:end]
    if _REVIEW_FILLER.fullmatch(gap.strip(" \t,:-")):
        return
    # Retain the original gap in output. Remove filler only when checking if
    # any usable words remain in the gap.
    if not re.search(r"\w", _CONTEXT["filler"].sub("", gap)):
        return
    leading = len(gap) - len(gap.lstrip(" \t,:-"))
    trailing = len(gap.rstrip(" \t,:-"))
    if leading >= trailing:
        return
    review.append({
        "status": "Not analysed — requires manual review",
        **_evidence(text, source_id, start + leading, start + trailing),
    })


def extract_request(text: str, source_id: str = "client_request", *, today=today_ist) -> dict:
    """Extract JSON-ready requirements and review spans for one intact source.

    Offsets are zero-based Python character indices with an exclusive end.
    Missing decisions have null evidence and null polarity.
    """
    if not isinstance(text, str):
        raise TypeError("Client request must be a string.")
    if not text.strip():
        raise ValueError("Client request must not be blank.")
    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("Source identifier must be a non-empty string.")

    reference_date = today()
    requirements = []
    review = []
    seen = set()
    project_types = set()
    by_feature = {}

    for clause_start, clause_end in _clauses(text):
        clause = text[clause_start:clause_end]
        matches = []
        previous_budget_end = 0
        clause_matches = list(_matches(clause))
        project_mentioned = any(rule["decision"] == "objective" for _, rule in clause_matches)
        for match, rule in clause_matches:
            if rule["decision"] == "budget":
                if not _budget_match(match, previous_budget_end):
                    continue
                previous_budget_end = match.end()
            elif rule["decision"] == "deadline" and not _deadline_match(match, project_mentioned):
                continue
            if rule["id"] == "payments" and match.group().lower() in {"payment", "payments"} and not (
                re.search(r"\b(?:no|not|without|exclude|accept|add|include|support|enable|need|want|with)\b",
                          clause[:match.start()], re.I)
            ):
                continue
            if rule["id"] == "technology_choice" and not (
                clause.strip(" ,:").casefold() == match.group().casefold()
                or re.search(r"\b(?:use|choose|select|with|stack|framework|prefer)\b", clause[:match.start()], re.I)
                or re.match(r"\s+or\s+(?:(?:maybe|possibly|perhaps)\s+)?(?:React|Vue|Angular|Svelte|Django|Flask|Laravel)\b",
                            clause[match.end():], re.I)
                or matches and matches[-1][1]["id"] == "technology_choice"
                and _OR.fullmatch(clause[matches[-1][0].end():match.start()])
            ):
                continue
            if not _is_product_reference(clause, match, rule, requirements):
                matches.append((match, rule))
        previous_end = 0
        context_start = 0
        previous_decision = None
        list_cues = {}
        question = bool(_CONTEXT["question"].search(clause))
        for index, (match, rule) in enumerate(matches):
            start, end = match.span()
            following_start = matches[index + 1][0].start() if index + 1 < len(matches) else len(clause)
            cues = {
                name: context_start + cue.start()
                for name, cue in _local_cues(clause[context_start:end]).items()
            }
            # Reuse the first cue positions for coordinated items without rescanning the list.
            gap = clause[context_start:start]
            if _CONTINUATION.fullmatch(gap):
                explicit_inclusion = re.match(r"(?:use|integrate|include|add|prefer)\b", match.group(), re.IGNORECASE)
                for cue_name, cue_pos in list_cues.items():
                    if cue_name == "negation" and (
                        explicit_inclusion or ("," in gap and previous_decision != rule["decision"])
                    ):
                        continue
                    cues.setdefault(cue_name, cue_pos)
            list_cues = cues.copy()
            # A design adjective before a project type is a separate decision.
            if rule["decision"] == "objective":
                cues.pop("vagueness", None)
            hypothetical = _HYPOTHETICAL.search(clause[:start])
            if hypothetical:
                cues.setdefault("uncertainty", hypothetical.start())
            if question:
                cues["question"] = True
            suffix = clause[end:following_start]
            trailing_cue = _TRAILING_HEDGE.match(suffix)
            # A trailing hedge belongs to this match at clause end, or when non-filler text separates it from the next match.
            if trailing_cue and (
                index == len(matches) - 1
                or not _TRAILING_CONNECTOR.fullmatch(suffix[trailing_cue.end():])
            ):
                cues.setdefault("uncertainty", end)
                end += trailing_cue.end()

            optional = _OPTIONAL_FEATURE.match(suffix) if rule["decision"] == "features" else None
            if optional:
                cues.setdefault("uncertainty", end)
                end += optional.end()
            if rule["decision"] == "design" and not rule.get("delegated"):
                cues.setdefault("vagueness", start)
            exclusion = "negation" in cues
            status, reason = classify(set(cues), exclusion)
            evidence_start = min(start, cues.get("negation", start), cues.get("uncertainty", start))
            evidence_end = end
            if question and re.fullmatch(r"\s*\?", clause[end:]):
                evidence_end = len(clause)
            requirement = {
                "category": _LIBRARY["categories"][rule["decision"]],
                "requirement_kind": rule["decision"],
                "rule_id": rule["id"],
                "description": match.group(),
                "status": status,
                "polarity": "exclusion" if exclusion else "inclusion",
                "reason": reason,
                **_evidence(text, source_id, clause_start + evidence_start, clause_start + evidence_end),
            }
            if rule["decision"] == "pages":
                prefix, separator, names = match.group().partition(":")
                if separator:
                    names = names.strip()
                    count = page_count(prefix)
                    if count is None:
                        count = (
                            int(prefix.split("-")[0]) if re.fullmatch(r"\d{1,4}-page website", prefix, re.I) else None
                        )
                    requirement["description"] = names
                    if count is not None and count != len(page_keys(names)):
                        requirement.update(status="Unclear", reason=f"The stated page count ({count}) disagrees with the named pages.")
                    elif len(page_parts(names)) != len(page_keys(names)):
                        requirement.update(status="Unclear", reason="The page list contains duplicate names.")
            if rule["decision"] == "technology" and not rule.get("delegated"):
                requirement["decision_id"] = "technology"
                requirement["decision_value"] = match.group()
            if rule["decision"] == "deadline":
                timing = interpret_deadline(match.group(), reference_date)
                requirement["deadline_kind"] = timing.kind
                if timing.reason and (status == "Confirmed" or not exclusion and not question):
                    requirement.update(status="Unclear", reason=timing.reason)
                if timing.detail:
                    requirement["unresolved_detail"] = timing.detail
                if timing.value:
                    requirement["decision_value"] = timing.value
            if rule["decision"] == "design" and status == "Unclear" and exclusion is False and set(cues) <= {"vagueness"}:
                requirement["stated_preference"] = True
            if rule.get("delegated") and not exclusion and status == "Confirmed":
                requirement["delegated"] = True
                requirement["decision_id"] = rule["decision"]
            requirements.append(requirement)
            if "project_type" in rule:
                requirement["project_type"] = rule["project_type"]
            if rule["decision"] in _SINGLE_DECISIONS:
                requirement["decision_id"] = rule["decision"]
                if rule["decision"] == "budget":
                    requirement["decision_value"] = match.group()
            if rule["decision"] == "features":
                if status == "Unclear" and "uncertainty" in cues and not exclusion:
                    requirement["tentative_feature"] = True
                key = _feature_key(match.group())
                if rule["id"] == "payments" and key in {
                    "any payment system", "payment system", "payment facility", "payment gateway",
                    "payment option", "online payment option", "online payment facility", "online payment system",
                    "online payment gateway", "accept payments", "accept online payments",
                }:
                    key = "online payment"
                if rule["id"] == "login" and key == "secure login":
                    key = "login"
                if rule["id"] == "booking" and re.search(r"book tables?", key):
                    key = "online table booking"
                requirement["decision_id"] = f"feature:{key}"
                by_feature.setdefault(key, []).append(requirement)
            if rule["decision"] == "payment_provider":
                provider = _PAYMENT_PROVIDER_NAME.search(match.group())
                if provider:
                    key = provider.group().casefold()
                    requirement["decision_id"] = f"payment_provider:{key}"
                    requirement["decision_value"] = provider.group()
                    by_feature.setdefault(f"payment_provider:{key}", []).append(requirement)
            if not exclusion:
                seen.add(rule["decision"])
                if "project_type" in rule:
                    project_types.add(rule["project_type"])

            _review_gap(text, source_id, clause_start + previous_end,
                        clause_start + max(previous_end, evidence_start), review, rule["decision"])
            previous_end = evidence_end
            if rule["decision"] != "design":
                context_start = end
                previous_decision = rule["decision"]

        _review_gap(text, source_id, clause_start + previous_end, clause_end, review)

    if sum(row["requirement_kind"] == "objective" and row["polarity"] == "inclusion"
           for row in requirements) <= 1:
        _reconcile_page_count(requirements)
    _group_alternatives(requirements, text)

    # Urgency adds no separate unresolved decision when a concrete deadline is stated.
    if any(row.get("deadline_kind") in {"specified", "duration"} and row["status"] == "Confirmed"
           and row["polarity"] == "inclusion" for row in requirements):
        requirements = [row for row in requirements if row.get("deadline_kind") != "urgency"]

    for group in by_feature.values():
        confirmed = [item for item in group if item["status"] == "Confirmed"]
        if len({item["polarity"] for item in confirmed}) > 1:
            for item in confirmed:
                item["status"] = "Unclear"
                item["reason"] = "The request contains both an inclusion and an exclusion for this feature."

    missing = dict(_LIBRARY["missing"]["common"])
    for project_type in sorted(project_types):
        missing.update(_LIBRARY["missing"][project_type])
    for decision, description in missing.items():
        if decision not in seen:
            requirements.append({
                "category": _LIBRARY["categories"][decision],
                "decision_id": decision,
                "description": description,
                "status": "Missing",
                "polarity": None,
                "reason": "No matching inclusion was found for this decision.",
                **_evidence(text, source_id),
            })

    for number, requirement in enumerate(requirements, start=1):
        requirement["id"] = f"req-{number:03d}"
    sources = {source_id: text}
    verified = [verify_requirement(requirement, sources) for requirement in requirements]
    return {
        "source_id": source_id,
        "original_request": text,
        "requirements": verified,
        "manual_review": review,
    }


def refresh_analysis(analysis: dict, latest=None) -> dict:
    """Rebuild derived views from current verified requirements."""
    rows = analysis["requirements"]
    score = calculate_clarity_score(rows)
    current = score["overall_percentage"]
    gate = evaluate_critical_gate(rows)
    timeline = analysis.get("clarity_timeline", [])
    initial = timeline[0]["clarity_percentage"] if timeline else current
    point = {
        "entry_id": latest["id"] if latest else None,
        "label": latest["target"]["label"] if latest else "Initial analysis",
        "outcome": latest["outcome"] if latest else "Initial",
        "clarity_percentage": current,
        "gate_status": gate["status"],
        "resolved_count": gate["resolved_count"],
        "total_applicable": gate["total_applicable"],
    }
    updated = {
        **analysis,
        "clarity_score": score,
        "critical_gate": gate,
        "clarity_timeline": [*timeline, point] if latest or not timeline else timeline,
        "clarity_progress": {
            "initial_percentage": initial,
            "current_percentage": current,
            "difference_points": round(current - initial, 2),
        },
    }
    return {**updated, **generate_project_review(updated)}


def analyse_request(text: str, source_id: str = "client_request", *, today=today_ist) -> dict:
    return refresh_analysis({
        **extract_request(text, source_id, today=today),
        "sources": {source_id: text},
        "clarification_history": [],
        "historical_requirements": [],
    })
