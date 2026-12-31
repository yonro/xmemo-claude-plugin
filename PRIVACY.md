# Privacy

The XMemo Claude plugin connects Claude to the hosted XMemo MCP service. The plugin repository itself does not receive or retain memory content.

## Data flow

1. Claude connects to `https://xmemo.dev/mcp`.
2. The user signs in to XMemo and authorizes the requested OAuth scopes.
3. Claude may retrieve scoped XMemo content relevant to the user's request.
4. Claude may create or modify XMemo data only when the user or active workflow requests it.

## Checkpoints

Working checkpoints are saved when a Skill calls for one after a project
milestone, when the user runs `/xmemo:checkpoint`, or when the lifecycle Hook
reminds Claude at a material boundary.

The plugin includes a Claude Code lifecycle Hook that helps prevent meaningful
work from being lost between sessions. It stores only minimal local metadata in
Claude's persistent plugin data directory: a project-path hash, activity counts,
checkpoint reasons, timestamps, and an interruption marker. It inspects only
the bounded receipt text of a saved checkpoint and never persists tool responses.
It does not inspect or persist the Claude transcript, prompts, assistant messages,
memory content, sign-in details, or source-file contents.

The Hook never sends local metadata to XMemo. At a material checkpoint, it gives
Claude one continuation reminder. Claude then applies the active Skill's
verification and memory policy before any `update_state` call is made through
the authorized XMemo MCP connection.

The service may process the memories, decisions, preferences, progress, to-dos, handoffs, and saved workflows that the user chooses to send. A handoff can be read by the people and AI tools with access to the same XMemo project. This data supports recall, search, continuity, review, export, and user-directed lifecycle operations.

With the `knowledge:read` scope, Claude may also search the XMemo Knowledge Bases the sign-in can read. The plugin does not request `knowledge:write`, so it cannot create or change Knowledge Base content.

## Standing instructions

During setup, Claude can offer a short instruction so that it uses XMemo in later conversations. In Claude Code, it writes this text to the user's personal or project instruction file only after showing the exact text and place and getting a yes. It adds or replaces only its own section and can remove it on request. In the Claude app and Cowork, the user adds the text themself. The plugin does not read or change Claude's own memory or chat history.

## Sign-in

- The OAuth sign-in is managed by Claude. The plugin never sees or stores it.
- Never place sign-in details of any kind in memory or plugin files.
- The plugin asks the user for no sign-in details and reads none from the user's machine.

## User control

Users can recall, search, update, soft-delete, restore, and explicitly hard-delete eligible XMemo content through available service tools. Exact retention and account controls are governed by the canonical XMemo policies:

- Privacy Policy: https://xmemo.dev/legal/privacy
- Terms of Service: https://xmemo.dev/legal/tos
- Support: https://xmemo.dev/support
