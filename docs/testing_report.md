# BriefReady Round 2 testing report

## Scope and environment

The historical sections below describe tests of the Phase 10 Round 2 workflow on the local release candidate. The requests and clarification answers were synthetic fixtures. The author of this report ran the checks through automated tools. Independent team testing remains pending.

| Component | Environment |
| --- | --- |
| Host | Windows NT 10.0 build 26300, AMD64, Intel family 6 model 151, 12 logical processors visible |
| Python | 3.10.11, Flask 3.1.3, Werkzeug 3.1.9, Pytest 9.2.0 |
| JavaScript | Node.js 24.19.0 |
| Browsers | Google Chrome 158.0.8127.108 and Microsoft Edge 158.0.4370.61, both headless |
| Browser viewport widths | 1440, 768 and 390 CSS pixels |
| HTTP environment | Flask development server on IPv4 loopback with debug mode off |

## Automated tests

| Suite | Baseline | Final |
| --- | ---: | ---: |
| Python | 172 passed | 201 passed |
| JavaScript | 6 passed | 7 passed |

From the project root, run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
node --test tests/test_workspace_storage.mjs
node --check static/script.js
node --check static/workspace_storage.mjs
.\.venv\Scripts\python.exe -m pip check
git diff --check
```

The final syntax, dependency and whitespace checks passed. Git reported Windows line-ending notices.

Tests verify scores within 0–100, weights totalling 100, decision-level deduplication, zero positive credit for invalid evidence, exclusion filtering, approval requirements, vague-answer handling, gate independence from score, contradiction recovery, preservation of original input, unanalysed spans, and questions for gate-only gaps. The suite also covers API validation, evidence offsets, progress snapshots, and stateless restore.

## Labelled scenarios

The 24 distinct requests and manually specified expectations are in [test_round2_scenarios.py](../tests/test_round2_scenarios.py). Each case was posted to the Flask analysis endpoint. The checks compare selected expected statuses and polarity, profile and gate, plus relevant checklist, question or manual-review behaviour. All cases also check the original text and evidence ranges. The results describe these fixtures and do not estimate extraction accuracy.

| ID | Synthetic request focus | Expected behaviour | Actual behaviour | Final result | Limitation or note |
| --- | --- | --- | --- | --- | --- |
| S01 | Restaurant website with homepage, contact form, content owner and duration | Website gate passes | 75%, gate passed 5/5 | Pass | Budget, hosting and acceptance are outside this gate. |
| S02 | Inventory app with login, source code and duration | Software gate passes | 70%, gate passed 4/4 | Pass | Gate covers the configured software profile. |
| S03 | “Simple”, “attractive” and “quickly” with no clear type | Vague items unclear, manual profile review | 17.5%, manual profile review | Pass | Vague descriptors require client clarification. |
| S04 | School website with content owner and no budget or deadline | Budget and deadline missing, gate blocked | 65%, 4/5 resolved | Pass | The deadline is critical. |
| S05 | Restaurant site excluding online payments | Payments excluded and absent from checklist | 75%, gate passed 6/6 | Pass | The exclusion resolves the payment decision only. |
| S06 | Business website with a tentative login | Login unclear and absent from checklist | 70%, 4/5 resolved | Pass | A contact form does not settle a tentative login. |
| S07 | Request and reject online payments | Opposing records remain unclear | 25%, 1/6 resolved | Pass | Client must settle the conflict. |
| S08 | Singular and plural online payment mentions | One scoring decision and one checklist item | 35%, 2/5 resolved, one of each | Pass | Deduplication is conservative for paraphrases. |
| S09 | Inventory app with three recognised features | All three features confirmed, software gate passes | 70%, gate passed 4/4 | Pass | No acceptance checks were provided. |
| S10 | Bookings approved by staff | Booking workflow confirmed | 75%, gate passed 6/6 | Pass | Detailed booking rules still belong in the brief. |
| S11 | Online payments with Stripe | Payment provider confirmed | 75%, gate passed 6/6 | Pass | This records a requirement without contacting Stripe. |
| S12 | Online payments without a provider | Provider question generated, gate blocked | 75%, 5/6 resolved | Pass | Provider remains a gate-only gap. |
| S13 | Physical kiosk request | Manual profile review and unanalysed text | 0%, manual profile review, one review span | Pass | No kiosk profile is configured. |
| S14 | Website and software app together | Preserve both, require manual profile review | 35%, manual profile review | Pass | Mixed projects use human profile selection. |
| S15 | Restaurant example with emoji, rupee and CRLF | Exact original text and excerpts preserved | 56.25%, 2/6 resolved, offsets verified | Pass | Matching evidence establishes source text. |
| S16 | Website plus braille labelling | Unrecognised phrase appears for manual review | 40%, 2/5 resolved, one review span | Pass | Braille labelling needs independent review. |
| S17 | EUR budget and deadline TBD | Budget confirmed, deadline unclear | 30%, 1/5 resolved | Pass | Amount stays in client wording. |
| S18 | Booking app with two different delivery dates | Deadline conflict blocks gate | 65%, 3/5 resolved | Pass | Both date quotations remain available. |
| S19 | Three pages with no page names | Count confirmed, page scope still open | 75%, 4/5 resolved, count excluded from checklist | Pass | Quantity alone does not identify pages. |
| S20 | Manual booking approval and automatic confirmation | Workflow contradiction blocks gate | 75%, 5/6 resolved | Pass | Client must choose the workflow. |
| S21 | Customers pay a per-booking fee | Fee goes to review, project budget is missing | 75%, 5/6 resolved, fee in review | Pass after fix | Supports recognised pricing contexts. |
| S22 | “Do not need online payments or a contact form” | Both items excluded | 28.33%, 2/6 resolved, both excluded | Pass after fix | Negation follows the recognised coordinated list. |
| S23 | Customers pay within two days | Payment window goes to review, delivery date is missing | 65%, 4/5 resolved, timing in review | Pass after fix | Complex time contexts can still need review. |
| S24 | Full clarity with booking workflow omitted | Score can reach 100% while gate stays blocked | 100%, 5/6 resolved, workflow question generated | Pass | Check the gate separately from the score. |

The first scenario run had 21 passes and three failures, S21–S23. The final run passed all 24.

### Restaurant workflow

Both browsers and the replay tests verified the following sequence with synthetic answers explicitly approved in the test interface. The initial clarity remained 56.25%.

| Recorded step | Current clarity | Critical gate |
| --- | ---: | --- |
| Initial restaurant request | 56.25% | Not passed, 2/6 |
| Deadline `2026-12-20` | 61.25% | Not passed, 3/6 |
| `Home page and menu page.` | 73.75% | Not passed, 4/6 |
| `The client will provide the content.` | 78.75% | Not passed, 5/6 |
| `Staff review and approve each booking.` | 78.75% | Passed, 6/6 |
| Contradictory deadline `2026-12-22` | 73.75% | Not passed, 5/6 |

The later deadline preserved the two answer sources and the original `ASAP` evidence. The affected deadline reopened. The edited brief, checked website item, progress chart, and source highlighting survived a browser refresh and explicit restore.

## Browser and usability checks

The same end-to-end browser automation passed in Chrome and Edge. The workflow exercised loading the example, submission, scores and gate, confirmed exclusions through the Python scenarios, requirement evidence, questions and suggestions, explicit approval, generated brief and checklist, history, local save and restore, and contradiction handling.

- Verified no horizontal overflow at 1440, 768 and 390 px with a 480-character unbroken requirement description and at least 24 clarification questions. Checked that each textarea and approval/storage checkbox had a label. Tab from the request field reached Clear input with a visible 3 px focus outline.
- Measured representative text contrast from computed colours. Primary button 12.34:1, threshold note 6.50:1, confirmed badge 7.39:1, unclear badge 6.32:1 and missing badge 6.58:1 in both browsers. This was a targeted check.
- Checked blank-input validation, loading controls, network error feedback, and a late response arriving after the request was cleared. The late result was discarded.
- Checked Unicode and repeated evidence highlights, all three clipboard outputs, edit/reset confirmation, protection against accidentally replacing in-progress work, checklist preservation, and cancellation of destructive actions.
- Checked saving disabled by default, explicit opt-in, refresh and replay, manipulated stored results, temporary restore failure, cutoff on invalid data, blocked storage, quota failure, and clearing only the BriefReady key.

Screen-reader workflows, Firefox, Safari, and physical mobile devices remain untested.

## Security and privacy checks

| Check | Result |
| --- | --- |
| HTML and script-like input | Rendered literally in both browsers. No client-provided image or script element was created and the test flag was not executed. |
| Malformed JSON, incorrect types and excessive nesting | Controlled JSON client errors. Deep JSON originally produced an HTML 500 and traceback. |
| Request and body limits | Oversized input and bodies rejected. Restore and clarification retain the request, answer and replay limits. A complete 20-entry history restored successfully. |
| Invalid decision IDs, fields and approvals | Rejected on the server. Replay accepts source entries and recalculates derived state. |
| Fabricated quotations and invalid offsets | Rejected by the evidence verifier and given zero positive scoring credit. |
| Manipulated or corrupted local storage | Derived values ignored or rejected at the API boundary. Invalid saved copies were left intact for explicit removal. |
| Unexpected failures | Generic client errors and fixed server log messages. Test markers were absent from failure responses and captured logs. |
| Response hardening | Analysis, clarification and restore use `Cache-Control: no-store`. HTML uses same-origin Content Security Policy and responses use `X-Content-Type-Options: nosniff`. |
| Data persistence | Reviewed API and browser write paths. No server-side request or answer storage was found. Local storage is opt-in and intentionally unencrypted. |
| Git hygiene | Checked tracked and reachable historical paths for environment, virtual environment, cache, temporary, key and database files. Scanned 64 distinct committed blobs for common token, private-key and literal-credential patterns. No matches were found. Fixtures examined in this review were synthetic. A pattern scan does not attest to all possible secret formats or data origins. |

No public load test, external vulnerability scan or hosting-log inspection was performed.

## Local HTTP performance

Measured wall-clock time from Node fetch to receipt of the full body from the Flask development server on localhost. Requests ran sequentially with five warm-ups per row excluded. P95 uses nearest rank. Times are from this host only.

| Operation | Request length | Samples | Median ms | P95 ms | Min–max ms | Response bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Typical analysis | 98 characters | 30 | 3.70 | 5.95 | 3.04–6.82 | 23,559 |
| Long valid analysis, repeated structured clauses | 9,795 characters | 30 | 29.28 | 43.06 | 27.19–48.69 | 428,824 |
| Clarification with two prior entries | 98-character original | 30 | 4.68 | 7.02 | 4.28–8.75 | 25,434 |
| Restore with four entries | 98-character original | 30 | 5.20 | 5.92 | 4.85–6.12 | 26,010 |
| Repeated feature list stress probe | 9,795 characters | 10 | 25.74 | 47.13 | 25.06–47.13 | 531,724 |
| Numeric list stress probe | 9,599 characters | 10 | 25.86 | 27.22 | 24.44–27.22 | 91,380 |

Separate single-call in-process spot checks exposed repeated rescanning. The repeated feature-list sample went from approximately 423 ms to 18 ms after cue reuse. The numeric list went from approximately 2,987 ms to 23 ms after preventing currency matching from restarting within a grouped number. These spot checks are distinct from the HTTP measurements. Long requests still generate large responses because requirement records retain their evidence and the API includes several derived views. Replay regenerates analysis after each recorded entry and is bounded at 20. Concurrent capacity was not measured.

## Refinements and remaining work

- Preserved negation across coordinated items with an article, and distinguished recognised customer pricing and payment timing from project budget and delivery. Scenario cases S21–S23 cover the fixes.
- Added a safe JSON 400 for excessive nesting, with regression coverage across the three API endpoints.
- Reused cue positions across coordinated lists and constrained currency regex restart points. Regression tests check exact source spans and deduplication.
- Added a confirmation before replacing an analysis with recorded answers, edited brief text or checked items. Unit and browser checks cover the decision and cancellation.
- Added response headers, verified JavaScript module serving, and updated the stale homepage instructions in the README. The scoring formula, weights and critical gate rules were preserved.
- No unused third-party frontend dependencies were found. The pinned Python installation passed `pip check`. Module-local text normalisation and rule loading remain simple and were reviewed without a broad refactor.

Known limits include English-oriented patterns and conservative context inference, matching evidence without semantic authentication, large response bodies for repetitive input, and one saved workspace per browser origin and profile. The score and gate are guidance for clarification and review.

**Deployment readiness.** The release candidate passed the local Round 2 checks. Production deployment remains pending. Validate the production WSGI startup, HTTPS, static module MIME types, privacy and logging settings, and the full demo on the configured host. Perform the [independent checklist](manual_test_checklist.md), including a physical mobile device and screen-reader pass, before sign-off.

## Earlier requirement intelligence refinement

Baseline on the redesign branch was 280 Python passes, one POSIX-only skip and eight JavaScript passes. The revised suites reported **324 Python passes, one POSIX-only skip, and eight JavaScript passes** on Windows. The [20 hand-labelled refinement fixtures](refinement_evaluation.md) passed their stated checks; the 24 original fixtures still run, with six disclosed gate-status expectations updated.

- S04 and S23 pass the gate when no delivery deadline is stated; the missing deadline remains visible.
- S06 passes with confirmed core functionality; its tentative extra remains a clarification.
- S08, S12 and S21 pass while provider selection is advisory. They still detect payment intent and retain the provider question.
- The original page-scope rejection tests still check that vague answers leave the question open. The manual-review span test now uses genuinely unsupported wording because ‘by next Friday’ is extracted as an unclear deadline.
- Suggestion texts were replayed with explicit approval against the real validator. Unapproved and vague answers stayed unconfirmed. Date replay uses the server-recorded IST date.

The local browser check used Chrome and Edge 158 in headless mode at approximately 1440, 1280, 1024, 768 and 390 CSS pixels. It covered both restaurant inputs, keyboard focus, requirement headings, multiple evidence sources, suggestion prefill and approval reset, contradiction feedback, brief editing and copying, checklist state, storage opt-in, restoration, the updated-request clipboard action, a long HTML-like request and simulated network failure. Mobile was emulated. Earlier performance measurements are historical and were not repeated. Independent team testing and production verification remain pending.

### Restaurant demonstrations

The revised weights and formula are unchanged. Both initial scores add 15 (objective) + 6.25 (scope) + 20 (functionality) + 5 (deadline) + 10 (budget) + 0 (responsibilities) + 0 (acceptance) = **56.25%**. The scope contribution averages an unclear design and a missing page decision. Example B previously scored 51.25% with 3 confirmed, 1 unclear and 5 missing. Its new deadline evidence adds five points. Recognising the second confirmed feature leaves the functionality average at 1.0.

#### Example A

> Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.

- **Confirmed** · restaurant website, online table booking, ₹15,000.
- **Unclear** · modern, ASAP.
- **Missing** · Acceptance criteria, Page scope, Content responsibility, Hosting responsibility.
- **Initially delegated** · None. A generic payment request does not itself delegate the provider decision.
- **Initial gate** · 2 of 4. The project scope and functionality are confirmed; the deadline and booking workflow remain unresolved.

| Priority | Question | Candidate answers |
| --- | --- | --- |
| Critical | What delivery date (including the year) or agreed timeframe should the project use? Items to clarify — ASAP. | Client answer required |
| Critical | How should customers book, and how are bookings confirmed? | Staff manually review and approve each booking.<br>Bookings are confirmed automatically based on availability. |
| High | What should the design look and feel like? Can you share examples? | Use a teal header and sans-serif headings.<br>Use a cream background and black text. |
| High | Which pages should be included in the first release? | Home, Menu and Contact.<br>Home, Menu, Reservations and Contact.<br>Home, Menu, About and Contact. |
| Normal | What checks will the client use to accept the work? | Must work on Chrome and Firefox.<br>Must work on Safari and Edge. |
| Normal | Who will write, supply and approve the content? | The client will provide the content and images.<br>The developer drafts the content for client approval. |
| Normal | Who will provide and manage hosting? | The client provides an existing hosting account.<br>The developer will manage hosting. |

All candidate answers require client approval.

Initial updated request

```text
Here is the project request as currently agreed.

