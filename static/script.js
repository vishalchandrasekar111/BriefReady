"use strict";

const example = "Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.";
const get = (id) => document.getElementById(id);
const form = get("request-form");
const input = get("request-text");
const analyseButton = get("analyse-button");
const original = get("original-request");
const brief = get("brief-text");
const limit = Number(form.dataset.limit);
const statuses = { Confirmed: "good", Unclear: "warn", Missing: "bad" };
const priorities = { Critical: "bad", High: "warn", Normal: "neutral" };
const categoryOrder = [
    "Project objective", "Scope and deliverables", "Functional requirements",
    "Deadline", "Budget", "Responsibilities", "Acceptance criteria",
];
let pending = null;
let analysis = null;
let showAllQuestions = false;

function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
}

function setError(message = "", inputError = false) {
    const error = get("request-error");
    error.hidden = !message;
    error.textContent = message;
    input.setAttribute("aria-invalid", String(inputError));
}

function setLoading(loading, message = "") {
    analyseButton.disabled = loading;
    analyseButton.firstChild.textContent = loading ? "Analysing…" : "Analyse request ";
    get("overview").setAttribute("aria-busy", String(loading));
    get("analysis-status").textContent = message;
}

function clearHighlight() {
    original.textContent = analysis?.original_request ?? "";
    get("evidence-feedback").textContent = "";
    get("clear-highlight").hidden = true;
}

function resetResults() {
    analysis = null;
    showAllQuestions = false;
    get("overview-results").hidden = true;
    get("empty-overview").hidden = false;
    get("analysis-results").hidden = true;
    clearHighlight();
    brief.value = "";
    for (const id of ["score-rows", "requirement-counts", "gate-decisions", "requirement-groups",
        "question-list", "brief-sections", "checklist-items", "questions-feedback",
        "brief-feedback", "checklist-feedback"]) {
        get(id).replaceChildren();
    }
    get("score-details").open = false;
    get("gate-details").open = false;
}

function onInput() {
    const size = [...input.value].length;
    get("request-count").textContent = `${size.toLocaleString("en-IN")} / ${limit.toLocaleString("en-IN")} characters`;
    const tooLong = size > limit;
    setError(tooLong ? `Keep the request to ${limit.toLocaleString("en-IN")} characters or fewer.` : "", tooLong);
    if (pending) {
        pending.abort();
        pending = null;
    }
    if (analysis) resetResults();
    setLoading(false);
    return !tooLong;
}

function renderOverview(result) {
    const score = result.clarity_score;
    const gate = result.critical_gate;
    get("clarity-value").textContent = `${score.overall_percentage}%`;
    get("gauge-value").setAttribute("stroke-dasharray", `${score.overall_percentage} 100`);
    // A score just below the threshold can round up to the displayed threshold.
    const belowThreshold = score.overall_percentage < score.threshold_percentage
        || (score.overall_percentage === score.threshold_percentage
            && score.recommendation === "Major clarification required.");
    get("clarity-gauge").classList.toggle("below-threshold", belowThreshold);
    get("clarity-recommendation").textContent = score.recommendation;
    get("threshold-note").textContent = `${score.threshold_percentage}% is a provisional clarification threshold. Reaching it does not indicate readiness for development. The critical gate is evaluated independently.`;

    get("requirement-counts").replaceChildren(...Object.entries(statuses).map(([status, tone]) => {
        const count = element("div", undefined, `count ${tone}`);
        const value = result.requirements.filter((item) => item.status === status).length;
        count.append(element("dt", status), element("dd", value));
        return count;
    }));
    get("score-rows").replaceChildren(...categoryOrder.map((category) => {
        const detail = score.categories[category];
        const row = element("tr");
        const label = element("th", category);
        label.scope = "row";
        row.append(label, element("td", `${detail.weight}%`), element("td", `${detail.contribution} pts`));
        return row;
    }));

    const gateStatus = get("gate-status");
    gateStatus.className = `badge ${gate.status === "Passed" ? "good" : "bad"}`;
    gateStatus.textContent = gate.status;
    get("gate-counts").textContent = `${gate.resolved_count} of ${gate.total_applicable} resolved · ${gate.unresolved_count} unresolved`;
    const progress = get("gate-progress");
    progress.max = gate.total_applicable || 1;
    progress.value = gate.resolved_count;
    progress.hidden = gate.total_applicable === 0;
    get("gate-recommendation").textContent = gate.recommendation;
    const details = get("gate-details");
    details.open = false;
    details.hidden = !gate.decisions.length;
    get("gate-decisions").replaceChildren(...gate.decisions.map((decision) => {
        const item = element("li");
        const tone = decision.status === "Resolved" ? "good" : "warn";
        item.append(element("strong", decision.label), element("span", decision.status, `badge ${tone}`));
        if (decision.reason) item.append(element("p", decision.reason, "muted small"));
        return item;
    }));
}

