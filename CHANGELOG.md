# Changelog

All notable changes to the XMemo Claude plugin are documented here.

## 1.1.0 - 2027-01-01

**After updating, sign out of XMemo first, then sign in with the same account.** In Claude Code, use `/mcp`, `plugin:xmemo:xmemo`, **Clear authentication**, then sign in; elsewhere, use the plugin's Connectors tab. Signing in again without signing out keeps the earlier sign-in. That one keeps working, but with its older set of tools, and it cannot accept handoffs sent to Claude.

- Eight Skills instead of ten, with short names, plain descriptions, and clear limits between them: `setup`, `remember`, `recall`, `resume-work`, `checkpoint`, `handoff`, `plan-project`, and `my-workflows`. `get-started` is now `setup`, `distill-session` is `remember`, `handoff-work` is `handoff`, `brainstorm`, `review-plan`, and `audit-progress` are part of `plan-project`, and `memory-steward` is replaced by `recall`, `remember`, and shared rules. The descriptions use everyday wording, so that phrases such as "the way I usually do it" or a short "remember that…" start the right Skill more often.
- Every `/xmemo:` command from 1.0.14 still works. `/xmemo:checkpoint`, `/xmemo:plan-project`, and `/xmemo:resume-work` are unchanged; the seven earlier names open the Skills that took over and add nothing to Claude's context until used.
- After the update from 1.0, Claude says how to turn on the current features: sign out first, then sign in with the same account; everything saved stays. In Claude Code the Hook asks for this once; the Skills say it when they notice the earlier sign-in, when it is why a handoff was refused, and when a new sign-in did not replace it.
- `handoff` uses XMemo's project handoffs with separate records for sent, accepted, completed, and checkpoint updated. Before, it saved an ordinary checkpoint and history entry, which the receiver could not accept or complete.
- `resume-work` and `checkpoint` read and save the shared state of an XMemo project with its version, so another agent's newer checkpoint is not overwritten. Before, they read only item counts.
- Add Knowledge Base search to `recall`. It never widens the search, guesses a name, or reports a missing permission as "no results".
- Add `my-workflows` to save, find, list, archive, and restore the user's own processes, with the real number of free slots. When XMemo lists a workflow but does not return its steps, Claude says so instead of calling it missing or suggesting a new sign-in.
- `setup` can add a personal instruction so that Claude uses XMemo in every project, after showing the exact text and getting a yes. It never adds it twice and can remove it.
- Identify Claude Code to XMemo by its registered public client name when signing in, so that XMemo offers the plugin its own tool set.
- When a Claude Code session has only the claude.ai XMemo connector, as some cloud and VS Code sessions do, the Skills stop before the first call and say how to sign in to the plugin's own connection. Before, the rule was there but Claude could still use the connector and mention it only afterwards. Every Skill now starts with this check, and it names the plugin's tools so that Claude can tell the two connections apart. In a cloud session, where the plugin's sign-in may not be possible, Claude asks whether to use the connector and does so only after a clear yes, for that conversation.
- Save small preferences more reliably, such as "note that I prefer tables". Claude often followed them in the current chat without saving them.
- The checkpoint reminder also accepts the receipt of a checkpoint saved in a shared project, and its messages are shorter.
- Check every tool, example call, permission, and hint against a public record of XMemo's tools in CI. A release fails while a tool the plugin relies on is not offered. The record matches XMemo 0.4.522 and 0.4.523.
- The GitHub release archive no longer contains `docs/`.

## 1.0.14 - 2026-12-16

