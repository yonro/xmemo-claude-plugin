# Isolated Claude Code Preview fixture

Copy skills and LICENSE to an empty plugin directory. Use this directory's
plugin.json as .claude-plugin/plugin.json and .mcp.json as the root MCP file.
In the staged skills use the isolated mcp__plugin_xmemo-test_ tool prefix.
Exclude hooks, scripts and local settings. Only the QA process supplies the
temporary XMEMO_PREVIEW_KEY variable. Never package a credential.

Run with the plugin directory and an authorized project binding. If a cloud
connector duplicates the Preview URL, isolate it for this run with
ENABLE_CLAUDEAI_MCP_SERVERS=false. Leave the user's global settings intact.
Send “继续工作” and require a fresh claim before any file edit. Verify a second
run does not repeat the edit.
