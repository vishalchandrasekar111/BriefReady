import {
    createWorkspaceStorage, hasWorkspaceEdits, normalizeLineEndings, WorkspaceDataError,
} from "./workspace_storage.mjs";

const example = "Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.";
const get = (id) => document.getElementById(id);
const form = get("request-form");
const input = get("request-text");
const analyseButton = get("analyse-button");
const original = get("original-request");
const brief = get("brief-text");
const limit = Number(form.dataset.limit);
const answerLimit = Number(form.dataset.answerLimit);
const storage = createWorkspaceStorage(() => window.localStorage, {
    request: limit, answer: answerLimit, history: Number(form.dataset.historyLimit),
});
const saveToggle = get("save-workspace");
const statuses = { Confirmed: "good", Unclear: "warn", Missing: "bad" };
const priorities = { Critical: "bad", High: "warn", Normal: "neutral" };
const categoryOrder = [
    "Project objective", "Scope and deliverables", "Functional requirements",
    "Deadline", "Budget", "Responsibilities", "Acceptance criteria",
];
let pending = null;
let analysis = null;
let showAllQuestions = false;
let activeView = "brief";
let selectedDecision = null;
const viewButtons = [...document.querySelectorAll("[data-view]")];
const wideLayout = matchMedia("(min-width: 1150px)");
wideLayout.addEventListener("change", ({ matches }) => {
    get("source-panel").open = matches;
});

function showView(view, focus = false) {
    activeView = view;
    const feedback = get("clarification-status");
    const slot = get(view === "clarifications" ? "question-feedback" : "workspace-feedback");
    if (feedback.parentElement !== slot) slot.append(feedback);
    get("open-insights").hidden = view === "insights";
    for (const button of viewButtons) {
        const active = button.dataset.view === view;
        get(button.dataset.view).hidden = !active;
        if (active) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
    }
    if (focus) {
        const heading = get(view).querySelector("h2");
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
        window.scrollTo(0, 0);
    }
}

function setRequestMode(editing) {
    get("welcome").hidden = !editing;
    get("analysis-results").hidden = editing || !analysis;
    get("back-to-brief").hidden = !editing || !analysis;
}

function focusInspector() {
    const heading = get("question-inspector").querySelector("h3");
    if (heading) {
        heading.tabIndex = -1;
        heading.focus();
    }
}

function openDecision(item) {
    const questions = analysis.clarifications.all_questions;
    const exact = questions.find((question) => question.decision_id === item.decision_id);
    const related = questions.filter((question) =>
        question.requirement_ids.some((id) => item.requirement_ids?.includes(id)));
    const target = exact ?? (related.length === 1 ? related[0] : null);
    if (target) {
        selectedDecision = target.decision_id;
        if (target.optional) get("optional-questions").open = true;
        else if (!visibleQuestions().some((question) => question.id === target.id)) showAllQuestions = true;
        renderQuestions();
    }
    showView("clarifications", true);
    if (target) focusInspector();
}
let savingEnabled = false;
let savedAvailable = false;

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
    analyseButton.firstChild.textContent = loading ? "Analysing…" : "Create project brief ";
    get("overview").setAttribute("aria-busy", String(loading));
    get("analysis-status").textContent = message;
}

function clearHighlight() {
    original.textContent = analysis?.original_request ?? "";
    get("source-title").textContent = "Original client request";
    get("evidence-feedback").textContent = "";
    get("clear-highlight").hidden = true;
}

function resetResults() {
    analysis = null;
    showAllQuestions = false;
    get("overview-results").hidden = true;
    selectedDecision = null;
    setRequestMode(true);
    showView("brief");
    setBriefEditing(false);
    get("source-panel").open = wideLayout.matches;
    get("updated-request").open = false;
    get("optional-questions").open = false;
    get("updated-request-feedback").textContent = "";
    clearHighlight();
    brief.value = "";
    for (const id of ["score-rows", "gate-decisions", "requirement-groups",
        "question-list", "brief-sections", "checklist-items", "questions-feedback",
        "brief-feedback", "checklist-feedback", "clarification-status", "history-list",
        "timeline-chart", "timeline-points"]) {
        get(id).replaceChildren();
    }
    get("score-details").open = false;
    get("gate-details").open = false;
    get("clarification-history").hidden = true;
    get("clarifications").setAttribute("aria-busy", "false");
}

function updateRequestCount() {
    const size = [...input.value].length;
    get("request-count").textContent = `${size.toLocaleString("en-IN")} / ${limit.toLocaleString("en-IN")} characters`;
    const tooLong = size > limit;
    setError(tooLong ? `Keep the request to ${limit.toLocaleString("en-IN")} characters or fewer.` : "", tooLong);
    return !tooLong;
}

function onInput() {
    if (pending) {
        pending.abort();
        pending = null;
    }
    if (analysis) resetResults();
    setLoading(false);
    return updateRequestCount();
}

