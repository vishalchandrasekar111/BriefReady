export const WORKSPACE_KEY = "briefready.workspace";
const SCHEMA_VERSION = 1;

export class WorkspaceDataError extends Error {}

export function hasWorkspaceEdits(analysis, briefText, anyChecked) {
    return Boolean(analysis && (analysis.clarification_history.length
        || briefText !== analysis.project_brief_text || anyChecked));
}

function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
}

function validText(value, maximum) {
    return typeof value === "string" && value.trim() !== "" && [...value].length <= maximum;
}

function validateEntry(entry, answerLimit) {
    if (!isObject(entry) || !validText(entry.decision_id, 256)) {
        throw new WorkspaceDataError("The saved workspace contains an invalid clarification.");
    }
    const keys = Object.keys(entry).sort().join(",");
    if (entry.action === "defer" && keys === "action,decision_id") {
        return { action: entry.action, decision_id: entry.decision_id };
    }
    if (entry.action === "answer" && keys === "action,answer,client_approved,decision_id"
        && entry.client_approved === true && validText(entry.answer, answerLimit)) {
        return { action: entry.action, decision_id: entry.decision_id, answer: entry.answer, client_approved: true };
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
