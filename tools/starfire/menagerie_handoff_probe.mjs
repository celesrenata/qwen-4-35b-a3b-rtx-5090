// CPU-only differential probe. Run from the sibling Menagerie checkout with
// node --import tsx ../qwen-4-35b-a3b-rtx-5090/tools/starfire/menagerie_handoff_probe.mjs
import assert from "node:assert/strict"
import { pathToFileURL } from "node:url"
import { resolve } from "node:path"

async function source(file) {
    const mod = await import(pathToFileURL(resolve(file)).href)
    return mod.default ?? mod
}
const { normalizeWorkerResult } = await source("src/core/task/normalizeWorkerResult.ts")
const { unwrapStringifiedToolArgFields: repair } = await source("../OmniRoute/open-sse/utils/toolCallArguments.ts")
// Optional local parser bundle built per docs/starfire/MENAGERIE_WORKER_EVAL.md.
const parser = process.argv[2] ? (await source(process.argv[2])).NativeToolCallParser : undefined
const normalize = value => normalizeWorkerResult(value, { workerName: "counts" })
const summary = "Implemented count display. Test output PASS 10 FAIL 0 BLOCKED 0."
const report = {
    status: "completed", summary, findings: [], changes: ["counts.ts"],
    tests: ["counts"], blockers: [], artifacts: [],
    evidence: [{ type: "test", reference: "counts", result: "pass" }],
}
const result = JSON.stringify(report)
const malformed = JSON.stringify({ ...report, findings: ["done"] })
assert.deepEqual(normalize(result), report)
for (const [name, raw] of Object.entries({
    prose: summary, structured: result, malformed,
    missingInput: "Referenced input not found: specs/counts.md",
    missingOutput: "Failed to write output file counts.ts",
})) {
    const value = normalize(raw)
    console.log(JSON.stringify({ name, status: value.status, evidence: value.evidence.length }))
}

// stream.ts calls the helper per delta. Compare one chunk to every two-chunk
// split. Only measure the argument boundary here, never infer a client outcome.
for (const [name, field, value] of [
    ["attempt_completion", "result", result],
    ["plain_completion", "result", "Finished"],
    ["json_file", "content", '{"enabled":true}'],
    ["tasks_repair_control", "tasks", '[{"name":"review"}]'],
]) {
    const wire = JSON.stringify(field === "content" ? { path: "settings.json", content: value } : { [field]: value })
    const whole = JSON.parse(repair(wire))[field]
    let different = 0
    for (let i = 1; i < wire.length; ++i) {
        const split = JSON.parse(repair(wire.slice(0, i)) + repair(wire.slice(i)))[field]
        if (JSON.stringify(split) !== JSON.stringify(whole)) ++different
    }
    console.log(JSON.stringify({ name, wholeType: Array.isArray(whole) ? "array" : typeof whole,
        differingSplits: different, totalSplits: wire.length - 1 }))
    if (parser && field !== "tasks") {
        const tool = field === "content" ? "write_to_file" : "attempt_completion"
        const parse = args => parser.parseToolCall({ name: tool, id: "cpu", arguments: args })
        const before = parse(wire), after = parse(repair(wire))
        console.log(JSON.stringify({ name, displaySame: before.params[field] === after.params[field],
            nativeBefore: typeof before.nativeArgs[field], nativeAfter: typeof after.nativeArgs[field],
            nativeValuePreserved: before.nativeArgs[field] === after.nativeArgs[field] }))
    }
}