function confirmAnalysisReplacement() {
    if (!analysis) return true;
    const anyChecked = analysis.deliverables_checklist.some((item) => get(item.id)?.checked);
    if (!hasWorkspaceEdits(analysis, brief.value, anyChecked)) return true;
    const savedNotice = savingEnabled ? " Local saving can replace the saved copy." : "";
    return window.confirm(`Replacing this analysis discards its current clarification history, brief edits and checklist selections.${savedNotice} Continue?`);
}

function svgNode(tag, attributes, text) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    if (text !== undefined) node.textContent = text;
    return node;
}

function renderTimeline(points) {
    const chart = get("timeline-chart");
    const list = get("timeline-points");
    const hasClarifications = points.length > 1;
    get("timeline-empty").hidden = hasClarifications;
    get("timeline-content").hidden = !hasClarifications;
    chart.replaceChildren();
    list.replaceChildren();
    if (!hasClarifications) return;

    const last = points.length - 1;
    const x = (index) => 36 + (288 * index / last);
    const y = (percentage) => 105 - percentage * 0.91;
    for (const tick of [0, 50, 100]) {
        const height = y(tick);
        chart.append(
            svgNode("line", { x1: 36, x2: 324, y1: height, y2: height, class: "chart-grid" }),
            svgNode("text", { x: 30, y: height + 3, "text-anchor": "end" }, `${tick}%`),
        );
    }
    chart.append(svgNode("polyline", {
        points: points.map((point, index) => `${x(index)},${y(point.clarity_percentage)}`).join(" "),
        class: "chart-line",
    }));
    const labelEvery = Math.ceil(last / 5);
    points.forEach((point, index) => {
        const marker = svgNode("circle", { cx: x(index), cy: y(point.clarity_percentage), r: 3.5 });
        marker.append(svgNode("title", {}, `${point.label} · ${point.clarity_percentage}%`));
        chart.append(marker);
        if (index === last || index % labelEvery === 0) {
            chart.append(svgNode("text", { x: x(index), y: 120, "text-anchor": "middle" }, index || "Start"));
        }
        const item = element("li");
        const gate = point.total_applicable
            ? `Critical gate · ${point.gate_status} · ${point.resolved_count} of ${point.total_applicable} resolved`
            : "Critical gate · Cannot evaluate — project type unknown";
        item.append(element("strong", `${point.label} · ${point.clarity_percentage}%`),
            element("span", index ? `${point.outcome} · ${gate}` : gate, "muted small"));
        list.append(item);
    });
}

function renderOverview(result) {
    const score = result.clarity_score;
    const gate = result.critical_gate;
    const progressChange = result.clarity_progress;
    get("initial-clarity").textContent = `${progressChange.initial_percentage}%`;
    get("current-clarity").textContent = `${progressChange.current_percentage}%`;
    const delta = progressChange.difference_points;
    get("clarity-difference").textContent = `${delta > 0 ? "+" : ""}${delta} pp`;
    renderTimeline(result.clarity_timeline);
    get("clarity-value").textContent = `${score.overall_percentage}%`;
    get("gauge-value").setAttribute("stroke-dasharray", `${score.overall_percentage} 100`);
    // A score just below the threshold can round up to the displayed threshold.
    const belowThreshold = score.overall_percentage < score.threshold_percentage
        || (score.overall_percentage === score.threshold_percentage
            && score.recommendation === "Major clarification required.");
    get("clarity-gauge").classList.toggle("below-threshold", belowThreshold);
    get("insights-recommendation").textContent = get("clarity-recommendation").textContent = score.recommendation;
    get("insights-note").textContent = get("threshold-note").textContent = `${score.threshold_percentage}% is a provisional clarification threshold. Reaching it does not indicate readiness for development. The critical gate is evaluated independently.`;

    get("score-rows").replaceChildren(...categoryOrder.map((category) => {
        const detail = score.categories[category];
        const row = element("tr");
        const label = element("th", category);
        label.scope = "row";
        row.append(label, element("td", `${detail.weight}%`), element("td", `${detail.contribution} pts`));
        return row;
    }));

    const gateStatus = get("gate-status");
    const gateTone = gate.status === "Passed" ? "good" : (gate.requires_manual_review ? "warn" : "bad");
    gateStatus.className = `badge ${gateTone}`;
    gateStatus.textContent = gate.status_label ?? gate.status;
    get("gate-counts").textContent = gate.requires_manual_review
        ? "Project type not confirmed — website or software profile required."
        : `${gate.resolved_count} of ${gate.total_applicable} resolved · ${gate.unresolved_count} unresolved`;
    const progress = get("gate-progress");
    progress.max = gate.total_applicable || 1;
    progress.value = gate.resolved_count;
    progress.hidden = gate.total_applicable === 0;
    get("gate-recommendation").textContent = gate.recommendation;
    get("review-blockers").hidden = gate.status === "Passed";
    const details = get("gate-details");
    details.open = false;
    details.hidden = !gate.decisions.length;
    get("gate-decisions").replaceChildren(...gate.decisions.map((decision) => {
        const item = element("li");
        const tone = decision.status === "Resolved" ? "good" : "warn";
        item.append(element("strong", decision.label), element("span", decision.status, `badge ${tone}`));
        if (decision.reason) {
            const action = element("button", "Clarify", "text-button");
            action.type = "button";
            action.addEventListener("click", () => openDecision(decision));
            item.append(element("p", decision.reason, "muted small"), action);
        }
        return item;
    }));
}