Project scope
- restaurant website
- online table booking

Delivery and ownership
- Project budget: ₹15,000

Pending decisions
- Delivery deadline
- Booking workflow
- Design preferences (modern)
- Acceptance criteria
- Page scope
- Content responsibility
- Hosting responsibility
```

Synthetic replay with server clock fixed to 11 December 2026 IST

| Step | Answer | Clarity | Gate |
| --- | --- | ---: | --- |
| Initial analysis | — | 56.25% | Not passed, 2/4 |
| Delivery deadline | 2026-12-20 | 61.25% | Not passed, 3/4 |
| Page scope | 🗓️ Home page and menu page. | 73.75% | Not passed, 4/5 |
| Content responsibility | The client will provide the content. | 78.75% | Not passed, 5/6 |
| Booking workflow | Staff review and approve each booking. | 78.75% | Passed, 6/6 |
| Delivery deadline | 2026-12-22 | 73.75% | Not passed, 5/6 |

Updated request before the contradiction

```text
Here is the project request as currently agreed.

Project scope
- restaurant website
- online table booking
- Home page, menu page
- Staff review and approve each booking

Delivery and ownership
- Project budget: ₹15,000
- Delivery: Deadline: 2026-12-20
- The client will provide the content

Pending decisions
- Design preferences (modern)
- Acceptance criteria
- Hosting responsibility

