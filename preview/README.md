# Isolated Claude Code Preview fixture

Copy skills and LICENSE to an empty plugin directory. Use this directory's
plugin.json as .claude-plugin/plugin.json and .mcp.json as the root MCP file.
In the staged skills use the isolated mcp__plugin_xmemo-test_ tool prefix.
Exclude hooks, scripts and local settings. Use Preview OAuth. For isolated QA only, supply a
temporary test login outside the package. Never bundle sign-in details.

Run with the plugin directory and an authorized project binding. If a cloud
connector duplicates the Preview URL, isolate it for this run with
ENABLE_CLAUDEAI_MCP_SERVERS=false. Leave the user's global settings intact.
Send “继续工作” and require a fresh claim before any file edit. Verify a second
run does not repeat the edit.

Bind the project key and plan slug, not the handoff ID or goal. For an
inspect_only result never re-ack or repeat edits. Check the prior process
and local effects first. A different connection needs coordinator recovery.

Use the same public client ID and scopes as the shipped package. The endpoint
alone differs. A successful read or Connected status does not prove routing.
If upgrading a previously generic Preview connection, sign out only this
plugin then authorize again. Some hosts hide agent fields. Confirm the binding using a directed read before
testing directed claims. Never use the display name to confer identity.