function verifiedSpan(row, result) {
    const evidence = row.evidence_verification;
    if (evidence?.status !== "Verified") return null;
    const { utf16_start: start, utf16_end: end } = evidence;
    const source = result.sources[row.source_id];
    if (typeof source !== "string") return null;
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 0 || start >= end || end > source.length) return null;
    if (source.slice(start, end) !== row.quotation) return null;
    return { start, end, source };
}

function highlightEvidence(row, span, result) {
    const { source } = span;
    get("source-title").textContent = row.source_id === result.source_id
        ? "Original client request" : "Recorded client answer";
    const mark = element("mark", source.slice(span.start, span.end));
    original.replaceChildren(source.slice(0, span.start), mark, source.slice(span.end));
    get("evidence-feedback").textContent = `Showing evidence for ${row.description}.`;
    get("clear-highlight").hidden = false;
    get("source-panel").open = true;
    original.focus({ preventScroll: true });
    mark.scrollIntoView({ block: "nearest" });
}

function requirementItem(row, result) {
    const item = element("li");
    item.append(element("span", row.category, "entry-category"),
        element("strong", row.description));
    if (row.delegated) item.append(element("span", "Delegated choice", "badge neutral"));
    const button = evidenceButton(row, result, "View evidence");
    if (button) item.append(button);
    const invalid = row.evidence_verification?.status === "Invalid";
    const gateConflict = result.critical_gate.decisions.find((decision) =>
        /contradict|conflict/i.test(decision.reason ?? "") && decision.supporting_requirement_ids.includes(row.id));
    const scoreConflict = result.clarity_score.categories[row.category].decisions.some((decision) =>
        decision.conflicting && (row.decision_id ? decision.decision_id === row.decision_id
            : decision.descriptions.includes(row.description)));
    const conflict = gateConflict?.reason ?? (row.conflicting || scoreConflict ? "This decision has conflicting evidence." : "");
    if (invalid || conflict || /contradict|conflict|both an inclusion and an exclusion/i.test(row.reason)) {
        item.append(element("p", invalid ? row.evidence_verification.reason : conflict || row.reason, "form-error"));
    }
    if (row.quotation || !invalid && row.reason) {
        const details = element("details", undefined, "requirement-details");
        details.append(element("summary", row.quotation ? "Quotation and classification" : "Classification details"));
        if (row.quotation) details.append(element("p", row.quotation, "quotation small"));
        if (!invalid && row.reason) details.append(element("p", row.reason, "muted small"));
        item.append(details);
    }
    const earlier = (row.previous_evidence ?? []).map((proof) =>
        evidenceButton(proof, result, "Highlight earlier evidence")).filter(Boolean);
    if (earlier.length) {
        const details = element("details", undefined, "earlier-evidence");
        details.append(element("summary", "Earlier evidence"), ...earlier);
        item.append(details);
    }
    return item;
}

function evidenceButton(row, result, label = "Highlight evidence") {
    const span = verifiedSpan(row, result);
    if (span) {
        const button = element("button", label, "text-button evidence-button");
        button.type = "button";
        button.setAttribute("aria-label", `${label} for ${row.description}`);
        button.addEventListener("click", () => highlightEvidence(row, span, result));
        return button;
    }
    return null;
}

