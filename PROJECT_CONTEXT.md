# BriefReady — Master Project Context (Team Akatsuki)

> **Purpose of this file:** Drop this file in the root of the repository (or attach it at the start of a new chat in **Antigravity** or **Claude**) so the AI immediately understands the entire architecture, design rules, and roadmap without re-reading every file or wasting tokens.

---

## 1. Project Overview & Core Philosophy
* **Product Name:** BriefReady (Hackathon Team: **Akatsuki** — Rudra R & Vishal C)
* **Problem Solved:** Freelancers and small dev teams receive vague client requests (e.g., *"Build a modern restaurant website ASAP"*). Guessing unstated details leads to scope creep, rework, and expectation mismatches.
* **Core Solution:** A deterministic, pre-development **requirement clarification workbench** that parses unstructured client requests, verifies exact source quotes, calculates an explainable weighted clarity score, enforces a Critical Requirement Gate, and guides iterative client clarification into an editable project brief.
* **Non-Negotiable Design Principles:**
  1. **Verify, Don't Assume:** Every `Confirmed` or `Unclear` item must have an exact quote + `start`/`end` character offsets verified against the source text.
  2. **API-Independent Core:** Runs 100% deterministically with Python regex/rules and JSON configs. Zero database, zero user accounts, and **no external LLM API key required** for core functionality.
  3. **Human-in-the-Loop:** Suggested clarification options are strictly separated from confirmed client answers. Selecting a suggestion never increases the clarity score; only explicit client-confirmed answers update records and scores.
  4. **Preserve Provenance & Uncertainty:** Unresolved items remain visibly marked `"To be confirmed"` in the brief. Updating an item preserves its prior evidence trail.

---

## 2. Tech Stack & Repository Map
* **Backend:** Python 3, Flask (`app.py`), standard library `re` and `json`. In-memory request processing only (no server-side DB persistence).
* **Frontend:** Vanilla HTML5, CSS3, ES6+ JavaScript (`templates/index.html`, `static/style.css`, `static/script.js`), plus ES module `static/workspace_storage.mjs` for browser `localStorage` persistence.
* **Testing:** `pytest` for Python logic/APIs (`tests/test_*.py`) and Node/JS tests (`tests/test_workspace_storage.mjs`).

### Directory & File Responsibilities
```text
BriefReady/
├── app.py                          # Flask entry point & REST endpoints (analyse, clarify, restore)
├── requirements.txt                # Minimal Python dependencies (Flask, pytest, etc.)
├── AGENTS.md                       # Agent/contributor workflow rules (check alongside this file)
├── PROJECT_CONTEXT.md              # This master handoff & context document
├── rules/
│   ├── requirements.json           # Deterministic regex/keyword patterns, categories, weights & critical flags
│   └── clarification_options.json  # Question templates & labelled non-client suggestions per missing/unclear field
├── engine/
│   ├── __init__.py
│   ├── extractor.py                # Extracts candidate requirement items & raw text spans from client input
│   ├── classifier.py               # Classifies items into Confirmed / Unclear / Missing (handles negation/uncertainty)
│   ├── evidence.py                 # Validates exact quotes against source text & computes character offsets
│   ├── clarity_score.py            # Computes weighted score (Confirmed=1.0, Unclear=0.5, Missing=0.0)
│   ├── critical_gate.py            # Independent check of mandatory fields per project type regardless of score
│   ├── clarification.py            # Generates prioritised clarification questions & suggested options
│   ├── clarification_updates.py    # Applies confirmed client answers, preserves provenance & recalculates state
│   └── brief_generator.py          # Compiles editable brief, confirmed-only checklist, and open questions
├── templates/
│   └── index.html                  # Single-page workbench UI
├── static/
│   ├── style.css                   # Responsive layout, cards, badges, highlight styles
│   ├── script.js                   # Frontend state, API calls, click-to-highlight DOM rendering, brief editing
│   └── workspace_storage.mjs       # Browser localStorage save/restore/clear logic
├── tests/                          # Automated unit & integration tests (Pytest + JS storage tests)
└── docs/                           # deployment.md, testing_report.md, manual_test_checklist.md
```

