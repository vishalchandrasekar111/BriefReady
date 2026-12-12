export const WORKSPACE_KEY = "briefready.workspace";
const SCHEMA_VERSION = 1;

export class WorkspaceDataError extends Error {}

export function normalizeLineEndings(text) {
    return typeof text === "string" ? text.replace(/\r\n?/g, "\n") : text;
}

export function hasWorkspaceEdits(analysis, briefText, anyChecked) {
    return Boolean(analysis && (analysis.clarification_history.length
        || normalizeLineEndings(briefText) !== normalizeLineEndings(analysis.project_brief_text)
        || anyChecked));
}

function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
}

function validText(value, maximum) {
    return typeof value === "string" && value.trim() !== "" && [...value].length <= maximum;
}

function validIsoDate(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const [year, month, day] = value.split("-").map(Number);
    const parsed = new Date(Date.UTC(year, month - 1, day));
    return parsed.getUTCFullYear() === year
        && parsed.getUTCMonth() === month - 1
        && parsed.getUTCDate() === day;
}

function validateEntry(entry, answerLimit) {
    if (!isObject(entry) || !validText(entry.decision_id, 256)) {
        throw new WorkspaceDataError("The saved workspace contains an invalid clarification.");
    }
    const hasRecordedOn = "recorded_on" in entry;
    if (hasRecordedOn && !validIsoDate(entry.recorded_on)) {
        throw new WorkspaceDataError("The saved workspace contains an invalid clarification date.");
    }
    const keys = Object.keys(entry).sort().join(",");
    const deferKeys = hasRecordedOn ? "action,decision_id,recorded_on" : "action,decision_id";
    if (entry.action === "defer" && keys === deferKeys) {
        return hasRecordedOn
            ? { action: entry.action, decision_id: entry.decision_id, recorded_on: entry.recorded_on }
            : { action: entry.action, decision_id: entry.decision_id };
    }
    const supersedes = "supersedes" in entry;
    const answerKeys = "action,answer,client_approved,decision_id"
        + (hasRecordedOn ? ",recorded_on" : "") + (supersedes ? ",supersedes" : "");
    if (entry.action === "answer" && keys === answerKeys && (!supersedes || entry.supersedes === true)
        && entry.client_approved === true && validText(entry.answer, answerLimit)) {
        return {
            action: entry.action, decision_id: entry.decision_id, answer: entry.answer, client_approved: true,
            ...(hasRecordedOn ? { recorded_on: entry.recorded_on } : {}),
            ...(supersedes ? { supersedes: true } : {}),
        };
    }
    throw new WorkspaceDataError("The saved workspace contains an invalid or unapproved answer.");
}

function validateWorkspace(data, limits) {
    if (!isObject(data) || data.schema_version !== SCHEMA_VERSION) {
        throw new WorkspaceDataError("This saved workspace uses an unsupported format.");
    }
    if (!validText(data.request, limits.request)
        || !Array.isArray(data.history) || data.history.length > limits.history
        || (data.edited_brief !== null && typeof data.edited_brief !== "string")
        || !Array.isArray(data.checked_ids)
        || !data.checked_ids.every((id) => typeof id === "string" && /^deliverable-[a-f0-9]{16}$/.test(id))) {
        throw new WorkspaceDataError("The saved workspace is incomplete or damaged.");
    }
    // Whitelist source inputs and local edits. Ignore any stored derived analysis.
    return {
        schema_version: SCHEMA_VERSION,
        request: data.request,
        history: data.history.map((entry) => validateEntry(entry, limits.answer)),
        edited_brief: data.edited_brief,
        checked_ids: [...new Set(data.checked_ids)],
    };
}

export function createWorkspaceStorage(getStorage, limits) {
    return {
        read() {
            const raw = getStorage().getItem(WORKSPACE_KEY);
            if (raw === null) return null;
            let data;
            try {
                data = JSON.parse(raw);
            } catch {
                throw new WorkspaceDataError("The saved workspace cannot be read.");
            }
            return validateWorkspace(data, limits);
        },
        write(workspace) {
            const data = validateWorkspace({ ...workspace, schema_version: SCHEMA_VERSION }, limits);
            getStorage().setItem(WORKSPACE_KEY, JSON.stringify(data));
        },
        clear() {
            getStorage().removeItem(WORKSPACE_KEY);
        },
    };
}