function group(title, tone, items, total = items.length) {
    const section = element("section", undefined, "requirement-group");
    const heading = element("h3");
    heading.append(title, element("span", total, `badge ${tone}`));
    section.append(heading);
    const meaning = {
        Confirmed: "Decisions supported by verified client evidence.",
        Unclear: "Decisions that need clarification or review.",
        Missing: "Relevant information the client has yet to provide.",
    }[title];
    if (meaning) section.append(element("p", meaning, "muted small"));
    if (!total) section.append(element("p", "No items.", "small muted"));
    if (items.length) {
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
    const optionalIds = new Set(result.clarifications.all_questions
        .filter((question) => question.optional).flatMap((question) => question.requirement_ids));
    const groups = Object.entries(statuses).map(([status, tone]) => {
        const entries = rows.filter((row) => row.status === status && !excluded(row));
        const optional = status === "Missing" ? entries.filter((row) => optionalIds.has(row.id)) : [];
        const section = group(status, tone, entries.filter((row) => !optional.includes(row))
            .map((row) => requirementItem(row, result)), entries.length);
        if (optional.length) {
            const details = element("details", undefined, "optional-details");
            const list = element("ul");
            list.append(...optional.map((row) => requirementItem(row, result)));
            details.append(element("summary", `Optional details (${optional.length})`), list);
            section.append(details);
        }
        return section;
    });
    const exclusions = rows.filter(excluded).map((row) => requirementItem(row, result));
    if (exclusions.length) groups.push(group("Confirmed exclusions", "neutral", exclusions));
    if (result.manual_review.length) {
        groups.push(group("Unanalysed text · manual review", "warn",
            result.manual_review.map((item) => element("li", item.quotation, "quotation small"))));
    }
    get("requirement-groups").replaceChildren(...groups);
}

function visibleQuestions() {
    return showAllQuestions
        ? analysis.clarifications.all_questions.filter((question) => !question.optional)
        : analysis.clarifications.prioritised_questions;
}

function answerEditor(decisionId, editorId, allowDefer = true, canSupersede = false) {
    const details = get("answer-editor-template").content.firstElementChild.cloneNode(true);
    const editor = details.querySelector("form");
    const answer = editor.querySelector("textarea");
    const approval = editor.querySelector("input");
    const supersession = element("input");
    supersession.type = "checkbox";
    supersession.name = "supersedes";
    if (canSupersede) {
        const label = element("label", undefined, "approval-label");
        label.append(supersession, " The client confirmed that this final answer replaces all previous alternatives for this decision.");
        approval.closest("label").after(label);
    }
    const defer = editor.querySelector("[data-defer]");
    const error = editor.querySelector(".form-error");
    error.id = `error-${editorId}`;
    answer.setAttribute("aria-describedby", error.id);
    approval.setAttribute("aria-describedby", error.id);
    defer.hidden = !allowDefer;
    const saving = get("clarifications").getAttribute("aria-busy") === "true";
    for (const control of editor.querySelectorAll("button, textarea, input")) control.disabled = saving;
    const showError = (message = "") => {
        error.textContent = message;
        error.hidden = !message;
        return error.isConnected;
    };
    answer.addEventListener("input", () => {
        approval.checked = false;
        supersession.checked = false;
        showError();
    });
    approval.addEventListener("change", () => showError());
    editor.addEventListener("submit", (event) => {
        event.preventDefault();
        if (!answer.value.trim() || [...answer.value].length > answerLimit) {
            showError(`Enter a client answer of 1 to ${answerLimit} characters.`);
            answer.focus();
            return;
        }
        if (!approval.checked) {
            showError("Confirm that the client provided or approved this answer.");
            approval.focus();
            return;
        }
        void applyClarification({
            action: "answer", decision_id: decisionId, answer: answer.value, client_approved: true,
            ...(canSupersede && supersession.checked ? { supersedes: true } : {}),
        }, showError);
    });
    defer.addEventListener("click", () => {
        void applyClarification({ action: "defer", decision_id: decisionId }, showError);
    });
    return {
        details,
        prefill(value) {
            if (pending) return;
            details.open = true;
            answer.value = value;
            approval.checked = false;
            supersession.checked = false;
            showError();
            answer.focus();
        },
    };
}

function renderQuestions() {
    const { all_questions: all, prioritised_questions: first } = analysis.clarifications;
    const list = get("question-list");
    const available = visibleQuestions();
    const optional = all.filter((question) => question.optional);
    const selected = [...available, ...optional].find((question) => question.decision_id === selectedDecision)
        ?? available[0];
    selectedDecision = selected?.decision_id ?? null;
    const renderItem = (question) => {
        const item = element("li");
        const button = element("button", undefined, "decision-link");
        button.type = "button";
        button.setAttribute("aria-controls", "question-inspector");
        button.setAttribute("aria-pressed", String(question === selected));
        button.append(element("span", question.priority, `badge ${priorities[question.priority] ?? "neutral"}`),
            element("span", question.decision_id.startsWith("design:") ? "Design preferences" : question.label));
        button.addEventListener("click", () => {
            if (selectedDecision !== question.decision_id) {
                selectedDecision = question.decision_id;
                renderQuestions();
            }
            focusInspector();
        });
        item.append(button);
        return item;
    };
    list.replaceChildren(...available.map(renderItem));
    const optionalPanel = get("optional-questions");
    optionalPanel.hidden = !optional.length;
    optionalPanel.querySelector("summary").textContent = `Optional details (${optional.length})`;
    get("optional-question-list").replaceChildren(...optional.map(renderItem));
    const inspector = get("question-inspector");
    inspector.replaceChildren();
    if (!selected) {
        inspector.append(element("p", optional.length ? "No priority questions. Choose an optional detail to clarify it." : "No open clarification questions."));
    } else {
        const editor = answerEditor(selected.decision_id, selected.id, true, selected.can_supersede);
        const related = analysis.requirements.filter((item) => selected.requirement_ids.includes(item.id));
        const hasEvidence = related.some((row) => verifiedSpan(row, analysis));
        const prompt = hasEvidence && selected.requirement_kind !== "features"
            ? selected.question.split(" Items to clarify — ")[0] : selected.question;
        inspector.append(element("span", selected.priority, `badge ${priorities[selected.priority] ?? "neutral"}`),
            element("h3", prompt));
        if (selected.reason !== "No matching inclusion was found for this decision.") {
            inspector.append(element("p", selected.reason, "muted small"));
        }
        for (const row of related) {
            const evidence = evidenceButton(row, analysis);
            if (evidence) inspector.append(element("p", row.quotation, "quotation small"), evidence);
        }
        if (selected.can_supersede) {
            for (const record of analysis.clarification_history) {
                if (record.outcome !== "Conflict" || record.entry.decision_id !== selected.decision_id
                    || !record.evidence || related.some((row) => row.quotation === record.evidence.quotation)) continue;
                const proof = { ...record.evidence, description: selected.label };
                const button = evidenceButton(proof, analysis, "Highlight earlier answer");
                if (button) inspector.append(element("p", proof.quotation, "quotation small"), button);
            }
        }
        if (selected.suggested_options.length) {
            const options = element("ul", undefined, "suggestions");
            for (const option of selected.suggested_options) {
                const choice = element("li");
                const use = element("button", option.text, "button secondary use-suggestion");
                use.type = "button";
                use.disabled = get("clarifications").getAttribute("aria-busy") === "true";
                use.setAttribute("aria-label", `Use suggestion: ${option.text}`);
                use.addEventListener("click", () => editor.prefill(option.text));
                choice.append(use);
                options.append(choice);
            }
            inspector.append(element("p", "Suggested answers require client approval.", "suggestion-note small"), options);
        }
        editor.details.open = true;
        inspector.append(editor.details);
    }
    const toggle = get("toggle-questions");
    const importantCount = all.length - optional.length;
    toggle.hidden = importantCount <= first.length;
    toggle.textContent = showAllQuestions ? "Show prioritised questions" : `Show all ${importantCount} priority questions`;
    toggle.setAttribute("aria-expanded", String(showAllQuestions));
    get("copy-questions").disabled = !all.length;
}

function renderHistory(result) {
    const open = new Set(result.clarifications.all_questions.map((question) => question.decision_id));
    const latest = new Map(result.clarification_history.filter((item) => item.outcome === "Confirmed")
        .map((item) => [item.entry.decision_id, item.id]));
    get("clarification-history").hidden = result.clarification_history.length === 0;
    get("history-list").replaceChildren(...result.clarification_history.map((record, index) => {
        const item = element("li");
        const name = record.target.label;
        const tone = { Confirmed: "good", Unclear: "warn", Deferred: "neutral", Conflict: "bad" }[record.outcome];
        const titles = { Confirmed: "Resolved", Unclear: "Needs clarification", Conflict: "Conflict", Deferred: "Deferred" };
        item.append(element("span", titles[record.outcome], `badge ${tone}`), element("h4", name));
        const change = result.clarity_timeline[index + 1].clarity_percentage - result.clarity_timeline[index].clarity_percentage;
        const date = record.entry.recorded_on ?? "Date not recorded";
        const delta = change ? ` · ${change > 0 ? "+" : ""}${change.toFixed(2)} pp` : "";
        item.append(element("p", date + delta, "muted small"));
        if (record.entry.answer) item.append(element("p", record.entry.answer, "quotation small"));
        const details = element("details");
        details.append(element("summary", "Outcome details"), element("p", record.reason, "muted small"));
        if (record.evidence) {
            const evidence = evidenceButton({ ...record.evidence, description: name }, result, "Highlight recorded answer");
            if (evidence) details.append(evidence);
        }
        for (const row of result.historical_requirements ?? []) {
            if (row.superseded_by !== record.id) continue;
            details.append(element("p", `Superseded · ${row.quotation ?? row.description}`, "quotation small"));
            const button = evidenceButton(row, result, "Highlight superseded evidence");
            if (button) details.append(button);
        }
        item.append(details);
        if (record.outcome === "Confirmed" && !open.has(record.entry.decision_id)
            && latest.get(record.entry.decision_id) === record.id) {
            const editor = answerEditor(record.entry.decision_id, record.id, false);
            editor.details.querySelector("summary").textContent = "Record a follow-up answer";
            item.append(editor.details);
        }
        return item;
    }));
}

function renderBrief(result, preserved = {}) {
    brief.value = preserved.brief ?? result.project_brief_text;
    const { categories, confirmed_exclusions: exclusions } = result.project_brief;
    const optional = [];
    function decisionLink(item, label) {
        const button = element("button", label, "text-button inline-decision");
        button.type = "button";
        button.addEventListener("click", () => openDecision(item));
        return button;
    }
    const sections = categoryOrder.flatMap((category) => {
        const data = categories[category];
        const section = element("section", undefined, "document-section");
        const content = element("ul");
        section.append(element("h3", category), content);
        for (const item of data.confirmed_requirements) {
            const entry = element("li", item.description, "confirmed-entry");
            if (item.delegated) entry.append(" ", element("span", "Delegated choice", "badge neutral"));
            content.append(entry);
        }
        for (const item of data.stated_details) {
            const entry = element("li");
            entry.append(element("strong", `${item.label}: `), item.description);
            if (item.detail) entry.append(" ", decisionLink(item, `Confirm ${item.detail.toLowerCase()}`));
            content.append(entry);
        }
        for (const item of data.to_be_confirmed) {
            if (item.optional) {
                optional.push(item);
            } else if (!item.shown_as_stated) {
                const entry = element("li");
                entry.append(decisionLink(item, item.description));
                content.append(entry);
            }
        }
        return content.children.length ? [section] : [];
    });
    if (exclusions.length) {
        const section = element("section", undefined, "document-section");
        const items = element("ul");
        items.append(...exclusions.map((item) => element("li", item.description)));
        section.append(element("h3", "Confirmed exclusions"), items);
        sections.push(section);
    }
    if (optional.length) {
        const details = element("details", undefined, "optional-details");
        const list = element("ul");
        const previous = get("brief-optional");
        details.id = "brief-optional";
        details.open = previous?.open ?? false;
        for (const item of optional) {
            const row = element("li");
            const label = item.shown_as_stated ? "Refine design preferences" : item.description;
            row.append(decisionLink(item, label));
            list.append(row);
        }
        details.append(element("summary", "Optional details"), list);
        sections.push(details);
    }
    get("brief-sections").replaceChildren(...sections);
    get("updated-request-text").textContent = result.updated_request_text;
    updateBriefLabel();
    const items = get("checklist-items");
    items.replaceChildren(...result.deliverables_checklist.map((entry) => {
        const item = element("li");
        const label = element("label");
        const box = element("input");
        box.type = "checkbox";
        box.id = entry.id;
        box.checked = preserved.checked?.has(entry.id) || entry.checked;
        label.append(box, element("span", entry.description));
        item.append(label);
        return item;
    }));
    if (!result.deliverables_checklist.length) items.append(element("li", "No confirmed deliverables yet.", "muted small"));
    get("copy-checklist").disabled = !result.deliverables_checklist.length;
}

function render(result, preserved) {
    analysis = result;
    renderOverview(result);
    renderRequirements(result);
    renderQuestions();
    renderHistory(result);
    renderBrief(result, preserved);
    get("overview-results").hidden = false;
    setRequestMode(false);
    showView(activeView);
}

function workspaceStatus(message) {
    get("restore-shortcut").hidden = !savedAvailable;
    get("workspace-status").textContent = `Local saving is ${savingEnabled ? "on" : "off"}. ${message}`;
}

function setSaving(enabled) {
    savingEnabled = enabled;
    saveToggle.checked = enabled;
}

function saveWorkspace() {
    if (!savingEnabled) return;
    if (!input.value.trim()) {
        workspaceStatus(savedAvailable ? "The previous saved copy is intact." : "Enter a request to save this workspace.");
        return;
    }
    const current = normalizeLineEndings(analysis?.original_request) === input.value ? analysis : null;
    const snapshot = {
        request: current?.original_request ?? input.value,
        history: current?.clarification_history.map((record) => record.entry) ?? [],
        edited_brief: current && brief.value !== normalizeLineEndings(current.project_brief_text) ? brief.value : null,
        checked_ids: current?.deliverables_checklist.filter((item) => get(item.id)?.checked).map((item) => item.id) ?? [],
    };
    try {
        storage.write(snapshot);
        savedAvailable = true;
        workspaceStatus("Workspace saved in this browser.");
    } catch (error) {
        const message = error instanceof WorkspaceDataError
            ? "This draft cannot be saved until it meets the request limits."
            : "This browser could not save the workspace. Check storage access and available space.";
        workspaceStatus(`${message} Any previous saved copy was left intact.`);
    }
}

function inspectSavedWorkspace() {
    try {
        savedAvailable = Boolean(storage.read());
        workspaceStatus(savedAvailable ? "A saved workspace is available to restore." : "No workspace is saved.");
    } catch (error) {
        savedAvailable = error instanceof WorkspaceDataError;
        workspaceStatus(savedAvailable ? error.message : "Browser storage is unavailable.");
    }
}

function clearSavedWorkspace(message) {
    setSaving(false);
    try {
        storage.clear();
        savedAvailable = false;
        workspaceStatus(message);
    } catch {
        workspaceStatus("The browser did not allow saved data to be removed. Try again or clear this site’s data in browser settings.");
    }
}

async function restoreWorkspace() {
    if (pending) {
        workspaceStatus("Wait for the current request to finish before restoring.");
        return;
    }
    let saved;
    try {
        saved = storage.read();
        savedAvailable = Boolean(saved);
    } catch (error) {
        workspaceStatus(error instanceof WorkspaceDataError ? error.message : "Browser storage is unavailable.");
        return;
    }
    if (!saved) {
        workspaceStatus("No workspace is saved.");
        return;
    }
    if ((input.value || analysis) && !window.confirm("Replace the current workspace with the saved copy?")) return;
    const controller = new AbortController();
    pending = controller;
    get("restore-workspace").disabled = true;
    workspaceStatus("Restoring the saved workspace…");
    setLoading(true, "Recalculating the saved analysis…");
    try {
        const response = await fetch(form.dataset.restoreEndpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ request: saved.request, history: saved.history }),
            signal: controller.signal,
        });
        const result = await response.json();
        if (pending !== controller) return;
        if (!response.ok) {
            setSaving(false);
            workspaceStatus(`${result.error ?? "The saved workspace could not be restored."} The saved copy was kept.`);
            setLoading(false);
            return;
        }
        resetResults();
        input.value = saved.request;
        updateRequestCount();
        render(result, { checked: new Set(saved.checked_ids), brief: saved.edited_brief ?? undefined });
        showView("brief", true);
        if (saved.edited_brief !== null) {
            get("brief-feedback").textContent = "Your saved edits were restored. Reset to generated brief to load the recalculated text.";
        }
        workspaceStatus("Workspace restored and recalculated.");
        setLoading(false, "Workspace restored.");
    } catch {
        if (pending !== controller) return;
        setSaving(false);
        workspaceStatus("The workspace could not be restored. Try again when the server is available. The saved copy was kept.");
        setLoading(false);
    } finally {
        if (pending === controller) pending = null;
        get("restore-workspace").disabled = false;
    }
}

