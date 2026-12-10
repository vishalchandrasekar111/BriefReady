# BriefReady

BriefReady is Team Akatsuki’s Round 2 project for the CodeEncoders Hackathon.

- Team members are Vishal C and Rudra R.
- Development deadline is December 13, 2026 at 10:00 AM IST.
- Repository is [vishalchandrasekar111/BriefReady](https://github.com/vishalchandrasekar111/BriefReady).

## Problem statement

Freelancers and small development teams receive vague and incomplete client requests. BriefReady turns these requests into structured, actionable project briefs while keeping assumptions distinct from client-confirmed requirements.

## Technology stack

- Frontend uses HTML, CSS and JavaScript.
- Backend uses Python and Flask.
- Extraction uses regex, keyword matching and contextual rules.
- Store the rule library in JSON and browser project data in LocalStorage.
- Use Pytest for testing, Render for deployment, and Git and GitHub for version control.
- The core application must work without an AI API key. AI assistance is optional and outside the essential Round 2 scope.

## Mandatory Round 2 features

1. Accept a pasted client project request.
2. Preserve and display the original request.
3. Extract and classify requirements as Confirmed, Unclear or Missing.
4. Verify supporting quotations programmatically against the original request.
5. Let users click evidence to highlight it in the original request.
6. Detect vague terms, uncertainty and negation with contextual rules.
7. Display unrecognised text as “Not analysed — requires manual review”.
8. Calculate a Weighted Clarity Score.
9. Evaluate a Critical Requirement Gate.
10. Generate prioritised clarification questions.
11. Offer suggested resolution options and allow custom answers.
12. Let developers manually enter client-confirmed answers.
13. Recalculate clarity after confirmed updates.
14. Display initial and current clarity percentages.
15. Generate an editable and copyable project brief and deliverables checklist.

## Weighted Clarity Score

Clarity is the sum of each category’s weight multiplied by its status value.

| Category | Weight |
| --- | ---: |
| Project objective | 15% |
| Scope and deliverables | 25% |
| Functional requirements | 20% |
| Deadline | 10% |
| Budget | 10% |
| Responsibilities | 10% |
| Acceptance criteria | 10% |

| Status | Value |
| --- | ---: |
| Confirmed | 1.0 |
| Unclear | 0.5 |
| Missing | 0.0 |

- Below 60%, show “Major client clarification required” and still provide suggested resolutions and a draft brief.
- At 60% or above, prompt the developer to continue resolving remaining information gaps.
- Apply weights once per category to avoid double-counting individual requirements. Partially resolved categories must not automatically receive full marks.
- The threshold and weights are provisional design parameters and lack scientific validation.

## Critical Requirement Gate

Evaluate critical requirements independently using predefined JSON rules. For website projects, check project scope, main functionality, content responsibility and delivery deadline. A high clarity score cannot override unresolved critical requirements. Treat a passing gate as a readiness check that still requires human judgement and carries no guarantee of project success.

## Evidence verification

- Require a valid supporting quotation for every automatically extracted Confirmed or Unclear requirement.
- Store source identifiers and character positions for evidence highlighting.
- Exact matching verifies that the quoted text exists. Assess its interpretation separately.
- Never invent client requirements.

## Assisted iterative clarification

- Provide relevant questions and suggested resolution options for unresolved requirements.
- Label every suggested option “Suggestion — not from client.”
- Selecting a suggestion alone leaves the score unchanged. Only sufficiently clear, client-confirmed answers may update requirements and scores.
- Preserve original requirements and evidence when applying updates. Flag conflicting information and retain the existing information for review.
- Manual clarification is essential for Round 2. Automatic extraction from pasted client replies is a planned enhancement.

## Privacy and security

- Require neither login nor authentication. Use no database or mandatory external integrations.
- Process client requests in memory and never persist them on the server.
- Disable request-body logging.
- Validate inputs and safely render user-provided text.
- Provide an option to clear locally stored project information.

## Development order

1. Set up the project structure and Flask.
2. Implement input and original text display.
3. Implement requirement extraction and classification.
4. Implement quote verification and highlighting.
5. Implement the Weighted Clarity Score and Critical Requirement Gate.
6. Implement brief, checklist and question generation.
7. Implement manual clarification and score recalculation.
8. Integrate the frontend.
9. Test and deploy.

## Testing requirements

Test at least 15 manually labelled sample requests, including at least five clear requests, five vague requests, and five tricky requests involving negation, uncertainty or contradictions. Also test scoring accuracy, unsupported quotations, critical gate decisions, clarification updates, editing and copying.

## Planned Round 3 improvements

1. Improve extraction reliability.
2. Process client replies automatically.
3. Improve functional accessibility and usability.

## Development instructions

- Keep the application simple, modular and maintainable. Avoid unnecessary technologies and features.
- Work one module at a time and explain implementation decisions and testing results.
- Obtain the user’s approval before committing or pushing.
- Maintain truthful Git history and disclose significant AI assistance.
- Vishal handles application development. Rudra contributes genuine testing, feedback and documentation.
