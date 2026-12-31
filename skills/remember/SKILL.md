---
name: remember
description: Save or change what XMemo remembers across chats. Use every time the user says "remember", "note that", "from now on", or "I prefer", even for a small wish about your answers. Do this first: following it or answering "noted" saves nothing. Also when they settle a decision, want key points kept, or ask to correct, delete, or restore a memory. Not for task progress (checkpoint) or repeatable processes (my-workflows).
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
saved, check with `search_memory` first and change it with `update_memory`.

## The key points of a conversation

1. Keep what is useful without the chat: decisions and why, preferences and rules,
   verified facts and fixes, follow-ups, open questions.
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
