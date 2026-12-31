"use strict";

// Plain ES2019 syntax, so an older `node` on PATH still parses the script and the
// fail-open guard below can run.

const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");

const STATE_VERSION = 1;
const MAX_INPUT_BYTES = 16 * 1024 * 1024;
const CHECKPOINT_INTERVAL_MS = 15 * 60 * 1000;
const PROMPT_COOLDOWN_MS = 10 * 60 * 1000;
const ACTIVITY_THRESHOLD = 6;

// Only the plugin-owned connection may acknowledge its checkpoint reminder.
const XMEMO_UPDATE_STATE = "mcp__plugin_xmemo_xmemo__update_state";
const WRITE_TOOLS = new Set(["Edit", "Write", "NotebookEdit", "MultiEdit"]);
const WORK_TOOLS = new Set([
  ...WRITE_TOOLS,
  "Bash",
  "TaskUpdate",
  "WebFetch",
  "WebSearch"
]);

function readInput() {
  const raw = fs.readFileSync(0, "utf8");
  if (Buffer.byteLength(raw, "utf8") > MAX_INPUT_BYTES) {
    return null;
  }
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

// The hook input's cwd follows Claude's cd commands, so one session could spread
// its activity over several state files. Key the state on the directory the
// session started in, which Claude Code exports to every command hook.
function normalizeProject(cwd) {
  const root = process.env.CLAUDE_PROJECT_DIR || cwd || process.cwd();
  const resolved = path.resolve(String(root));
  return process.platform === "win32" ? resolved.toLowerCase() : resolved;
}

function stateLocation(input) {
  const dataRoot = process.env.CLAUDE_PLUGIN_DATA;
  if (!dataRoot) {
    return null;
  }
  const project = normalizeProject(input.cwd);
  const projectKey = crypto.createHash("sha256").update(project).digest("hex");
  const directory = path.join(dataRoot, "checkpoint-hooks");
  fs.mkdirSync(directory, { recursive: true, mode: 0o700 });
  return {
    file: path.join(directory, `${projectKey}.json`),
    projectKey
  };
}

function emptyState(projectKey) {
  return {
    version: STATE_VERSION,
    projectKey,
    dirty: false,
    activityCount: 0,
    writeCount: 0,
    reasons: [],
    firstDirtyAt: null,
    lastActivityAt: null,
    lastCheckpointAt: null,
    lastPromptAt: null,
    forceCheckpoint: false,
    recovery: null
  };
}

function loadState(location) {
  if (!fs.existsSync(location.file)) {
    return emptyState(location.projectKey);
  }
  try {
    const state = JSON.parse(fs.readFileSync(location.file, "utf8"));
    if (!state || typeof state !== "object" || Array.isArray(state) ||
        state.version !== STATE_VERSION || state.projectKey !== location.projectKey) {
      return emptyState(location.projectKey);
    }
    return sanitizeState({ ...emptyState(location.projectKey), ...state }, location.projectKey);
  } catch {
    return emptyState(location.projectKey);
  }
}

// A state file with a field of the wrong type would make every later event throw
// and the guard stay silent for good; reset just that field instead.
function sanitizeState(state, projectKey) {
  const clean = emptyState(projectKey);
  const isCount = value => Number.isSafeInteger(value) && value >= 0;
  const isTime = value => value === null || (Number.isFinite(value) && value > 0);
  const isReasons = value => Array.isArray(value) && value.every(item => typeof item === "string");
  if (typeof state.dirty === "boolean") clean.dirty = state.dirty;
  if (typeof state.forceCheckpoint === "boolean") clean.forceCheckpoint = state.forceCheckpoint;
  for (const key of ["activityCount", "writeCount"]) {
    if (isCount(state[key])) clean[key] = state[key];
  }
  for (const key of ["firstDirtyAt", "lastActivityAt", "lastCheckpointAt", "lastPromptAt"]) {
    if (isTime(state[key])) clean[key] = state[key];
  }
  if (isReasons(state.reasons)) clean.reasons = state.reasons.slice(-8);
  const recovery = state.recovery;
  if (recovery && typeof recovery === "object" && isReasons(recovery.reasons)) {
    clean.recovery = recovery;
  }
  return clean;
}

function saveState(location, state) {
  const temporary = `${location.file}.${process.pid}.tmp`;
  fs.writeFileSync(temporary, `${JSON.stringify(state, null, 2)}\n`, {
    encoding: "utf8",
    mode: 0o600
  });
  try {
    fs.renameSync(temporary, location.file);
  } catch {
    fs.rmSync(location.file, { force: true });
    fs.renameSync(temporary, location.file);
  }
}

function addReason(state, reason) {
  if (!state.reasons.includes(reason)) {
    state.reasons.push(reason);
  }
  state.reasons = state.reasons.slice(-8);
}

function markActivity(state, { count = 1, writes = 0, reason, force = false }) {
  const now = Date.now();
  state.dirty = true;
  state.activityCount += count;
  state.writeCount += writes;
  state.firstDirtyAt = state.firstDirtyAt || now;
  state.lastActivityAt = now;
  state.forceCheckpoint = state.forceCheckpoint || force;
  if (reason) {
    addReason(state, reason);
  }
}

function clearCheckpoint(state) {
  state.dirty = false;
  state.activityCount = 0;
  state.writeCount = 0;
  state.reasons = [];
  state.firstDirtyAt = null;
  state.lastActivityAt = null;
  state.lastCheckpointAt = Date.now();
  state.lastPromptAt = null;
  state.forceCheckpoint = false;
  state.recovery = null;
}

function checkpointSaved(call) {
  if (!call || call.tool_name !== XMEMO_UPDATE_STATE ||
      call.is_error === true || call.isError === true) return false;
  // PostToolBatch supplies serialized text or text content blocks. Inspect only
  // a bounded receipt; never retain it or impose a new state slot on Skills.
  const response = call.tool_response;
  let text;
  if (typeof response === "string") text = response;
  else if (Array.isArray(response) && response.length > 0 && response.length <= 16) {
    const parts = [];
    let length = 0;
    for (const block of response) {
      if (!block || block.type !== "text" || typeof block.text !== "string") return false;
      length += block.text.length + 1;
      if (length > 4096) return false;
      parts.push(block.text);
    }
    text = parts.join("\n");
  }
  if (typeof text !== "string" || text.length > 4096) return false;
  try {
    const envelope = JSON.parse(text);
    if (envelope && typeof envelope === "object" && !Array.isArray(envelope) &&
        Object.keys(envelope).length === 1 && typeof envelope.result === "string") {
      text = envelope.result;
    }
  } catch {
    // Claude may provide the receipt as plain text instead of a JSON envelope.
  }
  if (text.length > 4096) return false;
  const lines = text.trim().split(/\r?\n/).map(line => line.trim());
  // A checkpoint in a shared project returns its own receipt. Other project slots,
  // such as blockers, are not a checkpoint and leave the reminder in place.
  if (/^✅\s+Project state updated[.!]?$/.test(lines[0] || "")) {
    const slots = lines.filter(line => /^Slot\s*:/i.test(line));
    const versions = lines.filter(line => /^Version\s*:/i.test(line));
    return slots.length === 1 && /^Slot:\s*checkpoint:\S/.test(slots[0]) &&
      versions.length === 1 && /^Version:\s*[1-9]\d*\b/.test(versions[0]);
  }
  const statuses = lines.filter(line => /^Status\s*:/i.test(line));
  return /^✅\s+Working state updated[.!]?$/.test(lines[0] || "") &&
    statuses.length === 1 && /^Status:\s*(created|updated)$/.test(statuses[0]);
}

function handleToolBatch(input, state) {
  const calls = Array.isArray(input.tool_calls) ? input.tool_calls : [];
  let activities = 0;
  let writes = 0;
  let saved = false;

  for (const call of calls) {
    const toolName = String(call && call.tool_name ? call.tool_name : "");
    if (checkpointSaved(call)) {
      saved = true;
      continue;
    }
    if (WORK_TOOLS.has(toolName)) {
      activities += 1;
    }
    if (WRITE_TOOLS.has(toolName)) {
      writes += 1;
    }
  }

  if (saved) {
    clearCheckpoint(state);
  }
  if (activities > 0) {
    markActivity(state, {
      count: activities,
      writes,
      reason: writes > 0 ? "workspace_changed" : "work_activity"
    });
  }
}

// Work worth recovering in a later session is the same work the Stop reminder
// asks about: sustained workspace changes, a completed task, or a compaction.
// A small edit or read-only activity never produces an "interrupted session"
// message, and work a reminder already covered does not count again.
function unsavedWork(state) {
  return checkpointDue(state);
}

function checkpointDue(state) {
  if (!state.dirty) {
    return false;
  }
  if (state.forceCheckpoint) {
    return true;
  }

  const now = Date.now();
  const elapsed = state.firstDirtyAt ? now - state.firstDirtyAt : 0;
  const sustainedWork =
    state.writeCount > 0 &&
    (state.activityCount >= ACTIVITY_THRESHOLD || elapsed >= CHECKPOINT_INTERVAL_MS);
  return sustainedWork;
}

function onStop(input, state) {
  if (input.agent_id || input.stop_hook_active) {
    return null;
  }
  if ((input.background_tasks || []).length || (input.session_crons || []).length) {
    return null;
  }
  if (!checkpointDue(state)) {
    return null;
  }

  const now = Date.now();
  if (
    !state.forceCheckpoint &&
    state.lastPromptAt &&
    now - state.lastPromptAt < PROMPT_COOLDOWN_MS
  ) {
    return null;
  }
  const reasons = state.reasons.length
    ? state.reasons.join(", ")
    : "material project progress";
  // The reminder covers the work so far, and Claude decides whether to save.
  // The next reminder, and any later recovery message, needs new work. This
  // also bounds the reminders when the plugin's own connection is unavailable
  // and no receipt can clear the marker.
  state.lastPromptAt = now;
  state.forceCheckpoint = false;
  state.activityCount = 0;
  state.writeCount = 0;
  state.reasons = [];
  state.firstDirtyAt = now;
  return {
    hookSpecificOutput: {
      hookEventName: "Stop",
      additionalContext:
        `XMemo checkpoint due (${reasons}). Before ending, decide whether verified ` +
        "work changed what the next session needs to know. If it did, follow this " +
        "plugin's checkpoint skill and save once with the plugin's own XMemo update_state: " +
        "goal, verified status, what not to repeat, blocker, and one exact next action. " +
        "Keep the slot or workstream already in use. Never save raw transcripts, sign-in " +
        "details, or guesses, and never use a checkpoint as a handoff receipt. If nothing " +
        "lasting changed or XMemo is unavailable, say so briefly; do not claim a save. " +
        "If the plugin's XMemo tools are missing while the claude.ai XMemo Connector is " +
        "connected, tell the user that Claude Code hides the plugin's own connection behind " +
        "that Connector in this session. If the plugin's connection is not authorized, ask the " +
        "user to sign in through /mcp in Claude Code or the plugin's Connectors tab in Cowork. " +
        "Saving through the claude.ai Connector does not clear this reminder."
    }
  };
}

function recordRecovery(input, state) {
  // A failed turn may have cut off a save the reminder asked for, so StopFailure
  // records any pending work. A normal SessionEnd records only unsaved work.
  const pending = input.hook_event_name === "StopFailure" ? state.dirty : unsavedWork(state);
  if (!pending) {
    return;
  }
  const rawReason = String(input.reason || input.error || "unspecified");
  const safeReason = /^[a-z0-9_-]{1,64}$/i.test(rawReason)
    ? rawReason
    : "unspecified";
  state.recovery = {
    at: Date.now(),
    event: String(input.hook_event_name || "unknown"),
    reason: safeReason,
    activityCount: state.activityCount,
    writeCount: state.writeCount,
    reasons: state.reasons.slice(-8)
  };
}

function onSessionStart(input, state) {
  if (!state.recovery && !unsavedWork(state)) {
    return null;
  }
  // SessionStart also fires after a compaction inside the same session. That is
  // not an interrupted session: PreCompact already forced the next Stop reminder.
  if (input.source === "compact" && !state.recovery) {
    return null;
  }
  const reasons = (state.recovery && state.recovery.reasons.length
    ? state.recovery.reasons
    : state.reasons).length
    ? (state.recovery && state.recovery.reasons.length
        ? state.recovery.reasons
        : state.reasons).join(", ")
    : "unfinished project activity";
  // Deliver the message once. Without this, a project whose checkpoint can never
  // be saved (the plugin's connection unavailable) would repeat it every session.
  // Later work and a later failed turn still produce a new one.
  state.recovery = null;
  state.forceCheckpoint = false;
  state.activityCount = 0;
  state.writeCount = 0;
  state.reasons = [];
  state.firstDirtyAt = state.dirty ? Date.now() : null;
  return {
    hookSpecificOutput: {
      hookEventName: "SessionStart",
      additionalContext:
        "XMemo's local checkpoint guard found an interrupted or unsaved earlier session " +
        `for this project (${reasons}). If the user continues that work, use this plugin's ` +
        "resume-work skill and check the saved progress against the workspace. The guard " +
        "stored no transcript or message content."
    }
  };
}

// A sign-in from version 1.0 keeps working with an older tool set. Files that 1.0
// left in the plugin's data folder show an update; say it once, then never again.
// A new installation gets the marker on its first event, whichever that is.
function updateNotice(input, location) {
  const directory = path.dirname(location.file);
  const marker = path.join(path.dirname(directory), "sign-in-notice-1.1");
  if (fs.existsSync(marker)) {
    return null;
  }
  const updated = fs.readdirSync(directory).some(name => name.endsWith(".json"));
  if (updated && (input.hook_event_name !== "SessionStart" || input.source === "compact")) {
    return null;
  }
  fs.writeFileSync(marker, "", { mode: 0o600 });
  if (!updated) {
    return null;
  }
  return (
    "The XMemo plugin was updated from version 1.0. If its tools (mcp__plugin_xmemo_xmemo__) " +
    "include recall but not search_memory, the user still has the earlier sign-in. In that " +
    "case, do what the user asks, and end your first answer, however short, with this, fully " +
    "translated into the user's language: \"The XMemo plugin was updated. Your earlier sign-in " +
    "cannot accept handoffs sent to Claude. To turn on the current " +
    "features, sign out of XMemo first, then sign in with the same account. In Claude Code: " +
    "/mcp, plugin:xmemo:xmemo, Clear authentication, then sign in. In Cowork: the plugin's Connectors tab. " +
    "Signing in again without signing out keeps the earlier version. Everything you saved " +
    "stays.\" Say it once. Otherwise say nothing about it."
  );
}

function withNotice(output, notice) {
  if (!notice) {
    return output;
  }
  const context = output ? `${output.hookSpecificOutput.additionalContext}\n\n${notice}` : notice;
  return { hookSpecificOutput: { hookEventName: "SessionStart", additionalContext: context } };
}

function main() {
  const input = readInput();
  if (!input || typeof input.hook_event_name !== "string") {
    return;
  }
  const location = stateLocation(input);
  if (!location) {
    return;
  }
  const state = loadState(location);
  const notice = updateNotice(input, location);
  let output = null;

  switch (input.hook_event_name) {
    case "PostToolBatch":
      handleToolBatch(input, state);
      break;
    case "TaskCompleted":
      markActivity(state, { reason: "task_completed", force: true });
      break;
    case "PreCompact":
      if (state.dirty) {
        markActivity(state, { count: 0, reason: "context_compaction", force: true });
      }
      break;
    case "Stop":
      output = onStop(input, state);
      break;
    case "StopFailure":
    case "SessionEnd":
      recordRecovery(input, state);
      break;
    case "SessionStart":
      output = withNotice(onSessionStart(input, state), notice);
      break;
    default:
      return;
  }

  saveState(location, state);
  if (output) {
    process.stdout.write(JSON.stringify(output));
  }
}

try {
  main();
} catch {
  // Checkpoint automation is fail-open: it must never block Claude Code work.
  process.exitCode = 0;
}
