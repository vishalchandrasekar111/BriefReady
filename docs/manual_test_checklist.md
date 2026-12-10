# Independent BriefReady test checklist

Use synthetic data. Record your name, date, commit, browser version and any steps skipped or failed. Keep a screenshot or a short reproduction note for each failure. This checklist is for a future independent run.

## Start locally

From the project root, run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
node --test tests/test_workspace_storage.mjs
.\.venv\Scripts\python.exe -m flask --app app run
```

Open [BriefReady](http://127.0.0.1:5000/) in a fresh browser profile.

## Analysis and evidence

- [ ] Press **Analyse request** with an empty input. Confirm that the form shows a clear validation error.
- [ ] Choose **Load example**, then analyse it. Confirm **56.25%**, **2 of 6 resolved**, **Not passed**, and counts of **3 Confirmed**, **2 Unclear**, and **4 Missing**.
- [ ] Expand the scoring and critical decision details. Confirm that page scope, content ownership, delivery deadline and booking workflow remain open.
- [ ] Verify the copyable brief and the two initial checklist items, restaurant website and online table booking. The original request should match the input.
- [ ] Highlight the budget. In a separate request, place an emoji before two identical budget lines and verify that each highlight selects its own occurrence.
- [ ] Paste a harmless literal marker such as `<b>UNTRUSTED</b>`. It should appear as text. Confirm that an unsupported requirement goes to manual review.
- [ ] Analyse a request that explicitly excludes online payments and a contact form. Neither item should appear as a deliverable.

## Clarification, edits and copy

- [ ] Select **Use suggestion**, then try to apply it without checking client approval. The question should remain open and the score should stay the same. Check that deferring a decision also leaves the score unchanged.
- [ ] Restart the restaurant example. Record `ASAP` with the approval checked for the deadline. It should remain unclear and leave clarity at **56.25%**.
- [ ] Tick the website deliverable and edit the brief. Record these synthetic client-approved answers in order.

| Decision | Test answer | Expected clarity and gate |
| --- | --- | --- |
| Delivery deadline | `2026-12-20` | 61.25%, 3/6, Not passed |
| Page scope | `🗓️ Home page and menu page.` | 73.75%, 4/6, Not passed |
| Content responsibility | `The client will provide the content.` | 78.75%, 5/6, Not passed |
| Booking workflow | `Staff review and approve each booking.` | 78.75%, 6/6, Passed |

- [ ] Check that initial clarity remains **56.25%**, the progress chart records each step, and the text history shows the gate separately.
- [ ] Verify that the edited brief and ticked item remain. Highlight the page answer from history and confirm that the emoji and source text are preserved. Highlight the earlier `ASAP` evidence.
- [ ] Copy questions, the brief, and the checklist into a scratch editor. Confirm that suggestions are labelled and that checklist copy includes the ticked item. Cancel **Reset to generated brief** once and verify your edits remain. Then confirm reset and verify the newly generated brief.
- [ ] Record a deadline follow-up of `2026-12-22`. Confirm **73.75%**, **5/6**, **Not passed**, and access to both recorded answers.
- [ ] Start changing the request. Cancel the replacement prompt and verify that the current work remains open.

## Browser storage and layout

- [ ] Open DevTools storage and confirm that no `briefready.workspace` key exists before opting in. Read the privacy notice.
- [ ] Enable **Save workspace locally**, edit the brief and check an item. Refresh, choose **Restore saved workspace**, and verify the restored history, score, brief edit, and checkmark.
- [ ] If comfortable using DevTools, add a fake top-level score to that saved JSON. Restore again and verify that the calculated score remains correct.
- [ ] Switch the browser offline and try restoring. Bring it online and retry. The saved copy should survive the failure.
- [ ] Verify that **Clear saved data** removes the BriefReady key while leaving current work open. Verify that turning off saving removes the saved copy after confirmation. Try cancelling **New workspace**, then confirm it on the second attempt.
- [ ] At approximately 1440, 768 and 390 px, check for horizontal scrolling, clipped controls, readable status labels, and a legible chart with text history. Try a long requirement and show all questions.
- [ ] Tab through the request form, question editor, evidence controls and checklist. Check visible focus, logical order and labels. Repeat in another browser or on a physical device and note which was tested.

## Before public release

- [ ] Repeat the complete restaurant workflow on the deployed staging URL when one is available. Check HTTPS, JavaScript module loading, and clipboard controls.
- [ ] Inspect hosting logs and response headers using synthetic input. Verify that request bodies and answers are absent from logs, and that analysis, clarification and restore responses use `Cache-Control: no-store`.