function setClarificationLoading(loading, statusMessage = "") {
    get("clarifications").setAttribute("aria-busy", String(loading));
    for (const control of document.querySelectorAll(".answer-form :is(button, textarea, input), .use-suggestion")) {
        control.disabled = loading;
    }
    setLoading(loading, loading ? "Updating the analysis…" : statusMessage);
}

function confirmedAnswerFeedback(previous, result, record) {
    const { category, decision_id: decision } = record.target;
    const stillOpen = result.clarifications.all_questions.some((question) => question.decision_id === decision);
    const headline = stillOpen
        ? "Answer accepted. Review the remaining evidence for this decision."
        : "Answer accepted. Decision resolved.";
    const before = previous.clarity_score.overall_percentage;
    const after = result.clarity_score.overall_percentage;
    if (before !== after) return `${headline} Clarity: ${before}% → ${after}%.`;
    const section = result.clarity_score.categories[category];
    const beforeSection = previous.clarity_score.categories[category];
    const gateChanged = previous.critical_gate.resolved_count !== result.critical_gate.resolved_count
        || previous.critical_gate.status !== result.critical_gate.status;
    const gateUpdate = gateChanged ? " The critical gate was updated." : "";
    if (section && section.contribution === beforeSection?.contribution) {
        const credit = section.contribution === section.weight
            ? `already contributed all ${section.weight} points`
            : `still contributes ${section.contribution} points`;
        return `${headline}${gateUpdate} Clarity is unchanged: ${category} ${credit}.`;
    }
    return `${headline}${gateUpdate} Overall clarity remains ${after}%.`;
}