---

## 3. Core Processing Pipeline & Scoring Rules

1. **Extract & Verify (`extractor.py` → `evidence.py`):**
   * Matches patterns from `rules/requirements.json`.
   * Validates that `evidence` exists verbatim in `original_request` and records exact `start` / `end` character indices.
   * Tracks unmatched text segments so nothing is silently discarded.
2. **Classify (`classifier.py`):**
   * `Confirmed` (weight multiplier `1.0`): Explicit, unambiguous requirement with verified source quote.
   * `Unclear` (weight multiplier `0.5`): Subjective, partial, or hedged wording (e.g., *"modern"*, *"ASAP"*, *"maybe booking"*).
   * `Missing` (weight multiplier `0.0`): Expected category for the project type with no source evidence.
   * Negations (e.g., *"no online payments"*) must be treated as explicit exclusions, not confirmed deliverables.
3. **Weighted Clarity Score (`clarity_score.py`):**
   * Standard category weights (sum = `100%`):
     * `Project objective`: `15%`
     * `Scope / deliverables`: `25%`
     * `Functional requirements`: `20%`
     * `Deadline`: `10%`
     * `Budget`: `10%`
     * `Responsibilities`: `10%`
     * `Acceptance criteria`: `10%`
   * Threshold guidance: `< 60%` = Major clarification needed; `>= 60%` = Detailed draft + targeted clarification.
4. **Critical Requirement Gate (`critical_gate.py`):**
   * Evaluates fixed critical fields from `rules/requirements.json` (e.g., scope/pages, core functionality, deadline, content owner) **independently of the numeric score**.
   * Even an `80%` clarity score fails the gate if a critical field is `Unclear` or `Missing`. Failing the gate warns the user but never blocks copying or editing a draft.

---

## 4. Current Status & Planned Upgrades (Roadmap)
* **Completed (MVP):** Full 6-stage deterministic pipeline, manual answer confirmation & score recalculation, click-to-highlight evidence, local storage persistence, and 12 automated test files.
* **Active Priorities for Polish & Differentiation:**
  1. **Bug Audit & Hardening:** Ensure zero offset drift on multi-line/Unicode text, safe overlapping highlight rendering, XSS sanitization, and clean handling of negations/contradictions.
  2. **UI Elevation:** Sticky split-pane workbench (Source Text left, Review & Gauge right), SVG radial clarity progress ring, high-contrast Critical Gate badge, before/after diff highlight on updates, and 1-click demo presets.
  3. **Top 3 Standout Enhancements:**
     * *Zero-Backend Client Clarification Link:* Encode open questions into a compressed URL hash (`#clarify=...`) so clients can fill out a clean mini-form without a database and generate a structured reply block to paste back.
     * *Smart Reply Parser + Conflict Detector:* Parse raw pasted client replies in `clarification_updates.py` and flag contradictions against previously confirmed requirements instead of silently overwriting them.
     * *Scope Risk Flags & Sign-Off Export:* Attach business risk warnings to unresolved critical items and export a structured Markdown/Print-PDF scope document separating **Confirmed Deliverables**, **Confirmed Exclusions**, and **Pending Decisions**.

---

## 5. Instructions for AI Assistants Working on This Repo
* **Keep the architecture lightweight:** Do not introduce databases, authentication, or mandatory external APIs.
* **Preserve deterministic guarantees:** Any new extraction or reply-parsing logic must preserve source quotes, provenance, and exact math in `clarity_score.py`.
* **Test discipline:** Whenever modifying `engine/`, `rules/`, or `static/workspace_storage.mjs`, run `pytest` and JS tests and update/add corresponding test cases in `tests/`.