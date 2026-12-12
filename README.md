# BriefReady

**Turn ambiguous client requests into evidence-backed, actionable project briefs.**

Built by **Team Akatsuki** for the CodeEncoders Hackathon — Round 2.

[Live application](https://briefready-zlm9.onrender.com/) · [Source repository](https://github.com/vishalchandrasekar111/BriefReady)

> Release status (10 December 2026): the Render demo responds over HTTPS and local release-candidate tests passed. Independent team testing and full hosted browser sign-off remain pending.

## Contents

- [Problem and solution](#problem-and-solution)
- [Core innovations](#core-innovations)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Application workflow](#application-workflow)
- [Algorithms](#algorithms)
- [Worked demonstration](#worked-demonstration)
- [API](#api)
- [Repository structure](#repository-structure)
- [Run locally](#run-locally)
- [Testing and performance](#testing-and-performance)
- [Deployment](#deployment)
- [Security and privacy](#security-and-privacy)
- [Development history](#development-history)
- [Limitations and future work](#limitations-and-future-work)
- [Team and AI assistance](#team-and-ai-assistance)

## Problem and solution

Freelancers, developers and small software teams often receive incomplete client requests containing ambiguous language, missing decisions and contradictory expectations. Starting implementation from such a request can lead to rework, scope creep, inaccurate estimates and disagreements over deliverables.

For example, a client might say:

> Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.

The request states a product, a feature and a budget, but does not establish the page list, booking workflow, content responsibilities, exact deadline or acceptance criteria.

BriefReady turns website and software development requests into a structured review. It extracts requirements using deterministic rules, distinguishes confirmed information from unresolved decisions, verifies source quotations, calculates a weighted clarity score, identifies critical blockers and generates a brief and clarification questions. Users can record answers actually supplied or approved by their client and repeat the analysis as the project becomes better defined.

**Design principle:** never present an assumption or suggested answer as a confirmed client requirement. BriefReady assists human judgement; it does not replace stakeholder approval or guarantee that a project is ready to build.

## Core innovations

| Innovation | Purpose |
| --- | --- |
| Weighted Clarity Score | Quantifies the clarity of identified requirement decisions with an explainable category-level calculation. |
| Evidence-Verified Critical Requirement Gate | Checks essential decisions independently of the numerical score, using source-backed requirement records. |
| Assisted Iterative Clarification | Records client-approved answers, preserves provenance, recalculates results and tracks progress over time. |

The differentiation is the integration of these mechanisms in a single transparent workflow, not a claim that any individual technique has never been used elsewhere.

## Features

- Request input with example loading, validation and clearing (maximum 10,000 characters).
- Seven requirement categories with Confirmed, Unclear and Missing classifications.
- Recognition of common budgets, deadlines, website pages, features, responsibilities, uncertainty, exclusions and some contradictions.
- Exact source quotation verification with click-to-highlight evidence, including Unicode and repeated quotations.
- Manual-review flags for unanalysed text and unsupported evidence.
- Weighted clarity gauge and category contribution breakdown.
- Independent critical gate with project-specific and conditional feature checks.
- Prioritised clarification questions, copy controls and labelled resolution suggestions.
- Editable project brief, confirmed deliverables checklist and separate confirmed exclusions.
- Manual client-approved answer recording and deferral; no automatic confirmation from suggestion selection.
- Initial/current clarity comparison, historical graph and critical decision progression.
- Optional local workspace saving, replay-based restoration and scoped clearing.
- Responsive HTML/CSS interface with keyboard-accessible controls and safe rendering of client text.
- Public HTTPS deployment without login, database or AI API dependencies.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML5, CSS3, vanilla JavaScript, SVG/CSS visualisations |
| Backend | Python, Flask 3.1.3, JSON HTTP API |
| Extraction and classification | Regular expressions, deterministic contextual rules |
| Configuration | JSON requirement profiles, weights and question templates |
| Persistence | Optional browser LocalStorage; no application database |
| Testing | Pytest, Node.js test runner, Chrome and Edge browser checks |
| Production server | Gunicorn 27.0.1 (POSIX) |
| Hosting | Render Web Service, Python 3.14.10 |
| Development | Windows, Python 3.10.11 and 3.14.10, Git, GitHub, OpenAI Codex |

The runtime does not call an LLM or require an AI API key. Codex was used extensively during development, which is distinct from the deployed application's deterministic analysis.

## Architecture

### System architecture

```mermaid
flowchart LR
    U["Developer or freelancer"] --> UI["Browser workspace"]
    UI -->|Explicit opt-in| LS[("Browser localStorage")]
    LS -->|Manual restore| UI
    subgraph renderHost["Render web service"]
        API["Gunicorn and Flask"]
        E["Python analysis engine"]
        R[("JSON rule files")]
        API --> E
        R --> E
        E -->|Structured result| API
    end
    UI -->|JSON requests over HTTPS| API
    API -->|Static assets and JSON responses| UI
```

The frontend handles presentation, editing, interaction and optional persistence. The backend is the authority for classifications, verified evidence, scoring, gate decisions and generated outputs. The rules are separated from processing logic to make the engine easier to inspect and extend. The application does not intentionally persist client requests on the server.

### Analysis pipeline

```mermaid
flowchart TD
    A[Original client request] --> B[Validate input and preserve source]
    B --> C[Extract candidate requirements]
    R[Requirement rules] --> C
    C --> D[Classify status and polarity]
    D --> E[Verify evidence and offsets]
    E --> F[Verified requirement records]
    F --> G[Weighted Clarity Score]
    F --> H[Critical Requirement Gate]
    R --> G
    R --> H
    F --> I[Brief and deliverables generator]
    H --> I
    F --> J[Clarification generator]
    H --> J
    G --> I
    G --> J
    J --> I
    Q[Question and suggestion templates] --> J
    G --> K[Complete analysis response]
    H --> K
    I --> K
    J --> K
    K --> L[Interactive workspace]
```

The score and gate are parallel decisions: the gate does not consume the score. Unanalysed text is retained for review rather than silently treated as understood. Suggestions are generated separately from scoring and confirmation.

### Clarification and restoration architecture

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant Flask
    participant Engine
    User->>Browser: Record client-approved answer
    Browser->>Flask: POST /api/clarify with request, history and update
    Flask->>Engine: Validate and replay history
    Engine->>Engine: Update decision and verify evidence
    Engine->>Engine: Recompute score, gate and outputs
    Engine-->>Flask: Updated analysis
    Flask-->>Browser: JSON result
    Browser-->>User: Updated brief and progress
    Note over Browser: Save raw workspace only if opted in
    User->>Browser: Restore saved workspace
    Browser->>Flask: POST /api/restore with request and history
    Flask->>Engine: Validate and replay history
    Engine-->>Flask: Rebuilt analysis
    Flask-->>Browser: JSON result
    Browser-->>User: Restore compatible local edits and checked items
```

Restoration similarly sends the original request and recorded history to the server. Derived scores and evidence flags are reconstructed, not trusted from browser storage.

## Application workflow

1. Open the [live workspace](https://briefready-zlm9.onrender.com/) and paste a client request, or select **Load example**.
2. Select **Create project brief**. Review the clarity score, category breakdown and independent critical gate.
3. Inspect Confirmed, Unclear and Missing requirements, exclusions and unanalysed text. Click verified evidence to highlight its exact source span.
4. Review critical questions first, then high and normal priority questions. Copy questions to send to the client.
5. Record an actual client-approved answer. A suggestion can prefill an answer, but only an explicitly approved, sufficiently specific answer can confirm a decision.
6. Apply the answer or defer the decision. Review the recalculated score, gate and graph; contradictions can decrease clarity.
7. Review and edit the generated brief. Check completed deliverables and copy the brief or checklist. Editing the brief and ticking checklist items do not change the underlying confirmed requirements.
8. Optionally enable local saving. Restore the workspace later, or clear saved data when finished.

## Algorithms

### 1. Requirement extraction and classification

`engine/extractor.py` identifies candidates using patterns in `rules/requirements.json`. `engine/classifier.py` applies contextual cues for specificity, uncertainty, questions and negation. The engine preserves the original request, assigns identifiers and captures exact character spans.

| Status | Meaning | Example |
| --- | --- | --- |
| Confirmed | Explicitly stated, with valid evidence for an extracted item | “I need online payments.” |
| Unclear | Vague, uncertain, conflicting or unsupported | “Maybe add online payments.” |
| Missing | Relevant decision not identified | No delivery deadline stated |

One deterministic deadline interpreter serves extraction and clarification. It recognises common named and numeric calendar dates, delivery durations, relative calendar references, approximations and vague urgency. It validates calendar values against an injectable IST reference date, retains the quoted timing, and asks about missing years, ambiguous formats or impossible dates. An unanchored duration is kept as a duration. Operational dates are filtered using nearby wording.

Project and capability rules cover varied website and software vocabulary. Broad statements such as a modern design, a fast site or a mobile-friendly interface are retained at the level specified by the client. Measurable targets remain open. Repeated generic mentions do not create new products and common industry features are never inferred. Explicit developer delegation remains distinct from omitted information.

Polarity is independent of status: “I don't need online payments” can be a confirmed exclusion, not a deliverable. Missing decisions have no fabricated source quote. Recognised contradictions retain evidence rather than silently selecting one statement. Unmatched text is flagged for human review.

### 2. Evidence verification

`engine/evidence.py` validates the source ID, non-empty quotation, integer bounds and exact substring equality:

```python
source[start:end] == quotation
```

Python offsets are zero-based code-point indices with an exclusive end. Separate UTF-16 offsets enable JavaScript highlighting. For `😀 Budget: ₹15,000.`, the quotation `₹15,000` occupies `[10, 17)` in Python and `[11, 18)` in JavaScript.

A failed verification retains the original candidate for review and excludes it from positive scoring. An invalid-only decision still counts in its category average with value zero. Missing entries have no quotation and do not require verification. Client answers are separate sources with their own offsets and user-attributed approval.

**Important:** exact matching proves that the words appear in a source, not that their meaning was interpreted correctly or that the client was independently authenticated.

### 3. Weighted Clarity Score

| Category | Weight |
| --- | ---: |
| Project objective | 15 |
| Scope and deliverables | 25 |
| Functional requirements | 20 |
| Deadline | 10 |
| Budget | 10 |
| Responsibilities | 10 |
| Acceptance criteria | 10 |
| **Total** | **100** |

Status values: Confirmed = 1, Unclear = 0.5, Missing = 0. Invalid or ineligible evidence = 0.

For each category `c` with `n` unique relevant decisions:

```
category_clarity[c] = sum(decision_values) / n
category_contribution[c] = weight[c] * category_clarity[c]
overall_clarity = sum(category_contribution[c] for all seven categories)
```

Empty categories contribute zero. Stable decision identifiers and conservative normalisation reduce duplicate credit. Recognised conflicts receive at most half credit. Invalid-only decisions remain in the denominator. A confirmed exclusion may clarify its own decision, but cannot become a deliverable. Exact fractions are used internally and displayed results are rounded to at most two decimal places.

| Score | Recommendation |
| --- | --- |
| Below 60% | Major clarification required |
| At or above 60% | Continue resolving remaining gaps |

The weights and threshold are provisional heuristics, not empirically calibrated probabilities. The score measures clarity of identified decisions, not completeness of all possible requirements.

### 4. Evidence-Verified Critical Requirement Gate

`engine/critical_gate.py` selects a profile and checks applicable critical decisions directly from requirement records.

| Policy | What the gate checks |
| --- | --- |
| Always, for a known profile | Specific project scope and confirmed core functionality. An explicitly tentative extra feature is an advisory question when core functionality is independently confirmed. |
| Conditional | Website page scope and content ownership when raised, software deliverables when specified, a stated project deadline, conflicting project budgets, a requested booking's operating workflow, and a named or explicitly delegated payment provider. An explicit feature exclusion can settle its own workflow decision. |
| Advisory by default | Unstated page structure, content ownership and deadlines, routine provider selection, design, hosting and other implementation choices. Omission never implies delegation. |

The gate shows which decisions apply to the current evidence. Its denominator can grow as a client makes a new commitment. Unknown or mixed project types require manual review. Explicit delegation records who can choose an implementation detail and carries no invented design or vendor specification.

A decision is resolved when the evidence is valid, the answer is sufficiently specific and confirmed, and no unresolved contradiction remains. The gate passes only when all applicable critical decisions are resolved. A high score, even 100%, does not override a blocker. Passing only means the predefined checks are satisfied, not that development is guaranteed to succeed.

### 5. Brief, checklist and clarification generation

`engine/brief_generator.py` converts verified confirmed information into a structured brief and plain-text output. The brief preserves stated preferences and timing, identifies open details, and collapses optional prompts. Confirmed exclusions are separate. Checklist entries represent confirmed products, pages and functional deliverables, retain supporting requirement IDs and exclude budgets, deadlines and unsupported items.

`engine/clarification.py` creates questions for unresolved requirements, gate-only decisions and manual-review text. Critical blockers come first, followed by high-priority scope/functionality/cost/deadline questions and normal-priority gaps. Up to five priority questions form the immediate list. Optional implementation prompts are collapsed in the workspace and remain available for clarification. Existing scoring decisions and weights are preserved. Candidate answers are context-aware where the rules support it. The frontend prefills concrete choices and resets approval. In the API and copied questions, suggestions retain the label **Suggestion — not from client.** Budgets and dates require the actual client answer. Concrete options use the same validator as custom answers. Page options respect stated page counts and named pages, content options identify the relevant assets, and provider options respect explicit exclusions.

**Copy updated request** is beside **Copy brief**. **Preview updated request** is separate. These actions provide a client-facing summary of verified requirements, exclusions, delegations and pending decisions. The text is regenerated after analysis, clarification and restoration. Manually edited brief text has no effect on it.

### 6. Assisted iterative clarification

`engine/clarification_updates.py` validates a target decision, answer and explicit approval, then replays the history and reconciles the answer with the requirement rows it covers. The original quotations remain in the evidence history. A named page list can resolve an agreed count without granting duplicate scoring credit. Vague or irrelevant answers remain unclear when validation cannot establish specificity. Deferral does not improve the score. For an open budget, deadline, provider, technology or booking-workflow conflict, a separately confirmed final answer can supersede the earlier choices. Historical evidence stays accessible and workspace restoration replays the same decision. Conflicting confirmed answers preserve the evidence and reopen the decision. Scores, gate, brief, checklist and questions are regenerated after updates.

The backend returns the first and current scores, the difference in percentage points, and an entry-by-entry timeline. A clarification can increase, decrease or leave the score unchanged. The browser preserves compatible checklist states and manually edited brief text.

### 7. Local workspace persistence

The optional browser key `briefready.workspace` stores:

```text
schema_version, request, history, edited_brief, checked_ids
```

Local saving starts off on each page load. Explicit opt-in is required. Restoring sends the request and history to `/api/restore`; the backend recalculates all derived data. Failed restoration retains the saved copy for retry. Clearing removes only BriefReady's key; disabling saving removes the saved copy after confirmation. A new workspace clears the current work and saved copy after confirmation.

## Worked demonstration

Input:

```text
Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.
```

Initial classifications: **3 Confirmed, 2 Unclear, 4 Missing**.

| Category | Decision values | Contribution |
| --- | --- | ---: |
| Project objective | 1 | 15 |
| Scope and deliverables | 0.5, 0 | 6.25 |
| Functional requirements | 1 | 20 |
| Deadline | 0.5 | 5 |
| Budget | 1 | 10 |
| Responsibilities | 0, 0 | 0 |
| Acceptance criteria | 0 | 0 |
| **Total** | | **56.25%** |

The gate starts at **Not passed — 2 of 4 resolved**. Project scope and main functionality are resolved. The deadline and booking workflow block the gate. Page scope and content ownership are advisory until raised. The initial checklist contains the restaurant website and online table booking. No pages or booking workflow are invented.

The following synthetic demonstration answers were submitted with the approval flag set during testing.

| Step | Recorded answer | Clarity | Critical gate |
| --- | --- | ---: | --- |
| Initial | — | 56.25% | Not passed (2/4) |
| Deadline | 2026-12-20 | 61.25% | Not passed (3/4) |
| Pages | Home page and menu page | 73.75% | Not passed (4/5) |
| Content | The client will provide the content. | 78.75% | Not passed (5/6) |
| Booking | Staff review and approve each booking. | 78.75% | Passed (6/6) |
| Contradictory deadline | 2026-12-22 | 73.75% | Not passed (5/6) |

The booking step demonstrates gate independence: resolving a blocker need not increase the score. The conflict demonstrates that additional information does not always improve clarity. The graph appears after clarification history is recorded.

The informal variant, “Build a modern restaurant website with online table booking and any payment system. My budget is ₹15,000. I need it with 30 december,” starts at **56.25% and 2 of 4 critical decisions resolved**. Payment is confirmed, provider selection is advisory, and the date needs a year. See the [testing report](docs/testing_report.md#earlier-requirement-intelligence-refinement) for both demonstrations.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/` | Serve the workspace |
| GET | `/health` | Lightweight hosting health check |
| POST | `/api/analyse` | Analyse a client request |
| POST | `/api/clarify` | Replay history and apply an answer or deferral |
| POST | `/api/restore` | Reconstruct a saved workspace |

Analysis request example (Bash):

```bash
curl -X POST https://briefready-zlm9.onrender.com/api/analyse \
  -H 'Content-Type: application/json' \
  -d '{"request":"Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP."}'
```

Clarification request example:

```json
{
  "request": "Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.",
  "history": [],
  "update": {
    "action": "answer",
    "decision_id": "delivery_deadline",
    "answer": "2026-12-20",
    "client_approved": true
  }
}
```

Use `decision_id` from the returned question data. Populate `history` with the `entry` object from each prior `clarification_history` record, in order. When a new update is recorded via `/api/clarify`, the server stamps its `entry` with `recorded_on` (`YYYY-MM-DD`, using India Standard Time, `UTC+05:30`); during `/api/clarify` replay and `/api/restore`, date validation checks each entry against its own `recorded_on` (legacy entries without `recorded_on` fall back to the server's current IST date, and invalid or future `recorded_on` values return HTTP 400). A deferral uses an update such as `{"action":"defer","decision_id":"page_scope"}`. Restoration accepts exactly `request` and `history`. An empty history restores the initial analysis.

All three analysis endpoints share the same response structure. It includes `original_request`, `source_id`, `sources`, `requirements`, `manual_review`, `clarification_history`, `clarity_score`, `clarity_progress`, `clarity_timeline`, `critical_gate`, `project_brief`, `project_brief_text`, `updated_request_text`, `deliverables_checklist` and `clarifications`. The initial response has an empty clarification history and one timeline point. `GET /health` returns HTTP 200 with `{"status":"ok"}`.

The API validates input types, approval flags and history, and recalculates derived state. Original requests are limited to 10,000 characters, answers to 600 characters and sessions to 20 history entries. The JSON body limit is 160 KiB for analysis and 320 KiB for clarification and restoration. JSON errors use an `error` field. Analysis and health responses use `Cache-Control: no-store`.

## Repository structure

```text
BriefReady/
├── AGENTS.md                       # Development instructions and constraints
├── app.py                          # Flask routes and application configuration
├── requirements.txt                # Pinned Python dependencies
├── README.md
├── .gitignore
├── engine/
│   ├── __init__.py
│   ├── extractor.py                # Pipeline and candidate extraction
│   ├── classifier.py               # Status and polarity logic
│   ├── evidence.py                 # Source verification and UTF-16 offsets
│   ├── clarity_score.py            # Weighted category scoring
│   ├── critical_gate.py            # Independent critical checks
│   ├── brief_generator.py          # Brief and deliverables generation
│   ├── clarification.py            # Questions and suggestions
│   └── clarification_updates.py    # Client answers and replay
├── rules/
│   ├── requirements.json           # Patterns, weights and gate profiles
│   └── clarification_options.json  # Question and suggestion templates
├── templates/
│   └── index.html
├── static/
│   ├── style.css
│   ├── script.js
│   └── workspace_storage.mjs
├── tests/                          # Python and JavaScript regression tests
└── docs/
    ├── testing_report.md
    ├── manual_test_checklist.md
    └── deployment.md
```

## Run locally

Prerequisites: Git, Python (tested on 3.10.11 and 3.14.10), and Node.js if running JavaScript tests.

### Windows (CMD)

```cmd
git clone https://github.com/vishalchandrasekar111/BriefReady.git
cd BriefReady
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m flask --app app run
```

### Linux / macOS

```bash
git clone https://github.com/vishalchandrasekar111/BriefReady.git
cd BriefReady
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m flask --app app run
```

Open `http://127.0.0.1:5000/`. Flask's development server is for local use only. No API key, database migration or frontend build step is required.

## Testing and performance

### Automated tests

Windows:

```cmd
.venv\Scripts\python.exe -m pytest -q
node --test tests/test_workspace_storage.mjs
```

Linux/macOS: substitute `.venv/bin/python` for the Python executable.

Local results as of 11 December 2026:

| Check | Result |
| --- | --- |
| Python suite on Windows | 454 passed, 1 POSIX-only skip and 1 strict expected failure (456 collected) |
| JavaScript suite | 9 passed |
| Total passing tests across the two suites | 463 |
| Labelled scenarios | 44 earlier passes; 39 of 40 primary generalisation checks and 10 of 10 narrow holdout checks passed |
| Final local browser checks | Headless Chrome and Edge 158 at 1440, 1280, 1024, 768 and 390 CSS pixels. Both browsers verified the clarification workflow and updated request clipboard contents. |
| Dependency and whitespace checks | Passed, with Windows line-ending notices |

Coverage includes extraction, evidence, score invariants, gate independence, generation, clarification, replay, API validation, safe rendering and local storage. The 24 scenarios are regression cases, not an independently validated extraction accuracy benchmark. The POSIX-only test was not reported as executed on Render; successful Gunicorn startup is separate evidence.

See [targeted reliability verification](docs/final_reliability_verification.md) for the five simulated usability scenarios, their local Chrome and Edge replay, and the supersession demonstration. The earlier evaluation had zero human participants. See [release verification](docs/testing_report.md#round-2-release-verification) and [the 50-case evaluation](docs/generalisation_evaluation.md) for actual outputs and limitations.

### Local performance

Measured during Phase 10 on Windows with Python 3.10.11 and Flask's development server over loopback, using 30 serial requests per operation after five warm-ups, through receipt of the full response body.

| Operation | Median | P95 |
| --- | ---: | ---: |
| Typical analysis | 3.70 ms | 5.95 ms |
| Long analysis (9,795 characters) | 29.28 ms | 43.06 ms |
| Clarification with two prior entries | 4.68 ms | 7.02 ms |
| Restore with four entries | 5.20 ms | 5.92 ms |

These are local measurements, not hosted latency or concurrent-load guarantees.

See [testing report](docs/testing_report.md) and [independent testing checklist](docs/manual_test_checklist.md). Independent team testing, screen-reader verification, physical-device checks and complete hosted workflow sign-off remain pending as of this snapshot.

## Deployment

The public Render demo was reachable over HTTPS on **10 December 2026**. The homepage and `/health` returned HTTP 200, and `/static/workspace_storage.mjs` returned HTTP 200 with a JavaScript MIME type. Commit [`b9873ab`](https://github.com/vishalchandrasekar111/BriefReady/commit/b9873ab72869e3e7bd28a0e8d465ae38c01db98d) contains the deployment preparation. The table shows the recommended Render configuration. Dashboard settings and deployment logs were outside the public checks.

A synthetic hosted API check of the earlier build reproduced its restaurant demonstration, including the contradictory deadline. Analysis, clarification and restore returned HTTP 200 with `Cache-Control: no-store`. The restored result matched the final clarification response. The latest release was verified locally. Full verification of this release on the hosted service remains pending.

| Render setting | Value |
| --- | --- |
| Service | Web Service |
| Runtime | Python |
| Branch | `main` |
| Root directory | Repository root |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn --bind 0.0.0.0:$PORT app:app` |
| Health check | `/health` |
| `PYTHON_VERSION` | `3.14.10` |
| `FLASK_DEBUG` | `0` |
| Instance | Free for the hackathon demo |

Render supplies `PORT`. Free instances can suspend after inactivity, so the first request after sleep can take about a minute. Plan for this when opening the demo. [Render Free instance limits](https://render.com/docs/free)

See [deployment guide](docs/deployment.md). Live URL: https://briefready-zlm9.onrender.com/

## Security and privacy

- Client text is processed in memory; the application is designed not to intentionally persist or log request bodies or answers.
- LocalStorage is opt-in, unencrypted, scoped to the browser profile and origin, and can be cleared.
- Saved derived scores and classifications are not trusted; the server replays validated inputs.
- Client-controlled content is rendered with safe DOM methods, with no raw HTML injection intended.
- Evidence spans, request lengths, data types and approval flags are validated; error responses avoid exposing client content and internal tracebacks.
- The server stamps new history entries with `recorded_on` and validates saved entries’ format and non-future date, but does not authenticate saved history, so a user editing their own saved workspace can alter their own dates and approvals.
- No login, API credentials or database are needed. This is not an authentication or client-identity verification service.
- Avoid submitting confidential or sensitive information to the public demo. Hosting providers may retain operational logs; no absolute privacy or security guarantee is made.

## Development history

The project was developed incrementally during the Round 2 build period. Each phase was tested and committed before beginning the next. The following milestones are based on recorded development reports.

| Phase | Work completed | Git commit |
| --- | --- | --- |
| 1 | Flask foundation, project structure, Git setup and instructions | `93c7d9e` |
| 2 | Requirement extraction, classification and rules | `0e86df4` |
| 3 | Evidence verification and Unicode-safe highlighting offsets | `95c77c4` |
| 4 | Deterministic weighted scoring | `aa27a82` |
| 5 | Independent critical gate | `09a0a17` |
| 6 | Brief, checklist and clarification generation | `cab6014` |
| 7 | Responsive workspace and analysis API | `c22981b` |
| 8 | Client-confirmed iterative clarification | `7bdd784` |
| 9 | Progress tracking and optional local persistence | `a5ed315` |
| 10 | Release-candidate tests, bug fixes and documentation | `5857bcd` |
| 11 | Render deployment preparation | `b9873ab` |
| 12 | Documentation, Living Brief redesign, requirement intelligence and final submission verification | Round 2 release |

### Changes from the Round 1 concept

- The seven weights and provisional 60% threshold were retained. The implementation uses the average of unique decisions per category; the original illustrative calculation was 52.5%, whereas the actual restaurant example produces 56.25%.
- The critical gate uses explicit website/software profiles and a small set of conditional feature decisions rather than relying on a numerical readiness threshold.
- Iterative clarification is manual-first: users record and approve specific answers rather than relying on automated interpretation of an entire conversation.
- The deployed system is fully deterministic and does not require an LLM; the optional automatic reply interpretation remains future work.
- Unicode-safe evidence offsets, replay-based local restoration, conflict handling and measured regression testing were implemented to support the core workflow.

## Limitations and future work

Current limitations:

- Rules target common English website and software requests. Paraphrases, complex conditions, unusual dates and semantic contradictions may escape recognition.
- Exact source matching does not establish semantic correctness. Manual review is necessary.
- Weights and the 60% threshold are provisional. No independent extraction accuracy or outcome improvement study has been completed.
- The score can overstate clarity when a decision was not extracted; the gate helps but covers only predefined checks.
- Budget and deadline grouping can confuse distinct milestones or amounts with contradictions.
- One saved workspace per browser origin/profile, 20 history entries and 600 characters per answer; restoration needs a reachable backend.
- Free hosting cold starts and limited compute can affect responsiveness. Concurrent load testing is not established.
- Recognised generic references to established products are deduplicated. Unfamiliar references can still duplicate an item or leave scope unresolved. Unsupported booking workflow or mobile acceptance wording can require manual review.
- **Known limitations:** Relative calendar references (such as *"next Friday"* or *"end of month"*) and general spelled-out currency amounts (beyond *"fifty thousand rupees"*) are not automatically resolved and are retained for manual review. The server stamps new entries and validates saved entries’ format and non-future date, but does not authenticate saved history, so a user editing their own saved workspace can alter their own dates and approvals.

### Proposed Round 3 improvements (not implemented)

1. **Improve extraction reliability:** expand contextual rules and semantic decision deduplication, improve negation/uncertainty handling, and evaluate on a larger independently labelled dataset.
2. **Assist with automatic client reply interpretation:** extract candidate answers from whole client replies, preserve exact evidence, flag uncertainty and require explicit human confirmation before changing requirements.
3. **Improve accessibility and usability:** conduct physical-device and screen-reader testing, refine keyboard/focus workflows and address issues identified by independent users.

## Team and AI assistance

**Team Akatsuki — CodeEncoders Hackathon**

| Member | Contribution / responsibility |
| --- | --- |
| Vishal C | Leads application development, including backend, frontend, Git workflow, test supervision, deployment preparation and documentation, with Codex assistance. |
| Rudra R | Implemented and tested fixes for project budgets versus non-project costs, server-stamped clarification dates and IST replay, expanded page-name handling, and frontend line-ending normalisation. See [initial fixes](https://github.com/vishalchandrasekar111/BriefReady/commit/ac86fbf37623506e494961c8e2f0d2e3ed227bbf) and [follow-up fixes](https://github.com/vishalchandrasekar111/BriefReady/commit/324f7d888fb678299bb560adfba2d50c6be62b91). |

Vishal led the overall implementation. Rudra’s reviewed fixes and regression tests are recorded in Git. Complete independent sign-off on the final redesign remains pending.

**AI assistance disclosure:** OpenAI Codex was used significantly to generate and modify code, automate tests, investigate issues and prepare deployment documentation under Vishal's direction. ChatGPT assisted with architecture planning, development prompts, review of reported results and README drafting. Codex also assisted significantly with the Living Brief redesign, the requirement reconciliation fixes and release verification. The development commits disclose that assistance. The deployed product itself does not use generative AI at runtime. Team members remain responsible for verifying, understanding and demonstrating the implementation.

---

**BriefReady — Team Akatsuki** | [Live demo](https://briefready-zlm9.onrender.com/) | [GitHub](https://github.com/vishalchandrasekar111/BriefReady)
