---
name: checkpoint
description: Save where the current work stands in XMemo so any later session or AI tool can continue. Use when the user says save progress, checkpoint, pause here, or is about to stop or switch machines, or when a milestone was just verified and work remains. Not for lasting facts (remember), giving work to another agent, or updating a checkpoint from a handoff result (handoff).
---

# Save my progress

**Connection first.** Use only this plugin's XMemo connection. In Claude Code its
tools start with `mcp__plugin_xmemo_`. XMemo tools under any other name belong to another
connection, even if they work and reach the same account. If only those are there, call
none of them, not even to look: say that nothing was read or saved, and follow "Only
another connection" in [XMemo tools](../setup/references/tools.md). In a cloud session, ask first:
the user's clear yes to that question is the only thing that allows the other connection.

Answer in the language of the user's latest message, not of saved text. Read
[XMemo tools](../setup/references/tools.md) before the first call.

If the progress comes from work handed to another agent, stop and use the `handoff`
skill, even when the user says "just update the checkpoint". Saving it here would lose
the link to the result.

1. **Check.** Use only what this session verified: results, changed files, tests,
   commits, decisions. If nothing changed since the last checkpoint, do not write.
2. **Write.** Goal, verified status, what not to repeat, blocker if any, and one
   exact next action. Leave out transcripts, sign-in details, and guesses.
3. **Save** with one `update_state` call, in the place below.
4. **Report** the next action and where it was saved, then one status line.

## Where to save

**A project that exists in XMemo.** Read `get_project_state` first. Pass `project`
and the same `workstream` as before. Set `expected_version` to the version of your
own checkpoint in that workstream, or 0 when there is none. Saving replaces the
checkpoint, so carry over what is still true. It does not expire.

```json
{"tool":"update_state","arguments":{"project":"Atlas","slot_kind":"checkpoint","workstream":"guide","objective":"Ship the guide","progress":"Draft checked, links pending","next_action":"Check every link in chapter 2","status":"active","verification_state":"claimed","expected_version":3}}
```

If work waits on someone else, set `status` to `blocked` and add `blocked_reason`.

**Anything else.** Leave out `project`. Use a `state_key` named after the repository
or task, so that different work does not overwrite it. Without `ttl_seconds` it
expires after 24 hours; pass 0 to keep it until replaced.

```json
{"tool":"update_state","arguments":{"state_key":"atlas-guide","current_task":"Guide draft checked, links pending","next_action":"Check every link in chapter 2","ttl_seconds":0}}
```

Never create a project just to save progress, and never save to a second place
after a refusal.

## Status line

End with exactly one line:

- `XMemo checkpoint: saved` only after `update_state` confirmed it in this turn
- `XMemo checkpoint: not needed` when nothing lasting changed
- `XMemo checkpoint: unavailable` when XMemo could not be used, with the reason