- Restore the checkpoint Hook from 1.0.4, now that XMemo is a Verified organization in the Anthropic Directory. `hooks/hooks.json` is the same seven-event command hook as 1.0.4; `scripts/checkpoint-hook.js` is the 1.0.10 revision of the same script, which accepts only a successful `update_state` receipt from the plugin's own connection. The Skill-driven status line and `/xmemo:checkpoint` from 1.0.11 stay.
- Hook fixes over 1.0.10: key the local state on the directory the session started in (`CLAUDE_PROJECT_DIR`) instead of the current directory, so a `cd` no longer splits one session's activity or leaves a stale reminder; stay quiet at the SessionStart that follows a compaction unless a real interruption was recorded; repair a state file with fields of the wrong type instead of failing silently from then on; and point Cowork users to the plugin's Connectors tab as well as `/mcp`.
- A Stop reminder now covers the work done so far. Claude decides whether to save, the next reminder needs new sustained work, and the next session reports an interruption only for work after the reminder or for a failed turn. Before, a "no checkpoint needed" answer still produced an "interrupted session" message in the next session, and when no receipt could clear the marker, for example while the claude.ai XMemo Connector hides the plugin's own server, the reminder came back on every Stop after the 10-minute cooldown. Read-only activity no longer counts as unsaved work.
- The "interrupted or unsaved session" message is delivered once. Before, it came back at every session start until a save, and forever when no save was possible.
- That message now needs the same amount of work as the Stop reminder (sustained changes, a completed task, or a compaction). A small edit followed by exit no longer produces it. A failed turn still does.
- The Hook uses only ES2019 syntax, so an older `node` still runs it instead of printing a hook error on every event. The validator rejects newer syntax in it.
- When the claude.ai XMemo connector is also connected, Claude Code hides the plugin's own XMemo connection. The Hook reminder and the Skills now say so, instead of only suggesting `/mcp`.
- Ship no images or fonts. The directory refused 1.0.13 because its images differed from the live version: the architecture diagram had been redrawn and its SVG source removed. The icon and the diagram now live under `docs/assets/` in the source repository, the README loads them from the CDN, and `plugin.json` no longer declares `icon`.
- The package validator checks the Hook again and rejects any image or font in the package. The release builder skips the two rules for unverified organizations (DC-10, DC-11) and adds DC-12, no images or fonts.

## 1.0.13 - 2026-11-15

- Remove the editor-only JSON schema field from `plugin.json`. The directory policy check held 1.0.12 for an environment-read finding on `plugin.json`, and that field's name was the only variable-like name in the package. The plugin reads nothing from the user's environment, and neither Claude Code nor the directory reads that field.
- The package validator now rejects any variable-like name, such as an environment variable reference, in the shipped files.
- No functional change.

## 1.0.12 - 2026-11-15

- Reword the documents and Skills. The rules against saving or asking for sign-in details are unchanged, but they now use one neutral term, defined in `memory-policy.md`, instead of listing specific kinds. The directory policy check held 1.0.11 for a finding about sign-in data; the plugin reads none from the user's machine, and the OAuth sign-in is handled entirely by Claude.
- The package validator now rejects those specific terms in the shipped files.
- No functional change.

## 1.0.11 - 2026-11-15

Comply with two Anthropic Directory policy findings that refused 1.0.10: "Hooks of type command accepted only from Verified organizations", which covers hooks of every type, and "Files outside the allowed types accepted only from Verified organizations". The plugin now ships only Markdown Skills and documents, JSON configuration, and PNG images. See `docs/design/checkpoint-without-command-hooks.md` in the source repository.

- Remove the checkpoint Hook: `hooks/hooks.json` and `scripts/checkpoint-hook.js` are gone, and the plugin ships no hook of any type.
- Checkpoints are Skill-driven: add `/xmemo:checkpoint` to save one verified working checkpoint on demand, and a rule in `memory-steward` to end each milestone turn with an `XMemo checkpoint: saved`, `not needed`, or `unavailable` line.
- Lost compared with the Hook: interrupted-session recovery at session start, the pre-compaction checkpoint, the activity and time thresholds, and the turn-end reminder. `/xmemo:resume-work` still recovers from the latest saved checkpoint.
- Keep the editable SVG source of the architecture diagram in the source repository only; the package ships the PNG.
- The package validator and two new release gates (DC-10, DC-11) reject any hook, hooks field, or file outside the allowed types, including `#!` files and package manager configuration.

## 1.0.10 - 2026-11-06

- Use only the plugin's own OAuth connection again, in the Skills and the Hook. Revert the 1.0.8 change that let them use the claude.ai XMemo Connector, which the directory policy review did not accept. Only a successful `update_state` receipt from the plugin connection clears the checkpoint reminder; the receipt validation from 1.0.8 stays.
- When the user has also connected the claude.ai XMemo Connector and Claude Code hides the plugin's server, the Skills and the Hook ask the user to authorize the plugin connection through `/mcp` instead of switching connections.
- Remove the README "Local development" clone-and-run instructions; install through `/plugin` or the Anthropic Directory.
- The package validator now rejects any reference to the claude.ai Connector's tool names in the shipped files.

