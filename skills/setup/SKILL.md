---
name: setup
description: Set up XMemo or fix its connection. Use when the user says "set up XMemo", has just installed it, asks what it can do, wants Claude to use XMemo in every conversation, wants to change or remove that instruction, or when XMemo is not connected or lacks a permission. Not for everyday saving or lookup.
---

# Set up XMemo

**Connection first.** Use only this plugin's XMemo connection. In Claude Code its
tools start with `mcp__plugin_xmemo_`. XMemo tools under any other name belong to another
connection, even if they work and reach the same account. If only those are there, call
none of them, not even to look: say that nothing was read or saved, and follow "Only
another connection" in [XMemo tools](references/tools.md). In a cloud session, ask first:
the user's clear yes to that question is the only thing that allows the other connection.

Answer in the language of the user's latest message, in short steps, one question at a
time. If the user came with a task, connect and return to it. Read
[XMemo tools](references/tools.md) before the first call.

## 1. Connect

Call `get_mcp_identity`. If XMemo is not connected, say in one sentence that it
keeps the user's decisions, preferences, and unfinished work across chats and AI
tools, then give only the sign-in step for this app. Stop until the user is back.

If it is connected, confirm in one line without account IDs. Check the permissions:

- `memory:read` and `memory:write` cover lookup, saving, progress, and workflows.
- `knowledge:read` adds Knowledge Bases.

If one is missing, name it, say what still works, and tell the user how to reconnect the
same account and allow it. If a request failed because of it, offer to repeat that
request once after they reconnect.

A listed permission is not proof that a feature works. Say which features this
connection does not offer, based on the tools you can see.

## 2. Make it a habit

Ask whether Claude should use XMemo in future conversations. If yes, follow
[standing instructions](references/standing-instructions.md) for this app. Show the
exact text and place first, and change nothing without a clear yes.

## 3. First result

Offer one of these, whichever fits, and run it only if the user picks it:

- "What do you already know about this project?" (`recall`)
- "Where did I leave off?" (`resume-work`)
- "Remember how I like my reviews." (`remember`)

End with what is set up, what was not checked, and what is still missing. Never
report a step as done unless you saw it succeed.