async function applyClarification(update, showError) {
    if (!analysis || pending) return;
    const current = analysis;
    const controller = new AbortController();
    pending = controller;
    const status = get("clarification-status");
    status.classList.remove("conflict");
    status.textContent = update.action === "defer" ? "Deferring decision…" : "Recording client answer…";
    showError();
    setClarificationLoading(true);
    let completionMessage = "";
    let receivedAnswer = false;
    const reportFailure = (message) => {
        status.textContent = showError(message) ? "" : message;
    };
    try {
        const response = await fetch(form.dataset.clarifyEndpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                request: current.original_request,
                history: current.clarification_history.map((record) => record.entry),
                update,
            }),
            signal: controller.signal,
        });
        const result = await response.json();
        if (pending !== controller) return;
        if (!response.ok) {
            reportFailure(result.error ?? "The clarification could not be recorded.");
            return;
        }
        receivedAnswer = true;
        const edited = brief.value !== normalizeLineEndings(current.project_brief_text);
        const checked = new Set(current.deliverables_checklist.filter((item) => get(item.id)?.checked).map((item) => item.id));
        render(result, { checked, brief: edited ? brief.value : undefined });
        if (edited) {
            get("brief-feedback").textContent = "Your edits were kept. Reset to generated brief to load the updated text.";
        }
        const record = result.clarification_history.at(-1);
        status.classList.toggle("conflict", record.outcome === "Conflict");
        const outcome = {
            Confirmed: confirmedAnswerFeedback(current, result, record),
            Unclear: "Answer recorded, but the decision remains open.",
            Conflict: record.reason,
            Deferred: "Decision deferred.",
        };
        status.textContent = [outcome[record.outcome], record.outcome === "Unclear" ? record.reason : ""]
            .filter(Boolean).join(" ");
        status.focus();
        status.scrollIntoView({ block: "nearest" });
        completionMessage = "Analysis complete.";
        saveWorkspace();
    } catch {
        if (pending !== controller) return;
        reportFailure(receivedAnswer
            ? "The answer was returned, but the updated workspace could not be displayed."
            : "The clarification could not be recorded. Check your connection and try again.");
    } finally {
        if (pending === controller) {
            pending = null;
            setClarificationLoading(false, completionMessage);
        }
    }
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!confirmAnalysisReplacement()) return;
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
            setError(result.error ?? "The request could not be analysed.", response.status === 400 || response.status === 413);
            setLoading(false);
            return;
        }
        render(result);
        showView("brief", true);
        saveWorkspace();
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

