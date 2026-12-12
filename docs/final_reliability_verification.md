# Final targeted reliability verification

The earlier comparison run was an **AI-assisted simulated usability evaluation with zero human participants** on the hosted release at `e8417ec`. The same five synthetic inputs were replayed on the local candidate in isolated headless Chrome and Edge 158. This was automated browser verification. The submission PDF and hosted application remain unchanged.

## Root causes and corrections

- Conflicting inputs had no explicit authorised replacement path. The new supersession confirmation requires ordinary client approval as well. It removes old alternatives from active analysis, records their source evidence and history, and replays deterministically on restoration. Ordinary answers still reopen contradictions.
- The page recogniser previously missed contextual labels and counts. Explicit named lists and count checks now use the existing page vocabulary. Matching counts share one scoring decision with the names, and discrepancies remain visible.
- Independent matches for mutually exclusive values looked agreed. Recognised same-kind alternatives now share one unresolved choice with individual evidence. Supported payment methods and explicit bounded technology delegation retain their intended meaning.
- The objective matcher previously stopped at the product noun. It now recognises bounded purpose phrases and photography objectives. The matching clarification and brief pipeline retains the meaningful phrase.
- Review spans could expose filler left behind by extraction. Targeted fragment filtering suppresses the observed filler while preserving unsupported short requirements and meaningful text.

## Browser replay results

Chrome and Edge each submitted all five exact inputs, reviewed requirements and questions, applied demonstration answers, and copied the updated request. Every copied string matched its generated response after normalising Windows clipboard line endings. The e-commerce and mobile workspaces restored after reload. Historical evidence was highlighted from restored history. Initial extracted quotations matched the original input at their verified UTF-16 offsets. No browser exceptions were recorded.

| Scenario | Hosted baseline clarity and gate | Local candidate clarity and gate |
| --- | --- | --- |
| Freelance website developer | 73.75%, 2/4, Not passed → 78.75%, 4/5, Not passed | 73.75%, 4/4, Passed → 78.75%, 5/5, Passed |
| Small e-commerce business owner | 48.57%, 2/5, Not passed → 50%, 3/5, Not passed | 48.33%, 3/5, Not passed → 55%, 4/4, Passed |
| Inventory management software developer | 75%, 3/4, Not passed → 75%, 3/4, Not passed | 75%, 3/4, Not passed → 80%, 4/4, Passed |
| Photography business owner | 75%, 6/7, Not passed → 75%, 7/7, Passed | 75%, 6/7, Not passed → 75%, 7/7, Passed |
| Mobile application startup founder | 52.5%, 2/4, Not passed → 67.5%, 4/4, Passed | 52.5%, 3/4, Not passed → 67.5%, 4/4, Passed |

### 1. Freelance website developer

> Build a modern website for a local bike repair shop with a contact form. We need three pages: Home, Services and Contact. Budget is ₹30,000. Deliver by 30 December 2026.

The source already listed the three pages. Colon-delimited extraction now captures the complete list and its evidence, and the brief retains the bike repair shop purpose.

| Demonstration answer | Explicit supersession | Outcome and resulting state |
| --- | --- | --- |
| The client will provide the content and images. | No | Confirmed, 78.75%, 5/5, Passed |

Hosted baseline copied request

```text
Here is the project request as currently agreed.

Project scope
- website
- contact form
- Home, Services, Contact

Delivery and ownership
- Project budget: ₹30,000
- Delivery: by 30 December 2026
- The client will provide the content and images

Stated preferences and timing
- Design preference: modern

Pending decisions
- Project scope

Clarified with the client
- Scope and deliverables
- Responsibilities
```

Local candidate clipboard output

```text
Here is the project request as currently agreed.

Project scope
- website for a local bike repair shop
- contact form
- Home, Services and Contact

Delivery and ownership
- Project budget: ₹30,000
- Delivery: by 30 December 2026
- The client will provide the content and images

Stated preferences and timing
- Design preference: modern

Clarified with the client
- Responsibilities
```

### 2. Small e-commerce business owner

> Build an online store with a product catalogue, product search, shopping cart and online payments. No Stripe. Use Razorpay or maybe PayPal. Our project budget is ₹50,000 or ₹65,000. Customers pay ₹100 per booking. Launch by 2027-01-20.

The providers formerly looked like separate requirements. The shared choice now keeps both alternatives unresolved. Ordinary answers preserve the conflict. Explicit supersession records Razorpay and ₹50,000 while retaining the Stripe exclusion and keeping the customer fee outside the project budget.

| Demonstration answer | Explicit supersession | Outcome and resulting state |
| --- | --- | --- |
| Razorpay | No | Conflict, 48.33%, 3/5, Not passed |
| Razorpay | Yes | Confirmed, 50%, 4/5, Not passed |
| ₹50,000 | No | Conflict, 50%, 4/5, Not passed |
| ₹50,000 | Yes | Confirmed, 55%, 4/4, Passed |

Hosted baseline copied request

```text
Here is the project request as currently agreed.

Project scope
- online store
- product catalogue
- product search
- shopping cart
- online payments

Delivery and ownership
- Payment provider: Razorpay
- Delivery: by 2027-01-20

Exclusions
- Stripe

Pending decisions
- Project scope
- Project budget

Clarified with the client
- Functional requirements
```

Local candidate clipboard output

```text
Here is the project request as currently agreed.

Project scope
- online store
- product catalogue
- product search
- shopping cart
- online payments

Delivery and ownership
- Delivery: by 2027-01-20
- Payment provider: Razorpay
- Project budget: ₹50,000

Exclusions
- Stripe

Clarified with the client
- Functional requirements
- Budget
```

### 3. Inventory management software developer

