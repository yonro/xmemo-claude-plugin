[![XMemo](https://cdn.jsdelivr.net/gh/yonro/xmemo-claude-plugin@main/docs/assets/icon.png)](https://xmemo.dev/integrations/claude)

# XMemo for Claude

**One memory you own, shared by Claude and your other AI tools.**

XMemo keeps your decisions, preferences, ideas, and unfinished work, so a new chat,
another computer, or another AI tool can continue where you stopped.

[![Validation](https://img.shields.io/github/actions/workflow/status/yonro/xmemo-claude-plugin/validate.yml?branch=main&style=flat-square&logo=githubactions&logoColor=white&label=validation)](https://github.com/yonro/xmemo-claude-plugin/actions/workflows/validate.yml)
![Plugin version](https://img.shields.io/badge/plugin-v1.1.0-8B5CF6?style=flat-square)
[![License](https://img.shields.io/github/license/yonro/xmemo-claude-plugin?style=flat-square)](LICENSE)

## Get started

You need an XMemo account. Plugin availability depends on your Claude plan and
workspace; see [Use plugins in
Claude](https://support.claude.com/en/articles/13837440-use-plugins-in-claude).

**Claude Code**

1. Run `/plugin`, find **XMemo**, and install it.
2. Run `/mcp`, select XMemo, and sign in in the browser.
3. Say **"Set up XMemo"**.

**Claude app and Cowork**

1. Open **Customize > Plugins**, find **XMemo**, and add it.
2. Open the plugin's **Connectors** tab, select **Connect**, and sign in.
3. Start a new chat and say **"Set up XMemo"**.

Setup checks the connection, can add a short instruction so that Claude uses XMemo in
future chats, and shows you a first result. It changes nothing without your yes.

**Updating from 1.0?** Sign out of XMemo first, then sign in with the same account. In
Claude Code, run `/mcp`, select `plugin:xmemo:xmemo`, choose **Clear authentication**, then
sign in; in the Claude app and Cowork, use the plugin's **Connectors** tab. Signing in again
without signing out keeps the earlier sign-in, which has older tools and cannot accept
handoffs sent to Claude. Everything you saved stays.

## What you can do

| Skill | Say something like |
| --- | --- |
| [Set up XMemo](skills/setup/SKILL.md) `/xmemo:setup` | "Set up XMemo." |
| [Capture key ideas](skills/remember/SKILL.md) `/xmemo:remember` | "Remember that we ship on Tuesdays." "Keep the key points of this chat." |
| [Use my knowledge](skills/recall/SKILL.md) `/xmemo:recall` | "Why did we drop the free plan?" "What does our handbook say about returns?" |
| [Pick up where I left off](skills/resume-work/SKILL.md) `/xmemo:resume-work` | "Where did I leave off on the guide?" |
| [Save my progress](skills/checkpoint/SKILL.md) `/xmemo:checkpoint` | "Save where we are, I'm switching to my laptop." |
| [Hand off work](skills/handoff/SKILL.md) `/xmemo:handoff` | "Hand the link check to ChatGPT." "Did ChatGPT finish it?" |
| [Plan and review with my decisions](skills/plan-project/SKILL.md) `/xmemo:plan-project` | "Check this plan against what we decided." |
| [Reuse my workflows](skills/my-workflows/SKILL.md) `/xmemo:my-workflows` | "Save this as my weekly report process." "Use my usual release checklist." |

Commands from 1.0, such as `/xmemo:get-started` or `/xmemo:memory-steward`, still work
and open the Skill that replaced them.

You can write in any language; Claude answers in yours. More prompts are in
[example prompts](examples/workflow-prompts.md).

## Good to know

- **You decide what is saved.** Claude saves when you ask, and shows you the text first
  when there are several items or something would be replaced. Deleting is recoverable
  unless you ask for a permanent deletion.
- **Accepted is not done.** A handoff has separate records for sent, accepted, and
  completed. Claude reports only the ones XMemo confirmed. The other AI tool needs its
  own XMemo connection, and you tell it to pick the work up.
- **Knowledge Bases are searched by ID, not by name.** Personal memories, personal
  Knowledge Bases, and team Knowledge Bases stay separate.
- **Saved workflows are reference text.** Claude checks each step against your current
  request and never runs one by itself. XMemo calls them Cloud Skills.
- **Features can depend on your connection.** If your sign-in does not offer one,
  Claude says so instead of using something else.

## Connection and permissions

The plugin connects only to `https://xmemo.dev/mcp`. You sign in through your browser,
and Claude handles and stores the sign-in. The claude.ai XMemo connector is separate, with
its own permissions. If a Claude Code session has only that one, Claude says so and reads or
saves nothing:

- On a computer, sign in to `plugin:xmemo:xmemo` through `/mcp`. If it is not listed, turn
  the connector off for Claude Code and start a new session.
- In a cloud session, where the plugin's sign-in may not be possible, Claude asks whether to
  use the connector. It does so only after your yes, and only for that conversation.

| Permission | Used for |
| --- | --- |
| `memory:read` | Look up memories, progress, handoffs, and workflows |
| `memory:write` | Save, change, and delete what you ask for |
| `knowledge:read` | Search Knowledge Bases, read-only |

[XMemo tools](skills/setup/references/tools.md) lists every tool the plugin uses and when.

## The checkpoint reminder

In Claude Code and Cowork, the plugin runs one small script,
[`scripts/checkpoint-hook.js`](scripts/checkpoint-hook.js), at the points listed in
[`hooks/hooks.json`](hooks/hooks.json). It needs `node`; everything else works without it.

- **What it does:** after sustained work, a completed task, or a context compaction, it
  reminds Claude once to consider saving progress. After an interrupted session, it
  mentions that once at the next start. Claude decides; the script never saves to XMemo.
- **What it stores:** a hash of the project path, activity counts, reason labels, and
  times, in the plugin's own data folder on your computer.
- **What it never does:** open the conversation transcript, read prompts or files, use
  the network, start other programs, or block your work. It checks the short receipt of
  a saved checkpoint and does not keep it.

## Documents

- [Privacy](PRIVACY.md), [Security](SECURITY.md), [Changelog](CHANGELOG.md), [MIT license](LICENSE)
- XMemo [privacy policy](https://xmemo.dev/legal/privacy), [terms](https://xmemo.dev/legal/tos), and [support](https://xmemo.dev/support)
- [Documentation](https://docs.xmemo.dev/docs/mcp/claude-code)

## For contributors

These need a source checkout; the published package leaves them out.

```bash
python scripts/validate-package.py
node scripts/test-checkpoint-hook.js
python tests/contract/test_check.py
python tests/contract/check.py
claude plugin validate . --strict
```

`tests/contract/tools.json` holds the public tool names, parameters, permissions, and
hints the plugin was checked against. `python tests/scenarios/run.py` runs
example conversations in Claude Code against synthetic data; it uses your Claude plan. A
release also runs `check.py --release`, which
fails while the plugin relies on a tool that XMemo does not offer it. Every published
change needs a new version in `.claude-plugin/plugin.json`.
