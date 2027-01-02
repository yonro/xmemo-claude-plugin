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
- No changes to personal instructions. Permanent deletion requires explicit confirmation.
- Only declarative Skills and configuration ship. No command hooks or local scripts.

## Repository hygiene

Before publishing a change:

1. Run `python scripts/validate-package.py`.
2. Run `claude plugin validate <plugin-path> --strict`.
3. Check that the staged tree has no hooks or scripts.
4. Run `python tests/contract/test_check.py` and `python tests/contract/check.py`.
5. Review the diff for sign-in details, test accounts, internal endpoints, and accidental data exports.
