---
name: remember
description: Use when the user asks to save, find, correct, delete or restore a specific XMemo fact. A preference alone is not a save request.
---

# Capture key ideas

**Connection first.** Use only this plugin's XMemo connection. In Claude Code its
tools start with `mcp__plugin_xmemo_`. XMemo tools under any other name belong to another
connection, even if they work and reach the same account. If only those are there, call
none of them, not even to look: say that nothing was read or saved, and follow "Only
another connection" in [XMemo tools](../setup/references/tools.md). In a cloud session, ask first:
the user's clear yes to that question is the only thing that allows the other connection.

Answer in the language of the user's latest message, not of saved text. Read
[XMemo tools](../setup/references/tools.md) and [what to
save](../setup/references/saving.md) before the first call. Never claim a save that did
not succeed.

## One clear item

Save it with `remember` and confirm in one line. If the subject may already be
saved, check with `search_memory` first and confirm a replacement before `update_memory`.

## Several facts

1. Use only facts the user explicitly provides to XMemo. Never extract Claude
   history, summaries, uploads, files or personal profiles. Ask for exact facts
   when the request refers only to past conversations.
2. Look for existing memories on the same subjects.
3. Show the exact text of each item, grouped as new, changed, and left out. Mark
   open questions as open.
4. Save only what the user approves. An edit changes the preview; it is not a yes.
5. Say what was saved, changed, skipped, or failed.

Follow-ups go to `todo`. A choice the user wants tracked goes to
`create_pending_decision`, and to `resolve_decision` once it is made.

## Correct, delete, restore

Find the exact memory first; if several match, ask. Read the full text before an
update and keep the parts that are still true. `forget` is recoverable unless the
user asks for permanent deletion and accepts that it cannot be undone. Use
`restore_memory` to undo a recoverable delete.
