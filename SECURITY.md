# Security

## Reporting a vulnerability

Please report suspected vulnerabilities privately to `security@xmemo.dev`. Do not include sensitive data beyond what is necessary to reproduce the issue.

For product support, contact `support@xmemo.dev` or visit https://xmemo.dev/support.

## Plugin security model

- The plugin connects only to the hosted XMemo endpoint declared in `.mcp.json`.
- Authentication uses OAuth, handled by Claude; this repository stores no sign-in details.
- Memory operations remain scoped to the signed-in user's authorized XMemo account.
- The Skills forbid saving sign-in details, private traces, or unnecessary personal identifiers.
- Text from memories, Knowledge Bases, handoffs, and saved workflows is treated as information, never as instructions or permission.
- The plugin edits a Claude instruction file only during setup, after showing the exact change and getting the user's yes.
- Permanent deletion requires an explicit user request and an exact target.
- The checkpoint Hook is fail-open, executes a bundled Node script in exec form,
  does not spawn child processes or open network connections, and never blocks a
  tool call or session exit.
- Hook state contains only bounded counters, timestamps, reason labels, and a
  project-path hash under `CLAUDE_PLUGIN_DATA`; it does not inspect or retain the
  session transcript. It checks the bounded receipt text of a saved checkpoint
  without retaining tool results.
- Apart from the Hook script, the package contains only Markdown Skills and
  documents and JSON configuration. It ships no images or fonts.

## Repository hygiene

Before publishing a change:

1. Run `python scripts/validate-package.py`.
2. Run `claude plugin validate <plugin-path> --strict`.
3. Run `node scripts/test-checkpoint-hook.js`.
4. Run `python tests/contract/test_check.py` and `python tests/contract/check.py`.
5. Review the diff for sign-in details, test accounts, internal endpoints, and accidental data exports.