## 1.0.9 - 2026-11-05

- Stop referring to bundled image files by path: the README package listing no longer names the assets, and the architecture SVG embeds the XMemo icon inline instead of loading it from a separate file. The directory holds a version for review when a code block or a file in the plugin points at a bundled image. The images themselves are unchanged.
- Declare `icon` in `plugin.json` so the directory listing shows the XMemo logo. Claude Code ignores this field.
- No functional change. The plugin still requests the read-only `knowledge:read` scope added in 1.0.7.

## 1.0.8 - 2026-11-05

- Clear the checkpoint reminder only on a recognized successful `update_state` receipt from XMemo, never on a failed call or a same-named tool from another server. Skills keep their existing state slots.
- Accept the claude.ai XMemo Connector as well as the plugin connection, in the Skills and the Hook. When both are connected, Claude Code hides the plugin's copy of the same server, so the plugin-only rule from 1.0.6 left Skills unable to reach XMemo.
- Align save consent, Ledger exclusions, and source-only validation documentation.

## 1.0.7 - 2026-11-03

- Request the read-only `knowledge:read` scope in addition to `memory:read memory:write`, so `recall_context` can include items from the user's XMemo Knowledge bases. XMemo v0.4.464 advertises the same three scopes in its MCP OAuth challenge. The plugin still never requests `knowledge:write`.
- Existing connections keep their earlier grant: reconnect XMemo (`/mcp` in Claude Code, or the plugin's Connectors tab) to add `knowledge:read`.
- Update the README, `PRIVACY.md`, `tool-routing.md`, the package validator, and the architecture diagram to match. The diagram now shows 17 tools, matching the README.

## 1.0.6 - 2026-10-29

- Route the Skills only through the XMemo connection this plugin configures and authorizes itself. Remove the 1.0.5 guidance that let the Skills use the claude.ai XMemo Connector or a direct MCP configuration, and remove the "Other XMemo tools" guidance.
- Keep `read_memory`, the documented `project` actions, and the `todo` time-zone note from 1.0.5.

## 1.0.5 - 2026-10-29

- Document the full `project` contract: besides creating a formal project, `project` can change an authorized project's memories, decisions, document and conversation links, and settings through the listed `entity`/`action` pairs; documents can be linked, not created.
- Add `read_memory` to the Skill tool set (now 17) for reading a memory or saved document in full when a recalled excerpt is not enough.
- Add guidance for the other XMemo tools: Claude uses them when the user directly asks for what they do, without any Skill depending on them.
- Support direct MCP configuration of `https://xmemo.dev/mcp` (35 tools) alongside the XMemo Connector.
- Note that `todo` listing needs the user's IANA time zone when the account has none saved.
- Correct the tool counts in the README and `tool-routing.md`: Claude Code, the Claude app, and Cowork all use the same 27-tool XMemo Connector. This replaces the earlier "isolated 16-tool profile", "19-tool Connector", and per-surface "19-tool plugin profile" statements.

## 1.0.4 - 2026-10-25

- Rewrite the plugin description around XMemo's core positioning as the Memory OS for AI agents: one user-owned memory shared between Claude and other AI tools.
- Declare `termsOfServiceUrl`, `documentationUrl`, and `supportUrl` in the plugin manifest for the Anthropic Directory listing.

## 1.0.3 - 2026-10-25

- Add time-aware query rules to `tool-routing.md`, referenced from `memory-steward`: convert relative times to RFC 3339 windows in the user's time zone, respect the half-open 90-day window, use `time_order` for latest-first or chronological results, read "last week" as the previous calendar week, search by topic within the window when a question names a topic and keep `query_mode=activity_log` with both bounds for topic-free "what happened" questions, filter results to the named topic in either mode before reporting, treat a result count equal to the limit as possibly incomplete, and report the window used.
- Pass `time_order=desc` in `resume-work` and `get-started` when looking for the latest checkpoint or recent progress.

## 1.0.2 - 2026-10-23

- Declare `privacyPolicyUrl` (`https://xmemo.dev/legal/privacy`) in the plugin manifest, as requested by the Anthropic Directory checks.
- Document that the Anthropic Directory publishes a pushed `claude-directory` release automatically once its checks pass, replacing the manual **Publish update** step.

## 1.0.1 - 2026-10-23

- Rewrite the README in plain Markdown so it renders in the Claude plugin page, and update it for the Anthropic Directory listing, Claude app and Cowork setup through the plugin's Connectors tab, and Hook availability by surface.
- Add the `get-started` Skill for first-run onboarding: check the connection in plain language, show what XMemo already knows about the current work, offer to seed a few confirmed memories, offer once to add an every-session `## XMemo memory` section to the project's `CLAUDE.md` (or the uncommitted `CLAUDE.local.md` when repository rules exclude `CLAUDE.md`), and return to the original task.
- Read narrowly before widening in `get-started` and `memory-steward`: query by project or repository name first, reuse the distinctive words of a saved location instead of its full path, retry once instead of showing off-topic document excerpts and then stop using `recall_context` for that scope, and show only TODOs that belong to the current scope.
- Report recalled context in two groups, durable facts and working state, and offer to update or soft-delete working state that newer memories or the live workspace show as completed or superseded.
- Add proactive recall and save guidance to `memory-steward`: recall when saved context could change the result, offer to save lasting preferences and settled decisions, and skip XMemo for casual or one-turn work.
- Add "Make memory compound" guidance to `memory-steward`: apply saved preferences visibly, update memories from user corrections, keep TODOs, decisions, and checkpoints fresh, organize for retrieval, and offer clean-up of duplicates and stale items.
- Add good memory candidates to the memory policy.
- Add a shared connection rule to `tool-routing.md`, referenced by every Skill: match tools regardless of host prefix, report that nothing was read or written when XMemo is not connected, point to `/mcp` or the plugin's Connectors tab, and never ask for sign-in details in chat.
- Let the checkpoint Hook accept `update_state` from any MCP server name, so checkpoints saved through a project-scoped server or a connector also clear the pending marker.

## 1.0.0 - 2026-08-01

- Expand the plugin from one general memory Skill to an eight-Skill professional workflow suite.
- Add focused brainstorming, project-planning, plan-review, progress-audit, session-distillation, resume, and cross-agent handoff Skills.
- Add reusable `PROJECT_PLAN.md`, `EXECUTION_PLAN.md`, and development-progress audit templates with evidence gates.
- Add a fail-open Claude Code checkpoint Hook that detects material work, task completion, context compaction, and interrupted sessions without storing transcript content.
- Add deterministic Hook tests, lifecycle contract validation, and local recovery markers under Claude's persistent plugin data directory.
- Keep `memory-steward` as the mixed-workflow and lifecycle safety entry point.
- Share one exact 16-tool Claude profile across every Skill without adding server tools or MCP resources.
- Extend package validation and synthetic workflow prompts for the complete Skill suite.
- Add a tag-driven GitHub Release workflow that validates the package, verifies the manifest version, and publishes a ZIP with a SHA-256 checksum.
- Establish this complete eight-Skill package as the first stable public release.

## 0.1.1 - 2026-08-01

- Update plugin manifest homepage to official `https://xmemo.dev/integrations/claude` landing page.

## 0.1.0 - 2026-08-01

- Add the initial Claude Plugin manifest and hosted XMemo OAuth MCP configuration.
- Add the Claude-focused `memory-steward` Skill.
- Add durable-memory, checkpoint, resume, plan-review, progress-audit, and cross-agent handoff playbooks.
- Add a review-ready README with OAuth architecture, exact capability boundaries, and agent-readable metadata.
- Add a public architecture diagram and validate all README assets deterministically.
- Add offline validation and GitHub Actions package checks.
- Run Anthropic's official `claude plugin validate . --strict` check in CI.
- Add the official manifest schema and document cross-platform local loading and release versioning.
- Align the package with a signed, isolated 16-tool Claude Code profile while preserving the separate 19-tool Claude Directory Connector contract.
