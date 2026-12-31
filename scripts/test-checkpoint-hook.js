#!/usr/bin/env node
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "..");
// XMEMO_HOOK_PATH lets the release pipeline test the hook inside a staged release tree.
const HOOK = process.env.XMEMO_HOOK_PATH
  ? path.resolve(process.env.XMEMO_HOOK_PATH)
  : path.join(ROOT, "scripts", "checkpoint-hook.js");
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "xmemo-hook-test-"));
const project = path.join(temporary, "project");
fs.mkdirSync(project);
const key = "active_task";
// Synthetic contract cases, not a captured Claude host fixture.
const receipt = (stateKey = key, status = "updated") =>
  `✅ Working state updated.\nState Key: ${stateKey}\nID: dummy-123\nStatus: ${status}\nExpires At: never`;
// Captured from Claude Code 2.1.318; the service record ID is redacted.
const liveToolResponse = JSON.stringify({
  result:
    "✅ Working state updated.\n" +
    "State Key: codex_plugin_receipt_fixture_20261104\n" +
    "ID: <redacted>\n" +
    "Status: created\n" +
    "Expires At: 2026-11-04T14:51:17.732249+00:00"
});
function acknowledge(overrides = {}) {
  return run({ hook_event_name: "PostToolBatch", tool_calls: [{
    tool_name: "mcp__plugin_xmemo_xmemo__update_state",
    tool_input: { state_key: key }, tool_response: receipt(), ...overrides
  }] });
}
function pending() {
  const file = fs.readdirSync(path.join(temporary, "checkpoint-hooks"))[0];
  return JSON.parse(fs.readFileSync(path.join(temporary, "checkpoint-hooks", file), "utf8")).dirty;
}

function run(event, extraEnv = {}) {
  const env = { ...process.env, CLAUDE_PLUGIN_DATA: temporary, ...extraEnv };
  if (!("CLAUDE_PROJECT_DIR" in extraEnv)) delete env.CLAUDE_PROJECT_DIR;
  const result = spawnSync(process.execPath, [HOOK], {
    cwd: ROOT,
    env,
    input: JSON.stringify({
      session_id: "test-session",
      cwd: project,
      transcript_path: path.join(temporary, "never-read.jsonl"),
      ...event
    }),
    encoding: "utf8"
  });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout ? JSON.parse(result.stdout) : null;
}

function batch(toolNames) {
  return run({
    hook_event_name: "PostToolBatch",
    tool_calls: toolNames.map((tool_name) => ({
      tool_name,
      tool_input: {},
      tool_response: "SENSITIVE_TRANSCRIPT_MARKER"
    }))
  });
}