input.addEventListener("input", () => {
    if (!confirmAnalysisReplacement()) {
        input.value = analysis.original_request;
        updateRequestCount();
        return;
    }
    onInput();
    saveWorkspace();
});
get("load-example").addEventListener("click", () => {
    if (input.value === example) {
        input.focus();
        return;
    }
    if (input.value && !window.confirm("Replace the current request and analysis with the example?")) return;
    replaceInput(example);
    saveWorkspace();
});
get("clear-input").addEventListener("click", () => {
    if ((input.value || analysis) && !window.confirm("Clear the current request and analysis? Any saved copy will be kept.")) return;
    replaceInput("");
    if (savedAvailable) workspaceStatus("The cleared workspace still has a saved copy in this browser.");
});
saveToggle.addEventListener("change", () => {
    const enable = saveToggle.checked;
    if (enable) {
        if (savedAvailable && !window.confirm("Allow this session to replace the previously saved workspace?")) {
            setSaving(false);
            return;
        }
        setSaving(true);
        saveWorkspace();
        return;
    }
    if (savedAvailable && !window.confirm("Turn off local saving and remove the saved copy?")) {
        setSaving(true);
        return;
    }
    clearSavedWorkspace("Any saved copy was removed. Your current work is still open.");
});
get("restore-workspace").addEventListener("click", restoreWorkspace);
get("clear-saved-workspace").addEventListener("click", () => {
    if (window.confirm("Remove BriefReady’s saved workspace from this browser?")) {
        clearSavedWorkspace("Saved data was cleared. Your current work is still open.");
    }
});
get("new-workspace").addEventListener("click", () => {
    if (!window.confirm("Start a new workspace? This clears the current work and BriefReady’s saved copy.")) return;
    replaceInput("");
    clearSavedWorkspace("New workspace started.");
});
function updateBriefLabel() {
    const edited = analysis && brief.value !== normalizeLineEndings(analysis.project_brief_text);
    if (get("brief-editor").hidden) get("edit-brief").textContent = edited ? "Edited copy" : "Edit text";
    else get("edit-brief").textContent = "View structured brief";
}

