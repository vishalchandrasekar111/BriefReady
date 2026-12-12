import assert from "node:assert/strict";
import test from "node:test";
import { createWorkspaceStorage, hasWorkspaceEdits, WORKSPACE_KEY, WorkspaceDataError } from "../static/workspace_storage.mjs";

const limits = { request: 100, answer: 30, history: 2 };
const itemId = "deliverable-13be9bb38153c6aa";
const snapshot = {
    request: "  😀 Build a restaurant website.  ",
    history: [
        { action: "answer", decision_id: "page_scope", answer: "🗓️ Home page.", client_approved: true },
        { action: "defer", decision_id: "booking_workflow" },
    ],
    edited_brief: "My edited brief",
    checked_ids: [itemId],
};

function fixture() {
    const map = new Map();
    const backend = {
        getItem: (key) => map.get(key) ?? null,
        setItem: (key, value) => map.set(key, value),
        removeItem: (key) => map.delete(key),
    };
    return { map, backend, storage: createWorkspaceStorage(() => backend, limits) };
}

test("reads are non-destructive and explicit writes round-trip only source inputs and edits", () => {
    const { map, storage } = fixture();
    assert.equal(storage.read(), null);
    assert.equal(map.size, 0);
    storage.write({ ...snapshot, clarity_score: 100 });
    assert.deepEqual(storage.read(), { schema_version: 1, ...snapshot });
    assert.deepEqual(JSON.parse(map.get(WORKSPACE_KEY)), { schema_version: 1, ...snapshot });
    storage.read();
    assert.equal(map.size, 1);
});

test("stored derived fields are discarded and checked IDs are deduplicated", () => {
    const { map, storage } = fixture();
    map.set(WORKSPACE_KEY, JSON.stringify({
        schema_version: 1, ...snapshot, checked_ids: [itemId, itemId],
        critical_gate: "Passed", sources: { forged: "text" }, clarity_score: 100,
    }));
    assert.deepEqual(storage.read(), { schema_version: 1, ...snapshot });
});

test("corrupted and unsupported data fail without overwriting the saved value", () => {
    const { map, storage } = fixture();
    for (const value of ["{", JSON.stringify({ schema_version: 999, ...snapshot })]) {
        map.set(WORKSPACE_KEY, value);
        assert.throws(() => storage.read(), WorkspaceDataError);
        assert.equal(map.get(WORKSPACE_KEY), value);
    }
});

test("history types, approval flags, application limits and checklist ID formats are checked", () => {
    const { storage } = fixture();
    for (const invalid of [
        { history: [{ ...snapshot.history[0], client_approved: "true" }] },
        { history: [{ ...snapshot.history[0], status: "Confirmed" }] },
        { history: [{ ...snapshot.history[0], answer: "😀".repeat(limits.answer + 1) }] },
        { history: [...snapshot.history, snapshot.history[0]] },
        { checked_ids: ["anything else"] },
        { request: "x".repeat(limits.request + 1) },
    ]) assert.throws(() => storage.write({ ...snapshot, ...invalid }), WorkspaceDataError);
    assert.equal(storage.read(), null);
});

test("blocked storage and quota exceptions surface without modifying the previous snapshot", () => {
    const { map, backend, storage } = fixture();
    storage.write(snapshot);
    const previous = map.get(WORKSPACE_KEY);
    backend.setItem = () => { throw new DOMException("Storage is full", "QuotaExceededError"); };
    assert.throws(() => storage.write({ ...snapshot, edited_brief: "New draft" }), { name: "QuotaExceededError" });
    assert.equal(map.get(WORKSPACE_KEY), previous);
    const blocked = createWorkspaceStorage(() => { throw new DOMException("Blocked", "SecurityError"); }, limits);
    for (const operation of [blocked.read, blocked.clear, () => blocked.write(snapshot)]) {
        assert.throws(operation, { name: "SecurityError" });
    }
});

test("clear removes only BriefReady's workspace key", () => {
    const { map, storage } = fixture();
    map.set("another-feature", "leave it alone");
    storage.write(snapshot);
    storage.clear();
    assert.equal(storage.read(), null);
    assert.equal(map.get("another-feature"), "leave it alone");
});

test("replacing a request needs confirmation when it would discard work", () => {
    const analysis = { project_brief_text: "Generated brief\r\nOriginal line", clarification_history: [] };
    assert.equal(hasWorkspaceEdits(null, "", false), false);
    assert.equal(hasWorkspaceEdits(analysis, "Generated brief\r\nOriginal line", false), false);
    assert.equal(hasWorkspaceEdits(analysis, "Generated brief\nOriginal line", false), false);
    assert.equal(hasWorkspaceEdits(analysis, "Edited brief", false), true);
    assert.equal(hasWorkspaceEdits(analysis, "Generated brief\nOriginal line", true), true);
    assert.equal(hasWorkspaceEdits({ ...analysis, clarification_history: [{}] }, "Generated brief\nOriginal line", false), true);
});

test("history entries preserve valid recorded_on ISO dates and reject invalid ones", () => {
    const { storage } = fixture();
    const withDates = {
        ...snapshot,
        history: [
            { ...snapshot.history[0], recorded_on: "2026-12-11" },
            { ...snapshot.history[1], recorded_on: "2026-12-11" },
        ],
    };
    storage.write(withDates);
    assert.deepEqual(storage.read(), { schema_version: 1, ...withDates });
    for (const badDate of ["2026-02-30", "11/12/2026", "not-a-date", 123]) {
        assert.throws(
            () => storage.write({ ...snapshot, history: [{ ...snapshot.history[0], recorded_on: badDate }] }),
            WorkspaceDataError,
        );
    }
});

test("explicit supersession survives local storage and requires true confirmation", () => {
    const { storage } = fixture();
    const entry = {action: "answer", decision_id: "budget", answer: "USD 500", client_approved: true, supersedes: true, recorded_on: "2026-12-12"};
    storage.write({ ...snapshot, history: [entry] });
    assert.deepEqual(storage.read().history, [entry]);
    assert.throws(() => storage.write({ ...snapshot, history: [{ ...entry, supersedes: false }] }), WorkspaceDataError);
});
