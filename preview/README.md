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

The private tools.json records parameters, required inputs, action enums
and advertised scopes. It is test evidence only. Exclude it from the
installable bundle. Compare against the running source projection with
tests/test_preview_connector_contract.py in MemoryOS and both plugin roots
set as described in ADR-0068. A missing tool is not proof of expired OAuth.

## Core 28 Preview

Compare tools.json against MemoryOS tests/data/preview-core28.json and actual
discovery with the strict cross-repository command in ADR-0070. The signed
Preview connection adds memory_overview, analyze_memory_text, get_project_summary
and ledger. The released plugin contract remains unchanged. No additional OAuth
scopes or widget mounts are needed. Use the exact project ID for summaries.
For verification, request a single stats view, a literal count of a synthetic
phrase, a project summary and a filtered ledger list. Never create a transaction
for an availability check. A snapshot inspection uses an existing snapshot ID
and both restore_state and record_restore_event set to false.