Clarified with the client
- Deadline
- Scope and deliverables
- Responsibilities
- Functional requirements
```

#### Example B

> Build a modern restaurant website with online table booking and any payment system. My budget is ₹15,000. I need it with 30 december.

- **Confirmed** · restaurant website, online table booking, any payment system, ₹15,000.
- **Unclear** · modern, with 30 december.
- **Missing** · Acceptance criteria, Page scope, Content responsibility, Hosting responsibility.
- **Initially delegated** · None. A generic payment request does not itself delegate the provider decision.
- **Initial gate** · 2 of 4. The project scope and functionality are confirmed; the deadline and booking workflow remain unresolved.

| Priority | Question | Candidate answers |
| --- | --- | --- |
| Critical | What delivery date (including the year) or agreed timeframe should the project use? Items to clarify — with 30 december. | Client answer required |
| Critical | How should customers book, and how are bookings confirmed? | Staff manually review and approve each booking.<br>Bookings are confirmed automatically based on availability. |
| High | Which payment provider should be used, and who will supply the account? | Use any suitable payment provider.<br>Use Stripe for online payments. |
| High | What should the design look and feel like? Can you share examples? | Use a teal header and sans-serif headings.<br>Use a cream background and black text. |
| High | Which pages should be included in the first release? | Home, Menu and Contact.<br>Home, Menu, Reservations and Contact.<br>Home, Menu, About and Contact. |
| Normal | What checks will the client use to accept the work? | Must work on Chrome and Firefox.<br>Must work on Safari and Edge. |
| Normal | Who will write, supply and approve the content? | The client will provide the content and images.<br>The developer drafts the content for client approval. |
| Normal | Who will provide and manage hosting? | The client provides an existing hosting account.<br>The developer will manage hosting. |

All candidate answers require client approval.

Initial updated request

```text
Here is the project request as currently agreed.