function verifiedSpan(row, result) {
    const evidence = row.evidence_verification;
    if (evidence?.status !== "Verified" || row.source_id !== result.source_id) return null;
    const { utf16_start: start, utf16_end: end } = evidence;
    const source = result.original_request;
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 0 || start >= end || end > source.length) return null;
    if (source.slice(start, end) !== row.quotation) return null;
    return { start, end };
}

function highlightEvidence(row, span, result) {
    const source = result.original_request;
    const mark = element("mark", source.slice(span.start, span.end));
    original.replaceChildren(source.slice(0, span.start), mark, source.slice(span.end));
    get("evidence-feedback").textContent = `Showing evidence for ${row.description}.`;
    get("clear-highlight").hidden = false;
    original.focus({ preventScroll: true });
    mark.scrollIntoView({ block: "nearest" });
}

function requirementItem(row, result) {
    const item = element("li");
    item.append(element("strong", row.description), element("p", row.reason, "muted small"));
    if (row.quotation) item.append(element("p", row.quotation, "quotation small"));
    const span = verifiedSpan(row, result);
    if (span) {
        const button = element("button", "Highlight evidence", "text-button evidence-button");
        button.type = "button";
        button.setAttribute("aria-label", `Highlight evidence for ${row.description}`);
        button.addEventListener("click", () => highlightEvidence(row, span, result));
        item.append(button);
    } else if (row.evidence_verification?.status === "Invalid") {
        item.append(element("p", row.evidence_verification.reason, "form-error"));
    }
    return item;
}

function group(title, tone, items) {
    const section = element("section", undefined, "requirement-group");
    const heading = element("h3");
    heading.append(element("span", title, `badge ${tone}`));
    section.append(heading);
    if (!items.length) section.append(element("p", "No items.", "small muted"));
    else {
        const list = element("ul");
        list.append(...items);
        section.append(list);
    }
    return section;
}

function renderRequirements(result) {
    clearHighlight();
    const rows = result.requirements;
    const excluded = (row) => row.status === "Confirmed" && row.polarity === "exclusion"
        && row.evidence_verification?.status === "Verified";
    const groups = Object.entries(statuses).map(([status, tone]) =>
        group(status, tone, rows.filter((row) => row.status === status && !excluded(row))
            .map((row) => requirementItem(row, result))));
    const exclusions = rows.filter(excluded).map((row) => requirementItem(row, result));
    if (exclusions.length) groups.push(group("Confirmed exclusions", "neutral", exclusions));
    if (result.manual_review.length) {
        groups.push(group("Unanalysed text · manual review", "warn",
            result.manual_review.map((item) => element("li", item.quotation, "quotation small"))));
    }
    get("requirement-groups").replaceChildren(...groups);
}

function visibleQuestions() {
    return showAllQuestions ? analysis.clarifications.all_questions : analysis.clarifications.prioritised_questions;
}

function renderQuestions() {
    const { all_questions: all, prioritised_questions: first } = analysis.clarifications;
    const list = get("question-list");
    list.replaceChildren(...visibleQuestions().map((question) => {
        const item = element("li");
        const heading = element("h3", question.question);
        item.append(element("span", question.priority, `badge ${priorities[question.priority] ?? "neutral"}`),
            heading, element("p", question.reason, "muted small"));
        if (question.suggested_options.length) {
            const options = element("ul", undefined, "suggestions");
            for (const option of question.suggested_options) {
                const choice = element("li");
                choice.append(element("strong", option.label), ` ${option.text}`);
                options.append(choice);
            }
            item.append(options);
        }
        return item;
    }));
    if (!all.length) list.append(element("li", "No open clarification questions."));
    const toggle = get("toggle-questions");
    toggle.hidden = all.length <= first.length;
    toggle.textContent = showAllQuestions ? "Show prioritised questions" : `Show all ${all.length} questions`;
    toggle.setAttribute("aria-expanded", String(showAllQuestions));
    get("copy-questions").disabled = !all.length;
}

