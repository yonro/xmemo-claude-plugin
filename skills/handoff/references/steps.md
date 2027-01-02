# Handoff steps

Replace every sample value with one from the current project state. Use one handoff
per receiver and workstream.

## Send

The user names the project and receiver. Verify the state you pass on. `summary`
says what is done, what is only claimed, and limits; `next_action` is one concrete
step. Name the receiver with `to_agent` (`chatgpt`, `codex`, or `claude`) or, for a
teammate, `to_actor_id` from the project. Codex signed in with a ChatGPT account is
`chatgpt` in XMemo; only its own XMemo connection is `codex`. For Codex, ask which one
applies unless the user said so. If you are unsure of any receiver, ask; never leave it
open. List each reference in only one of the evidence fields.

```json
{"tool":"project_handoff","arguments":{"action":"create","project":"Atlas","workstream":"guide","to_agent":"chatgpt","summary":"Draft ready. Links not checked.","next_action":"Check every link in chapter 2","verified_refs":["docs/guide.md"],"idempotency_key":"atlas-guide-links-1"}}
```

If your own work now waits for the result, offer to save a checkpoint in the same
workstream with `status` `blocked` and no expiry. Only such a checkpoint can be
updated from the result later.

## Accept

Only when the user asks and the handoff is addressed to Claude or to the user.

```json
{"tool":"project_handoff","arguments":{"action":"ack","project":"Atlas","handoff_id":"handoff-example","expected_version":1,"idempotency_key":"atlas-guide-links-accept-1"}}
```

- "Addressed to agent" or "requires the addressed agent": the service does not accept
  this connection as that receiver. Report it; never change the agent name or send a new
  handoff instead. If the handoff is for Claude and `search_memory` is missing, the older
  sign-in is the reason: say so, give the steps under "Older sign-in" in
  [XMemo tools](../../setup/references/tools.md), and say that the handoff stays open.
- Already accepted: check who accepted it. If it was not you, stop.

## Report done

Do the work first and check the result. `note` holds the result, evidence, and gaps
in up to 1000 characters. The status may still read acknowledged; look for the
completion record of that version.

```json
{"tool":"project_handoff","arguments":{"action":"complete","project":"Atlas","handoff_id":"handoff-example","expected_version":1,"note":"Checked 42 links. 2 are broken and listed in docs/links.md."}}
```

If the work could not be finished, do not complete it. Say what is missing.

## Update the checkpoint

Only for your own checkpoint: active, `blocked`, no expiry, same workstream, and
older than the completion. Show the user the result and the proposed progress and
next step, and get a yes. The two versions are different numbers. Do not save a
checkpoint first: a newer one closes this step.

```json
{"tool":"project_handoff","arguments":{"action":"reconcile","project":"Atlas","handoff_id":"handoff-example","expected_version":1,"workstream":"guide","checkpoint_version":4,"summary":"Links checked, 2 broken","next_action":"Fix the 2 broken links"}}
```

If one of these is not true, or the step is refused, stop, even if the user already
agreed: the checkpoint has moved on, or never waited for this result. Say which
condition fails, show both texts, and change nothing. The user can then ask for a new
ordinary checkpoint in their own words.

## Cancel

Only an open handoff, only on an explicit request. The history stays.

```json
{"tool":"project_handoff","arguments":{"action":"cancel","project":"Atlas","handoff_id":"handoff-example","expected_version":1,"note":"No longer needed"}}
```

## When the outcome is unclear

Read only the matching plan or exact stream. Never retry a delegated claim. For manual handoffs only, `create` and `ack` may be repeated with
the same content and the same `idempotency_key`; the other steps may not be repeated
blindly.

### Personal TODO assignment on XMemo Test

Only for an explicit manual assignment on a confirmed personal project TODO,
use project_handoff create on the original OpenAI connection with project,
summary, next_action and idempotency_key todo:<UUID>:assign:<mode>.
Use prefer for a named agent, only for an exclusive request (both require
to_agent), or any for an open offer (omit to_agent). No delegated execution.
Read the exact stream xmemo://project/<project>/workstream/todo-<UUID>.
For a user-requested claim of one open assignment, ack the exact ID and
expected_version. For prefer on another connection first confirm takeover
with the user and set note [takeover]. Never substitute for only. Start once
on fresh acceptance, within user scope and host permissions. Stop on replay,
ambiguity or failure. For interrupted work verify effects and stop the prior
worker before explicit reassignment by the original connection. Append
:<prior handoff UUID> to the new assignment key. Never apply this to reviews.
