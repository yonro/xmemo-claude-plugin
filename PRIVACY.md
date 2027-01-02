# Privacy

The XMemo Claude plugin connects Claude to the hosted XMemo MCP service. The plugin repository itself does not receive or retain memory content.

## Data flow

1. Claude connects to `https://xmemo.dev/mcp`.
2. The user signs in to XMemo and authorizes the requested OAuth scopes.
3. Claude may retrieve scoped XMemo content relevant to the user's request.
4. Claude may create or modify XMemo data only when the user requests it.

## Checkpoints

Only an explicit save request starts a checkpoint. No lifecycle monitoring,
local counters, chat history, uploads or file contents are used for this.
A status report is separate from lasting memories.

The service may process the memories, decisions, preferences, progress, to-dos, handoffs, and saved workflows that the user chooses to send. A handoff can be read by the people and AI tools with access to the same XMemo project. This data supports recall, search, continuity, review, export, and user-directed lifecycle operations.

With the `knowledge:read` scope, Claude may also search the XMemo Knowledge Bases the sign-in can read. The plugin does not request `knowledge:write`, so it cannot create or change Knowledge Base content.

## Session boundaries

No editing of persistent instructions, profiling or reading Claude history.

## Sign-in

- The OAuth sign-in is managed by Claude. The plugin never sees or stores it.
- Never place sign-in details of any kind in memory or plugin files.
- The plugin asks the user for no sign-in details and reads none from the user's machine.

## User control

Users can recall, search, update, soft-delete, restore, and explicitly hard-delete eligible XMemo content through available service tools. Exact retention and account controls are governed by the canonical XMemo policies:

- Privacy Policy: https://xmemo.dev/legal/privacy
- Terms of Service: https://xmemo.dev/legal/tos
- Support: https://xmemo.dev/support
