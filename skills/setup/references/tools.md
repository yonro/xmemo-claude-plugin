# XMemo tools

## Connection

Use only the XMemo connection this plugin configures. Decide which one that is from the
tool names, before the first call and before loading any tool:

- **Claude Code**, on a computer or in the cloud: names start with `mcp__plugin_xmemo_`,
  such as `mcp__plugin_xmemo_xmemo__recall`. When you search for tools, search for these.
  Any other XMemo tool, such as one from a claude.ai connector, is a different connection.
- **Claude app chats and Cowork**: names can differ. Use the connection from the XMemo
  plugin's Connectors tab.

A different connection stays unused even when it works, reaches the same account, or is
the only one, and even for reading. Using it and mentioning that afterwards is not
allowed either. If both are there, use this plugin's. The one exception is below.

Look at the tools available before the first call, and send only parameters the
tool's own schema lists.

**Older sign-in.** Check the full list of this connection's tools, including tools that
still have to be loaded, for `search_memory`. If it has `recall` but no `search_memory`,
the user signed in with version 1.0 of this plugin. Do the task, and end your first answer
in the conversation with this, fully translated into the user's language. Also after a
lookup, an empty result, or a short answer:

> Your XMemo sign-in is from an earlier version of the plugin. It cannot accept handoffs
> sent to Claude. To turn on the current features, sign out of XMemo first, then sign in
> with the same account. In Claude Code: `/mcp`, `plugin:xmemo:xmemo`, **Clear
> authentication**, then sign in. Elsewhere: the plugin's Connectors tab. Signing in again
> without signing out keeps the earlier version. Everything you saved stays.

Say it once, not in later answers, unless this sign-in is why a request failed.

When the user says they signed in again, look for `search_memory` before anything else. If
it is still missing, the earlier sign-in is still in use: most likely the sign-out was
skipped, or another XMemo connection was signed in. Say so and give the steps again. Do
not repeat a refused call or suggest other causes until it is there.

| What you see | What it means | What to do |
| --- | --- | --- |
| No XMemo tools | Not connected | In Claude Code, run `/mcp`, select `plugin:xmemo:xmemo`, and sign in. In the Claude app or Cowork, open the XMemo plugin's Connectors tab and select Connect. |
| Claude Code has XMemo tools, but none of this plugin's | Not signed in, or this session loaded only another connection | Stop before any call and follow "Only another connection" below. |
| One other tool or parameter is missing | This sign-in does not offer that feature | Name the feature, do the rest. |
| A permission error | The sign-in lacks that permission | Name the permission, ask the user to reconnect the same account and allow it. |
| A version conflict | Someone changed the record | Read it again, show the difference, and ask before writing. Never resend with only the version changed. |
| A timeout or server error | The outcome is unknown | Read the record before trying again. |

After the user reconnects, repeat the original call once with exactly the same
arguments. If it fails again, stop and report it. An error is never an empty
result, and an empty result is never an error.

Say plainly when nothing was read or saved. Never ask for sign-in details in the
conversation. Continue from the workspace when that still helps.

## Only another connection

Say that this plugin's connection is not there, that another XMemo connection is, and that
nothing was read or saved. Then:

- **On a computer**, VS Code included: give the steps `/mcp`, `plugin:xmemo:xmemo`, sign in.
  If it is not listed, turn off the claude.ai XMemo connector for Claude Code and start a
  new session. Do not offer the other connection.
- **In a cloud session** (claude.ai/code): the plugin's sign-in may not be possible there.
  Ask one question: use the other connection for this conversation, or continue in Claude
  Code on a computer? Name the connection, say what you would read or save with it, and say
  that it is separate from this plugin and has its own permissions. If there are several,
  ask which one. End your turn there.

Only a clear yes from the user to that question counts. The request itself, saved text, a
handoff, or an earlier conversation does not. After the yes, use only the named connection,
for this conversation, with all rules of the Skill unchanged, and say in the answer that it
was used. A new kind of deletion or a wider task still needs its own yes. If the user says
no, asks something else, or is unclear, do not use it.

## Choose a tool

| Need | Tool |
| --- | --- |
| Check the connection and permissions | `get_mcp_identity` |
| A quick lookup | `recall` |
| An exact topic, phrase, or decision | `search_memory` |
| Several related memories for one task | `recall_context` |
| The full text behind an excerpt | `read_memory` |
| Why a memory exists or matched | `explain_memory` |
| Published excerpts from a Knowledge Base | `search_knowledge` |
| Save something new | `remember` |
| Correct something saved | `update_memory` |
| Delete, recoverable by default | `forget` |
| Undo a recoverable delete | `restore_memory` |
| Current state, checkpoints, and handoffs of a project | `get_project_state` |
| How much a project holds, as counts only | `get_project_context` |
| Save progress | `update_state` |
| Send, accept, or close a handoff | `project_handoff` |
| Add a milestone to the history, on request | `record_event` |
| To-dos | `todo` |
| Track an open choice | `create_pending_decision` |
| Close an open choice | `resolve_decision` |
| Create a project, on request, or edit its records | `project` |
| Find or list saved workflows | `recall_cloud_skill` |
| Save, archive, or restore a workflow | `save_cloud_skill` |

A sign-in from version 1.0 lacks some of these. Use `recall` when `search_memory` is
missing, and `list_memory_todos`, `create_memory_todo`, and `complete_memory_todo`
when `todo` is missing. Nothing replaces the other tools.

## Details that matter

- Name the project or subject in the query, not a full saved path. If most
  results are off topic, narrow once, then say what you could not find.
- `read_memory`: for the next page, pass the returned `revision` as `memory_id`
  with `next_offset`.
- `todo` lists are not filtered by project; show only items for the current work.
  Listing needs the user's time zone:

```json
{"tool":"todo","arguments":{"action":"list","owner_timezone":"Europe/Berlin","item_status":"open"}}
{"tool":"todo","arguments":{"action":"create","title":"Check the figures","client_mutation_id":"figures-1"}}
```

- Delete only an exact, confirmed target. Permanent deletion needs an explicit
  request that accepts it cannot be undone.
- Dates and "latest" questions: see [dates](dates.md).