function renderBrief(result) {
    brief.value = result.project_brief_text;
    const sections = Object.values(result.project_brief.categories);
    const confirmed = sections.flatMap((section) => section.confirmed_requirements);
    const unresolved = sections.flatMap((section) => section.to_be_confirmed);
    get("brief-sections").replaceChildren(...[
        ["Confirmed information", confirmed],
        ["To be confirmed", unresolved],
    ].map(([label, entries]) => {
        const section = element("div");
        section.append(element("h3", label));
        if (!entries.length) section.append(element("p", "No items.", "muted small"));
        else {
            const list = element("ul");
            list.append(...entries.map((item) => element("li", item.description, "small")));
            section.append(list);
        }
        return section;
    }));
    const items = get("checklist-items");
    items.replaceChildren(...result.deliverables_checklist.map((entry) => {
        const item = element("li");
        const label = element("label");
        const box = element("input");
        box.type = "checkbox";
        box.id = entry.id;
        box.checked = entry.checked;
        label.append(box, element("span", entry.description));
        item.append(label);
        return item;
    }));
    if (!result.deliverables_checklist.length) items.append(element("li", "No confirmed deliverables yet.", "muted small"));
    get("copy-checklist").disabled = !result.deliverables_checklist.length;
}

function render(result) {
    analysis = result;
    renderOverview(result);
    renderRequirements(result);
    renderQuestions();
    renderBrief(result);
    get("empty-overview").hidden = true;
    get("overview-results").hidden = false;
    get("analysis-results").hidden = false;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!onInput()) {
        input.focus();
        return;
    }
    const text = input.value;
    if (!text.trim()) {
        setError("Enter a project request before analysing.", true);
        input.focus();
        return;
    }
    resetResults();
    const controller = new AbortController();
    pending = controller;
    setLoading(true, "Analysing the client request…");
    try {
        const response = await fetch(form.dataset.endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ request: text }),
            signal: controller.signal,
        });
        const result = await response.json();
        if (pending !== controller || input.value !== text) return;
        if (!response.ok) {
            setError(result.error ?? "The request could not be analysed.");
            setLoading(false);
            return;
        }
        render(result);
        setLoading(false, "Analysis complete.");
    } catch {
        if (pending !== controller) return;
        resetResults();
        setError("Analysis could not be completed. Check your connection and try again.");
        setLoading(false);
    } finally {
        if (pending === controller) pending = null;
    }
});

function replaceInput(value) {
    input.value = value;
    onInput();
    input.focus();
}

input.addEventListener("input", onInput);
get("load-example").addEventListener("click", () => replaceInput(example));
get("clear-input").addEventListener("click", () => replaceInput(""));
get("clear-highlight").addEventListener("click", () => {
    clearHighlight();
    original.focus();
});
get("toggle-questions").addEventListener("click", () => {
    showAllQuestions = !showAllQuestions;
    renderQuestions();
    get("questions-feedback").textContent = "";
});
get("reset-brief").addEventListener("click", () => {
    brief.value = analysis.project_brief_text;
    get("brief-feedback").textContent = "Generated brief restored.";
});

async function copyText(text, feedbackId, label) {
    const current = analysis;
    let copied = false;
    try {
        await navigator.clipboard.writeText(text);
        copied = true;
    } catch {
        if (analysis !== current) return;
        const previousFocus = document.activeElement;
        const buffer = element("textarea", undefined, "clipboard-buffer");
        buffer.value = text;
        buffer.readOnly = true;
        document.body.append(buffer);
        buffer.select();
        try {
            copied = document.execCommand("copy");
        } catch {
            copied = false;
        } finally {
            buffer.remove();
            previousFocus?.focus({ preventScroll: true });
        }
    }
    if (analysis === current) {
        get(feedbackId).textContent = copied
            ? `${label} copied.`
            : "Clipboard access is unavailable. Select the text and copy it manually.";
    }
}

get("copy-brief").addEventListener("click", () => copyText(brief.value, "brief-feedback", "Brief"));
get("copy-questions").addEventListener("click", () => {
    const text = showAllQuestions
        ? visibleQuestions().map((item, index) => [
            `${index + 1}. [${item.priority}] ${item.question}`,
            ...item.suggested_options.map((option) => `   - ${option.label} ${option.text}`),
        ].join("\n")).join("\n")
        : analysis.clarifications.prioritised_questions_text;
    return copyText(text, "questions-feedback", "Questions");
});
get("copy-checklist").addEventListener("click", () => {
    const text = analysis.deliverables_checklist.map((item) =>
        `- [${get(item.id).checked ? "x" : " "}] ${item.description}`).join("\n");
    return copyText(text, "checklist-feedback", "Checklist");
});

onInput();