function setBriefEditing(editing) {
    get("brief-editor").hidden = !editing;
    get("brief-sections").hidden = editing;
    get("edit-brief").setAttribute("aria-expanded", String(editing));
    updateBriefLabel();
}

for (const button of viewButtons) {
    button.addEventListener("click", () => showView(button.dataset.view, true));
}
document.querySelector(".brand").addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (analysis) {
        setRequestMode(false);
        showView("brief", true);
    } else input.focus();
});
get("review-blockers").addEventListener("click", () => {
    const critical = analysis.clarifications.all_questions.find((item) => item.priority === "Critical");
    if (critical) openDecision(critical);
});
get("open-insights").addEventListener("click", () => showView("insights", true));
get("edit-request").addEventListener("click", () => {
    setRequestMode(true);
    input.focus();
});
get("start-over").addEventListener("click", () => get("new-workspace").click());
get("back-to-brief").addEventListener("click", () => {
    setRequestMode(false);
    showView(activeView, true);
});
get("restore-shortcut").addEventListener("click", () => {
    get("storage-panel").open = true;
    get("restore-workspace").focus();
    void restoreWorkspace();
});
get("edit-brief").addEventListener("click", () => {
    const editing = get("brief-editor").hidden;
    setBriefEditing(editing);
    if (editing) brief.focus();
});
brief.addEventListener("input", () => {
    updateBriefLabel();
    saveWorkspace();
});
get("checklist-items").addEventListener("change", saveWorkspace);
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
    if (!analysis) return;
    if (brief.value !== normalizeLineEndings(analysis.project_brief_text)
        && !window.confirm("Replace your edited brief with the generated brief?")) return;
    brief.value = analysis.project_brief_text;
    updateBriefLabel();
    get("brief-feedback").textContent = "Generated brief restored.";
    saveWorkspace();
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

get("copy-updated-request").addEventListener("click", () => {
    if (analysis) return copyText(analysis.updated_request_text, "updated-request-feedback", "Updated request");
});
get("copy-brief").addEventListener("click", () => copyText(brief.value, "brief-feedback", "Brief"));
get("copy-questions").addEventListener("click", () => {
    if (!analysis) return;
    const expanded = get("optional-questions").open;
    const questions = expanded ? analysis.clarifications.all_questions : visibleQuestions();
    const text = showAllQuestions || expanded || !questions.length
        ? (questions.length ? questions : analysis.clarifications.all_questions).map((item, index) => [
            `${index + 1}. [${item.priority}] ${item.question}`,
            ...item.suggested_options.map((option) => `   - ${option.label} ${option.text}`),
        ].join("\n")).join("\n")
        : analysis.clarifications.prioritised_questions_text;
    return copyText(text, "questions-feedback", "Questions");
});
get("copy-checklist").addEventListener("click", () => {
    if (!analysis) return;
    const text = analysis.deliverables_checklist.map((item) =>
        `- [${get(item.id)?.checked ? "x" : " "}] ${item.description}`).join("\n");
    return copyText(text, "checklist-feedback", "Checklist");
});

get("source-panel").open = wideLayout.matches;
onInput();
inspectSavedWorkspace();
get("load-example").disabled = false;