Project scope
- restaurant website
- online table booking
- any payment system

Delivery and ownership
- Project budget: ₹15,000

Pending decisions
- Delivery deadline
- Booking workflow
- Payment provider
- Design preferences (modern)
- Acceptance criteria
- Page scope
- Content responsibility
- Hosting responsibility
```

Synthetic replay with server clock fixed to 11 December 2026 IST

| Step | Answer | Clarity | Gate |
| --- | --- | ---: | --- |
| Initial analysis | — | 56.25% | Not passed, 2/4 |
| Delivery deadline | 2026-12-30 | 61.25% | Not passed, 3/4 |
| Page scope | Home, Menu and Contact. | 73.75% | Not passed, 4/5 |
| Content responsibility | The client will provide the content. | 78.75% | Not passed, 5/6 |
| Booking workflow | Staff review and approve each booking. | 78.75% | Passed, 6/6 |
| Payment provider | Use any suitable payment provider. | 78.75% | Passed, 7/7 |
| Delivery deadline | 2026-12-22 | 73.75% | Not passed, 6/7 |

Updated request before the contradiction

```text
Here is the project request as currently agreed.

Project scope
- restaurant website
- online table booking
- any payment system
- Home, Menu, Contact
- Staff review and approve each booking

Delivery and ownership
- Project budget: ₹15,000
- Delivery: Deadline: 2026-12-30
- The client will provide the content