> Build an inventory management application with inventory tracking, role-based access, CSV exports and email notifications. Include source code. The project budget is USD 4,000. Deliver by 2027-01-18. Deliver by 2027-01-25.

Ordinary approval still produces a conflict. Explicit supersession selects 25 January and keeps 18 January in historical evidence.

| Demonstration answer | Explicit supersession | Outcome and resulting state |
| --- | --- | --- |
| 2027-01-25 | No | Conflict, 75%, 3/4, Not passed |
| 2027-01-25 | Yes | Confirmed, 80%, 4/4, Passed |

Hosted baseline copied request

```text
Here is the project request as currently agreed.

Project scope
- inventory management application
- inventory tracking
- role-based access
- CSV exports
- email notifications
- source code

Delivery and ownership
- Project budget: USD 4,000

Pending decisions
- Delivery deadline
```

Local candidate clipboard output

```text
Here is the project request as currently agreed.

Project scope
- inventory management application
- inventory tracking
- role-based access
- CSV exports
- email notifications
- source code

Delivery and ownership
- Project budget: USD 4,000
- Delivery: 2027-01-25

Clarified with the client
- Deadline
```

### 4. Photography business owner

> Build a photography portfolio website with Home, Gallery and Contact pages, a contact form and appointment booking. No online payments. I will provide the photos. I need it in two weeks.

The page list already worked. The photography qualifier survives, and the booking answer still passes the gate without adding scoring credit.

| Demonstration answer | Explicit supersession | Outcome and resulting state |
| --- | --- | --- |
| Staff manually review and approve each booking. | No | Confirmed, 75%, 7/7, Passed |

Hosted baseline copied request

```text
Here is the project request as currently agreed.

Project scope
- portfolio website
- Home, Gallery and Contact pages
- contact form
- appointment booking
- Staff manually review and approve each booking

Delivery and ownership
- I will provide the photos
- Delivery: in two weeks

Exclusions
- online payments

Clarified with the client
- Functional requirements
```

Local candidate clipboard output

```text
Here is the project request as currently agreed.

Project scope
- photography portfolio website
- Home, Gallery and Contact pages
- contact form
- appointment booking
- Staff manually review and approve each booking

Delivery and ownership
- I will provide the photos
- Delivery: in two weeks

Exclusions
- online payments

Clarified with the client
- Functional requirements
```

### 5. Mobile application startup founder

> Build a simple mobile application for volunteer coordination with user registration, profile management, scheduling and push notifications. No online payments. We want it by 03/04/2027. Choose a suitable technology stack.

The purpose previously dropped out of the copied request. It is now present from initial extraction through the copied request and restoration. The ambiguous date still needs explicit clarification.

| Demonstration answer | Explicit supersession | Outcome and resulting state |
| --- | --- | --- |
| 3 April 2027 | No | Confirmed, 57.5%, 4/4, Passed |
| USD 8,000 | No | Confirmed, 67.5%, 4/4, Passed |

Hosted baseline copied request

```text
Here is the project request as currently agreed.

Project scope
- mobile application
- user registration
- profile management
- scheduling
- push notifications

Delivery and ownership
- Delivery: 3 April 2027
- Project budget: USD 8,000

Exclusions
- online payments

Decisions delegated to the developer
- Choose a suitable technology stack

Stated preferences and timing
- Design preference: simple

Clarified with the client
- Project objective
- Deadline
- Budget
```

Local candidate clipboard output

```text
Here is the project request as currently agreed.

Project scope
- mobile application for volunteer coordination
- user registration
- profile management
- scheduling
- push notifications

Delivery and ownership
- Delivery: 3 April 2027
- Project budget: USD 8,000

Exclusions
- online payments

Decisions delegated to the developer
- Choose a suitable technology stack

Stated preferences and timing
- Design preference: simple

Clarified with the client
- Deadline
- Budget
```

## Regression results

Windows: **454 Python tests passed**, one POSIX-only skip and one existing expected failure. **9 JavaScript tests passed**. New tests include repeated supersession, explicit approval, vendor exclusions, evidence and restoration, alternative grouping, page-count agreement and purpose retention.

### Restaurant clarity and gate

The category weights, formula and 60% guidance threshold are unchanged. The initial 56.25% is 15 objective + 6.25 scope + 20 functionality + 5 deadline + 10 budget. The standard answers yield the following trajectory.

| Step | Clarity | Critical gate |
| --- | ---: | --- |
| Initial | 56.25% | 2/4, Not passed |
| Approve deadline | 61.25% | 3/4, Not passed |
| Approve named pages | 73.75% | 4/5, Not passed |
| Approve content ownership | 78.75% | 5/6, Not passed |
| Approve booking workflow | 78.75% | 6/6, Passed |
| Ordinary contradictory date | 73.75% | 5/6, Not passed |
| Explicitly supersede with the final date | 78.75% | 6/6, Passed |

## Booking-workflow follow-up

A second client-approved answer can conflict with the first booking workflow without changing the active decision. When the two workflow modes conflict, the explicit supersession control lets the user confirm the final workflow. Earlier quotations remain visible and restore from history. A conflict about whether booking is required still needs its own clarification. Unsupported conflicts, such as a page count mismatch, direct the user to review both sources without recommending supersession.

The added regressions cover contradictory booking modes from the original request and from successive answers, historical evidence, score and gate recalculation, exact restoration, and the absence of supersession guidance or API permission for page-count conflicts.

## Remaining limits

Rule-based recognition remains bounded by supported project purposes, page names and choice wording. Unsupported phrases still need manual review. Supersession covers budgets, deadlines, payment providers, technology choices and conflicting booking workflows. The backend stores verified quotations in the returned workspace, and replay still depends on the original input and a valid history. Independent human testing and a hosted redeployment of this candidate were outside this run.