try {
  assert.equal(run({ hook_event_name: "SessionStart", source: "startup" }), null);

  // An update from 1.0 is announced once. A new installation, checked above and
  // below without a first SessionStart, and a compaction say nothing. An interrupted
  // session keeps its own message.
  for (const interrupted of [false, true]) {
    const data = path.join(temporary, `updated-${interrupted}`);
    const env = { CLAUDE_PLUGIN_DATA: data };
    fs.mkdirSync(path.join(data, "checkpoint-hooks"), { recursive: true });
    fs.writeFileSync(path.join(data, "checkpoint-hooks", "earlier.json"), "{}");
    if (interrupted) {
      run({ hook_event_name: "PostToolBatch", tool_calls: Array(6).fill({ tool_name: "Write" }) }, env);
    }
    assert.doesNotMatch(JSON.stringify(run({ hook_event_name: "SessionStart", source: "compact" }, env)), /was updated/);
    const notice = run({ hook_event_name: "SessionStart", source: "startup" }, env).hookSpecificOutput.additionalContext;
    assert.match(notice, /sign out of XMemo first, then sign in with the same account/);
    assert.match(notice, /without signing out keeps the earlier version/);
    assert.match(notice, /cannot accept handoffs sent to Claude/);
    assert.match(notice, /plugin:xmemo:xmemo, Clear authentication, then sign in/);
    assert.equal(/interrupted or unsaved/.test(notice), interrupted);
    assert.equal(run({ hook_event_name: "SessionStart", source: "startup" }, env), null);
  }

  batch(["Edit", "Bash", "Write", "Bash", "Bash", "Bash"]);
  const stop = run({
    hook_event_name: "Stop",
    stop_hook_active: false,
    last_assistant_message: "Implementation is complete and verified.",
    background_tasks: [],
    session_crons: []
  });
  assert.equal(stop.hookSpecificOutput.hookEventName, "Stop");
  assert.match(stop.hookSpecificOutput.additionalContext, /XMemo checkpoint due/);
  assert.match(stop.hookSpecificOutput.additionalContext, /hides the plugin's own connection behind that Connector/);
  assert.match(stop.hookSpecificOutput.additionalContext, /does not clear this reminder/);

  assert.equal(
    run({
      hook_event_name: "Stop",
      stop_hook_active: true,
      last_assistant_message: "Saving checkpoint.",
      background_tasks: [],
      session_crons: []
    }),
    null
  );

  acknowledge();
  assert.equal(
    run({
      hook_event_name: "Stop",
      stop_hook_active: false,
      last_assistant_message: "Checkpoint saved.",
      background_tasks: [],
      session_crons: []
    }),
    null
  );

  // Other XMemo tools do not clear a pending checkpoint.
  batch(["Edit", "Bash", "Write", "Bash", "Bash", "Bash"]);
  batch(["mcp__plugin_xmemo_xmemo__recall"]);
  assert.match(
    run({
      hook_event_name: "Stop",
      stop_hook_active: false,
      last_assistant_message: "Recalled context.",
      background_tasks: [],
      session_crons: []
    }).hookSpecificOutput.additionalContext,
    /XMemo checkpoint due/
  );

  // Neither foreign connections nor failed or ambiguous saves acknowledge.
  for (const overrides of [
    { tool_name: "mcp__aded79cf__update_state" },
    { tool_name: "mcp__other__update_state" },
    // The claude.ai XMemo Connector is not the plugin's own OAuth connection.
    { tool_name: "mcp__claude_ai_XMemo__update_state" },
    { tool_name: "mcp__claude_ai_XMemo__update_state", tool_response: liveToolResponse },
    { tool_name: "mcp__claude_ai_xmemo__update_state" },
    { tool_response: "Error: unavailable" },
    { tool_response: receipt(), is_error: true },
    { tool_response: receipt(), isError: true },
    { tool_response: { status: "updated" } },
    { tool_response: receipt(key, "failed") },
    { tool_response: [{ type: "text", text: "Error" }] },
    { tool_response: undefined }
  ]) {
    acknowledge(overrides);
    assert.equal(pending(), true, JSON.stringify(overrides));
  }
  acknowledge({ tool_response: [{ type: "text", text: receipt(key, "created") }] });
  assert.equal(pending(), false);
  batch(["Write"]);
  assert.equal(pending(), true);
  acknowledge({ tool_response: liveToolResponse });
  assert.equal(pending(), false);
  for (const overrides of [
    { tool_input: {} }, // Skills may rely on the default active_task slot.
    { tool_input: { state_key: "My Slot" }, tool_response: receipt("my-slot") },
    { tool_response: "✅ Working state updated.\r\nExtra info\r\nStatus: updated" },
    { tool_response: [{ type: "text", text: "✅ Working state updated." },
                      { type: "text", text: "Status: created" }] }
  ]) {
    batch(["Write"]);
    assert.equal(pending(), true);
    acknowledge(overrides);
    assert.equal(pending(), false);
  }
  for (const response of [
    "✅ Working state updated.\nStatus: updated\nStatus: failed",
    "Error\n✅ Working state updated.\nStatus: updated",
    "✅ Working state updated.\nStatus: unknown",
    "✅ Working state updated.\nStatus: updated\n" + "x".repeat(4096),
    [{ type: "image", data: "unused" }]
  ]) {
    batch(["Write"]);
    acknowledge({ tool_response: response });
    assert.equal(pending(), true);
  }
  // A checkpoint in a shared project has its own receipt; other project slots
  // and incomplete receipts do not count as a checkpoint.
  const projectReceipt = (slot = "checkpoint:claude-code:guide", version = "Version: 4 | Revision: 9") =>
    "✅ Project state updated.\nProject: Atlas\n" +
    `Slot: ${slot} (workstream: guide)\n${version}\nAuthority: agent\nCursor: dummy`;
  for (const [response, cleared] of [
    [projectReceipt(), true],
    [JSON.stringify({ result: projectReceipt() }), true],
    [projectReceipt("project:blockers"), false],
    [projectReceipt("checkpoint:x", "Version: 0"), false],
    [projectReceipt("checkpoint:x", ""), false],
    [projectReceipt() + "\nSlot: checkpoint:other", false],
    ["✅ Project handoff completed.\nHandoff ID: dummy (v1)", false],
    ["Error: STATE_VERSION_CONFLICT", false]
  ]) {
    batch(["Write"]);
    assert.equal(pending(), true);
    acknowledge({ tool_input: { project: "Atlas" }, tool_response: response });
    assert.equal(pending(), !cleared, response);
    acknowledge();
  }
  // Nor does a handoff receipt from another XMemo tool.
  batch(["Write"]);
  acknowledge({ tool_name: "mcp__plugin_xmemo_xmemo__project_handoff", tool_response: receipt() });
  assert.equal(pending(), true);
  // A simultaneous workspace change remains pending even alongside a successful save.
  run({ hook_event_name: "PostToolBatch", tool_calls: [
    { tool_name: "mcp__plugin_xmemo_xmemo__update_state",
      tool_input: { state_key: key }, tool_response: receipt() },
    { tool_name: "Write" }
  ] });
  assert.equal(pending(), true);

  run({
    hook_event_name: "TaskCompleted",
    task_id: "task-1",
    task_subject: "Complete the release slice"
  });
  const taskStop = run({
    hook_event_name: "Stop",
    stop_hook_active: false,
    last_assistant_message: "Task completed.",
    background_tasks: [],
    session_crons: []
  });
  assert.match(taskStop.hookSpecificOutput.additionalContext, /task_completed/);

  run({
    hook_event_name: "StopFailure",
    error: "rate_limit",
    error_details: "SENSITIVE_TRANSCRIPT_MARKER"
  });
  const resumed = run({ hook_event_name: "SessionStart", source: "resume" });
  assert.equal(resumed.hookSpecificOutput.hookEventName, "SessionStart");
  assert.match(resumed.hookSpecificOutput.additionalContext, /interrupted or unsaved/);

  // After a compaction inside the same session, SessionStart stays quiet unless a
  // real interruption was recorded; the forced Stop reminder covers compaction.
  const compactData = fs.mkdtempSync(path.join(os.tmpdir(), "xmemo-hook-compact-"));
  try {
    const env = { CLAUDE_PLUGIN_DATA: compactData };
    run({ hook_event_name: "PostToolBatch", tool_calls: [{ tool_name: "Write" }] }, env);
    run({ hook_event_name: "PreCompact", trigger: "auto" }, env);
    assert.equal(run({ hook_event_name: "SessionStart", source: "compact" }, env), null);
    run({ hook_event_name: "SessionEnd", reason: "other" }, env);
    assert.match(
      run({ hook_event_name: "SessionStart", source: "compact" }, env).hookSpecificOutput.additionalContext,
      /interrupted or unsaved/
    );
  } finally {
    fs.rmSync(compactData, { recursive: true, force: true });
  }

  // One session keeps one state file even after Claude runs cd: the state is
  // keyed on CLAUDE_PROJECT_DIR, so a save from a subdirectory clears it.
  const cdData = fs.mkdtempSync(path.join(os.tmpdir(), "xmemo-hook-cd-"));
  try {
    const sub = path.join(project, "sub");
    fs.mkdirSync(sub, { recursive: true });
    const env = { CLAUDE_PLUGIN_DATA: cdData, CLAUDE_PROJECT_DIR: project };
    run({ hook_event_name: "PostToolBatch", tool_calls: [{ tool_name: "Write" }] }, env);
    run({ hook_event_name: "PostToolBatch", cwd: sub, tool_calls: [{
      tool_name: "mcp__plugin_xmemo_xmemo__update_state", tool_response: receipt()
    }] }, env);
    assert.equal(fs.readdirSync(path.join(cdData, "checkpoint-hooks")).length, 1);
    assert.equal(run({ hook_event_name: "SessionStart", source: "startup" }, env), null);
  } finally {
    fs.rmSync(cdData, { recursive: true, force: true });
  }

  // A state file with fields of the wrong type is repaired, not fatal forever.
  const badData = fs.mkdtempSync(path.join(os.tmpdir(), "xmemo-hook-bad-"));
  try {
    const env = { CLAUDE_PLUGIN_DATA: badData };
    run({ hook_event_name: "PostToolBatch", tool_calls: [{ tool_name: "Write" }] }, env);
    const dir = path.join(badData, "checkpoint-hooks");
    const file = path.join(dir, fs.readdirSync(dir)[0]);
    const broken = JSON.parse(fs.readFileSync(file, "utf8"));
    Object.assign(broken, { reasons: null, activityCount: "6", recovery: { reasons: 5 } });
    fs.writeFileSync(file, JSON.stringify(broken));
    for (let i = 0; i < 6; i += 1) {
      run({ hook_event_name: "PostToolBatch", tool_calls: [{ tool_name: "Write" }] }, env);
    }
    const repaired = JSON.parse(fs.readFileSync(file, "utf8"));
    assert.deepEqual(repaired.reasons, ["workspace_changed"]);
    assert.equal(repaired.activityCount, 6);
    assert.equal(repaired.recovery, null);
    assert.match(
      run({ hook_event_name: "Stop", stop_hook_active: false }, env).hookSpecificOutput.additionalContext,
      /XMemo checkpoint due/
    );
  } finally {
    fs.rmSync(badData, { recursive: true, force: true });
  }

  // Seen in a real Claude Code 2.1.347 session: Claude answered the reminder
  // with "no checkpoint needed", and the next session still claimed an
  // interrupted one. The reminder now covers the work so far.
  const isolated = (label, body) => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), `xmemo-hook-${label}-`));
    try {
      const env = { CLAUDE_PLUGIN_DATA: dir };
      const state = () => {
        const folder = path.join(dir, "checkpoint-hooks");
        return path.join(folder, fs.readdirSync(folder)[0]);
      };
      body((event) => run(event, env), state);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  };
  const sixWrites = { hook_event_name: "PostToolBatch", tool_calls: ["Edit", "Bash", "Write", "Bash", "Bash", "Bash"].map((tool_name) => ({ tool_name })) };
  const stopEvent = { hook_event_name: "Stop", stop_hook_active: false, background_tasks: [], session_crons: [] };
  const expireCooldown = (file) => {
    const saved = JSON.parse(fs.readFileSync(file, "utf8"));
    saved.lastPromptAt -= 11 * 60 * 1000;
    fs.writeFileSync(file, JSON.stringify(saved));
  };

  isolated("covered", (hook) => {
    hook(sixWrites);
    assert.ok(hook(stopEvent));
    hook({ hook_event_name: "SessionEnd", reason: "other" });
    assert.equal(hook({ hook_event_name: "SessionStart", source: "startup" }), null);
  });

  isolated("after-reminder", (hook) => {
    hook(sixWrites);
    assert.ok(hook(stopEvent));
    hook(sixWrites);
    hook({ hook_event_name: "SessionEnd", reason: "prompt_input_exit" });
    assert.match(hook({ hook_event_name: "SessionStart", source: "startup" }).hookSpecificOutput.additionalContext, /workspace_changed/);
  });

  isolated("failed-turn", (hook) => {
    hook(sixWrites);
    assert.ok(hook(stopEvent));
    hook({ hook_event_name: "StopFailure", error: "server_error" });
    assert.ok(hook({ hook_event_name: "SessionStart", source: "resume" }));
  });

  // The interruption message is delivered once, even when no save can follow.
  isolated("once", (hook) => {
    hook(sixWrites);
    hook({ hook_event_name: "SessionEnd", reason: "other" });
    assert.ok(hook({ hook_event_name: "SessionStart", source: "startup" }));
    hook({ hook_event_name: "SessionEnd", reason: "prompt_input_exit" });
    assert.equal(hook({ hook_event_name: "SessionStart", source: "startup" }), null);
    hook(sixWrites);
    hook({ hook_event_name: "SessionEnd", reason: "prompt_input_exit" });
    assert.match(hook({ hook_event_name: "SessionStart", source: "startup" }).hookSpecificOutput.additionalContext, /workspace_changed/);
  });

  // A small edit is below the reminder threshold, so ending the session after it
  // is not reported as an interruption either.
  isolated("small-edit", (hook) => {
    hook({ hook_event_name: "PostToolBatch", tool_calls: [{ tool_name: "Edit" }, { tool_name: "Bash" }] });
    assert.equal(hook(stopEvent), null);
    hook({ hook_event_name: "SessionEnd", reason: "prompt_input_exit" });
    assert.equal(hook({ hook_event_name: "SessionStart", source: "startup" }), null);
  });

  // Read-only work never asks for a checkpoint or reports an interruption.
  isolated("read-only", (hook) => {
    for (let i = 0; i < 3; i += 1) {
      hook({ hook_event_name: "PostToolBatch", tool_calls: ["Bash", "WebFetch", "WebSearch", "Bash"].map((tool_name) => ({ tool_name })) });
    }
    assert.equal(hook(stopEvent), null);
    hook({ hook_event_name: "SessionEnd", reason: "other" });
    assert.equal(hook({ hook_event_name: "SessionStart", source: "startup" }), null);
  });

  // When no receipt can clear the marker (for example the plugin's own server
  // is hidden), reminders repeat only after new sustained work, not every Stop.
  isolated("repeat", (hook, state) => {
    hook(sixWrites);
    assert.ok(hook(stopEvent));
    expireCooldown(state());
    assert.equal(hook(stopEvent), null);
    hook({ hook_event_name: "PostToolBatch", tool_calls: [{ tool_name: "Write" }] });
    assert.equal(hook(stopEvent), null);
    hook(sixWrites);
    assert.match(hook(stopEvent).hookSpecificOutput.additionalContext, /XMemo checkpoint due \(workspace_changed/);
  });

  const persisted = fs
    .readdirSync(path.join(temporary, "checkpoint-hooks"))
    .map((name) => fs.readFileSync(path.join(temporary, "checkpoint-hooks", name), "utf8"))
    .join("\n");
  assert.doesNotMatch(persisted, /SENSITIVE_TRANSCRIPT_MARKER/);
  assert.doesNotMatch(persisted, /transcript_path/);
  assert.equal(persisted.includes(project), false);

  console.log("XMemo checkpoint hook tests passed.");
} finally {
  fs.rmSync(temporary, { recursive: true, force: true });
}