Decisions delegated to the developer
- Use any suitable payment provider

Pending decisions
- Design preferences (modern)
- Acceptance criteria
- Hosting responsibility

Clarified with the client
- Deadline
- Scope and deliverables
- Responsibilities
- Functional requirements
```

In the live page-suggestion check for B, accepting **Home, Menu and Contact.** before supplying a deadline raised clarity from 56.25% to 68.75%. The gate remained open at 3 of 5 because the deadline and booking workflow were unresolved. The backend replay also preserves both sources when a later deadline conflicts.

### Remaining limits

- The rules cover configured wording and can miss indirect constraints, nonstandard phrasing and ambiguous product references. User review is required.
- Provider choice and page structure can be delegated explicitly. This does not delegate business commitments such as budgets or delivery dates.
- A saved workspace whose historical decision identifier no longer exists after rule changes can fail replay. The browser retains the saved copy for retry.
- Exact evidence verification establishes source presence. It does not authenticate the speaker or establish the intended meaning.


## Final generalisation verification

On Windows, Python reported **418 passed, one POSIX-only skip and one strict expected failure**. JavaScript reported **eight passed**. The 44 earlier labelled fixtures still pass under the existing revised policy. The 40 new primary and 10 separate holdout results are in [Generalised requirement evaluation](generalisation_evaluation.md).

### Restaurant request with a duration

> Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it within 10 days.

The brief retains **Design preference: modern**, **within 10 days**, the restaurant site, booking functionality and the **₹15,000** budget. Initial clarity is **61.25%** and the gate shows **3 of 4**. The booking workflow is the remaining blocker. Earlier versions showed modern as a generic open item and hid copying behind the preview. The same request now shows the stated preference in the document, leaves its visual specifics in Optional details and exposes both copy buttons above the brief. The duration is not converted into a calendar date because the request did not name a start event.

Actual updated-request text:

```text
Here is the project request as currently agreed.

Project scope
- restaurant website
- online table booking

Delivery and ownership
- Project budget: ₹15,000
- Delivery: within 10 days

Stated preferences and timing
- Design preference: modern

Pending decisions
- Booking workflow
```

### Changed expectations

- For a stated date followed by a hedged bare alternative, both spans are now extracted. The tentative alternative still prevents full deadline credit.
- Durations have their own timing kind. Relative calendar references and ambiguous, invalid or yearless dates remain open. The exact timing wording is retained and the question asks for the missing detail.
- The primary clarification list now omits optional prompts. Those prompts remain accessible and retain their existing scoring decisions. For example, clarifying design style remains optional while an agreed booking workflow can resolve a blocker without changing the score.
- The selected mobile app fixture deliberately remains an expected gate mismatch. The old scenario labels were left intact apart from the documented presentation and timing-classification assertions.

### Browser and remaining limits

The actual Flask application was checked in headless Chrome and Edge 158 at 1440, 1280, 1024, 768 and 390 CSS pixels. Browser checks exercised the 10-day restaurant request, yearless and dotted deadlines, a non-restaurant website and an inventory application. The updated request was copied while the preview was closed, and its clipboard contents matched the generated text after Windows newline normalisation. Checks also covered explicit suggestion approval, the booking step with unchanged clarity, contradictory deadlines, timeline and history, Unicode evidence, edited brief and checklist state, opt-in storage and restoration. Mobile was emulated. No console errors were observed.

The parser intentionally leaves unresolved calendar formats and unsupported workflow language for review. Historic analyses with dated clarifications use the first recorded date as the initial reference for replay. A saved workspace whose legacy decision identifier is no longer recognised can still require manual recovery; its saved copy is retained. No new production or independent human verification was performed.


## Round 2 release verification

The final local release suite on Windows reported **425 Python passed**, one strict expected failure (G19, generic mobile project purpose) and one POSIX-only Gunicorn skip. **All eight JavaScript tests passed**. The 44 original and refinement fixtures remain covered. The later evaluation recorded 39 of 40 primary checks passing and 10 of 10 narrow holdout checks passing, with the known booking-phrasing omission documented in the evaluation.

Seven new regression checks cover matching a named list to an agreed page count, preserving and reconciling repeated tentative page evidence, assigning both requested content assets, flagging a contradictory page count, guiding unclear page answers, and respecting a payment provider exclusion. In prior dedicated browser checks, Chrome and Edge each applied 79 suggestions across seven synthetic project contexts. The sequential clarification reached 80% and the last booking decision passed the gate with that score unchanged.

The final Chrome and Edge release smoke run covered the restaurant and non-restaurant flows, deadline parsing, evidence highlighting, clarification and contradictions, the progression graph, copied brief and updated-request clipboard contents, checklist state, and restoration. The five viewport widths were 1440, 1280, 1024, 768 and 390 CSS pixels. Mobile was emulated. No browser console errors were observed.

The revised gate evaluates confirmed scope and core functionality for recognised profiles, plus applicable deadlines, page scope, content ownership, deliverables, budget contradictions, booking workflows and provider constraints. Optional questions remain discoverable without becoming blockers. Weights and the 60% guidance threshold are unchanged.

Rudra authored the reviewed budget, page-name, IST, server-stamped date and line-ending fixes in `ac86fbf` and `324f7d8`. OpenAI Codex significantly assisted the redesign, rule and reconciliation changes, and automated browser verification under Vishal’s direction. This run does not constitute independent human sign-off. The release is locally verified; Linux WSGI and full hosted checks remain deployment verification tasks.

## Targeted reliability candidate

See the [final reliability verification](final_reliability_verification.md) for the five hosted-baseline and local-browser comparisons, exact clipboard outputs, restaurant calculations, and current test counts. The comparison uses simulated AI-assisted scenarios with zero independent human participants.
