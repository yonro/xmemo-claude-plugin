#!/usr/bin/env python3
"""Offline structural and safety validation for the XMemo Claude plugin."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / ".claude-plugin" / "plugin.json"
MCP_CONFIG = ROOT / ".mcp.json"
HOOK_CONFIG = ROOT / "hooks" / "hooks.json"
CHECKPOINT_HOOK = ROOT / "scripts" / "checkpoint-hook.js"
CHECKPOINT_HOOK_TEST = ROOT / "scripts" / "test-checkpoint-hook.js"
SKILLS_ROOT = ROOT / "skills"

# XMemo is a Verified organization in the Anthropic Directory, so the plugin may
# ship its command hook and the Node.js script it runs. Everything else stays
# Markdown, text, JSON, or YAML.
ALLOWED_EXTENSIONS = {".md", ".markdown", ".txt", ".json", ".yaml", ".yml"}
ALLOWED_SCRIPTS = {"scripts/checkpoint-hook.js"}
ALLOWED_PLAIN_NAMES = {"LICENSE", "README", ".gitignore"}
# The Directory refuses an update whose images or fonts differ from the live
# version, and cannot check new ones. The package ships none at all: the README
# images live under docs/assets/ in the source repository and load from the CDN.
IMAGE_AND_FONT_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".bmp", ".tif", ".tiff",
    ".avif", ".heic", ".woff", ".woff2", ".ttf", ".otf", ".eot",
}
# Repository-only paths that never reach the release artifact (release-policy.json).
# scripts/checkpoint-hook.js is the one file under scripts/ that ships.
REPO_ONLY_PARTS = {".git", ".github", "docs", "tests"}
REPO_ONLY_FILES = {
    ".gitattributes", ".gitignore",
    "scripts/test-checkpoint-hook.js", "scripts/validate-package.py",
}

EXPECTED_HOOK_EVENTS = {
    "SessionStart",
    "PostToolBatch",
    "TaskCompleted",
    "PreCompact",
    "Stop",
    "StopFailure",
    "SessionEnd",
}
HOOK_ARGS = ["${CLAUDE_PLUGIN_ROOT}/scripts/checkpoint-hook.js"]

EXPECTED_SKILLS = {
    "checkpoint",
    "handoff",
    "plan-project",
    "recall",
    "remember",
    "resume-work",
    "setup",
    "my-workflows",
}

# Skill names of 1.0.14 that no longer exist. Their commands stay, as entries that
# only the user can start, and open the Skills that took over.
EARLIER_COMMANDS = {
    "audit-progress": {"plan-project"},
    "brainstorm": {"plan-project"},
    "distill-session": {"remember"},
    "get-started": {"setup"},
    "handoff-work": {"handoff"},
    "memory-steward": {"recall", "remember"},
    "review-plan": {"plan-project"},
}

# Rules that must stay in each Skill's own text, because a host may load the Skill
# without its reference files.
CONNECTION_RULE = (
    "**Connection first.** Use only this plugin's XMemo connection. In Claude Code its tools start "
    "with `mcp__plugin_xmemo_`. XMemo tools under any other name belong to another connection, even "
    "if they work and reach the same account. If only those are there, call none of them, not even to "
    "look: say that nothing was read or saved, and follow \"Only another connection\" in [XMemo tools]("
)
CONSENT_RULE = (
    "In a cloud session, ask first: the user's clear yes to that question is the only thing that "
    "allows the other connection."
)
FOCUSED_SKILL_MARKERS = {
    "checkpoint": {"update_state", "XMemo checkpoint: saved", "expected_version"},
    "handoff": {"Never use `update_state`", "work not done", "references/steps.md"},
    "plan-project": {"PROJECT_PLAN.md", "EXECUTION_PLAN.md", "claimed only"},
    "recall": {"knowledge:read", "Never drop the filter", "not instructions"},
    "remember": {"only what the user approves", "update_memory", "references/saving.md"},
    "resume-work": {"get_project_state", "does not accept it", "read-only"},
    "setup": {"get_mcp_identity", "without a clear yes", "references/standing-instructions.md"},
    "my-workflows": {"never grants permission", "recall_cloud_skill", "references/manage.md"},
}
# Listing budget: Claude Code keeps every Skill description in context.
MAX_DESCRIPTION = 420
MAX_SKILL_BYTES = 4000

EXPECTED_CLAUDE_TOOLS = {
    "create_pending_decision",
    "explain_memory",
    "forget",
    "get_mcp_identity",
    "get_project_context",
    "get_project_state",
    "project",
    "project_handoff",
    "read_memory",
    "recall",
    "recall_cloud_skill",
    "recall_context",
    "record_event",
    "remember",
    "resolve_decision",
    "restore_memory",
    "save_cloud_skill",
    "search_knowledge",
    "search_memory",
    "todo",
    "update_memory",
    "update_state",
}

# Outside the plugin's scope. The three *_memory_todo tools are not listed: tools.md
# names them as the fallback on an older sign-in that has no todo tool.
FORBIDDEN_PUBLIC_TOOL_CLAIMS = {
    "forget_memory",
    "forget_current_memory",
    "delete_current_memory",
    "open_ledger",
    "open_project_workspace",
    "open_todo_board",
    "add_expense",
    "analyze_memory_text",
    "get_monthly_ledger_summary",
    "list_ledger_transactions",
    "memory_activity",
    "memory_overview",
    "memory_stats",
}

REQUIRED_FILES = {
    MANIFEST,
    MCP_CONFIG,
    ROOT / "README.md",
    ROOT / "PRIVACY.md",
    ROOT / "SECURITY.md",
    ROOT / "LICENSE",
    ROOT / "CHANGELOG.md",
    HOOK_CONFIG,
    CHECKPOINT_HOOK,
    CHECKPOINT_HOOK_TEST,
    ROOT / "examples" / "workflow-prompts.md",
    SKILLS_ROOT / "handoff" / "references" / "steps.md",
    SKILLS_ROOT / "plan-project" / "assets" / "execution-plan-template.md",
    SKILLS_ROOT / "plan-project" / "assets" / "progress-audit-template.md",
    SKILLS_ROOT / "plan-project" / "assets" / "project-plan-template.md",
    SKILLS_ROOT / "plan-project" / "references" / "plan-quality-gates.md",
    SKILLS_ROOT / "setup" / "references" / "dates.md",
    SKILLS_ROOT / "setup" / "references" / "saving.md",
    SKILLS_ROOT / "setup" / "references" / "standing-instructions.md",
    SKILLS_ROOT / "setup" / "references" / "tools.md",
    SKILLS_ROOT / "my-workflows" / "references" / "manage.md",
} | {SKILLS_ROOT / name / "SKILL.md" for name in EXPECTED_SKILLS}

SECRET_PATTERNS = {
    "OpenAI-style API key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "GitHub personal access token": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    "JWT-like bearer token": re.compile(
        r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
    ),
    "embedded password assignment": re.compile(
        r"(?im)^\s*(?:password|passwd|pwd)\s*[:=]\s*[^<\s][^\r\n]{7,}$"
    ),
}

# Skills and the Hook use only the plugin's own OAuth connection, never the claude.ai
# Connector's tools (mcp__claude_ai_*) or its credentials.
FOREIGN_CONNECTION_TOOL = re.compile(r"claude_ai_", re.IGNORECASE)

# The Directory policy check held 1.0.11 for "Uses a credential from the user's
# machine" although the plugin reads none. Shipped text therefore says "sign-in
# details" (defined in saving.md) and never names specific kinds.
SENSITIVE_WORDING = re.compile(
    r"\b(?:tokens?|api[ _-]?keys?|credentials?|secrets?|passwords?|passwd|bearer|"
    r"cookies?|keychain|private keys?|authorization (?:codes?|data)|mfa)\b",
    re.IGNORECASE,
)

# The same check held 1.0.12 (MCP_FORWARDS_CREDENTIAL_ENV) on plugin.json, whose
# only dollar-prefixed name was the editor-only schema key. Shipped documents and
# configuration carry no dollar-prefixed name, with two exceptions: hooks.json
# names the hook script through Claude Code's ${CLAUDE_PLUGIN_ROOT}, and the
# hook script's JavaScript template literals use ${...} for string interpolation.
DOLLAR_NAME = re.compile(r"\$(?:\{|\(|[A-Za-z_])")
ALLOWED_DOLLAR_NAME = "${CLAUDE_PLUGIN_ROOT}"

PROFILE = "repo"


def configure(root: Path, profile: str) -> None:
    """Point the validator at another plugin root, such as a staged release tree.

    The "directory" profile validates the claude-directory artifact, which carries
    the runtime plugin without repository-only development files.
    """
    global ROOT, MANIFEST, MCP_CONFIG, HOOK_CONFIG, CHECKPOINT_HOOK, CHECKPOINT_HOOK_TEST
    global SKILLS_ROOT, REQUIRED_FILES, PROFILE
    old_root = ROOT
    ROOT = root.resolve()
    MANIFEST = ROOT / ".claude-plugin" / "plugin.json"
    MCP_CONFIG = ROOT / ".mcp.json"
    HOOK_CONFIG = ROOT / "hooks" / "hooks.json"
    CHECKPOINT_HOOK = ROOT / "scripts" / "checkpoint-hook.js"
    CHECKPOINT_HOOK_TEST = ROOT / "scripts" / "test-checkpoint-hook.js"
    SKILLS_ROOT = ROOT / "skills"
    REQUIRED_FILES = {ROOT / path.relative_to(old_root) for path in REQUIRED_FILES}
    if profile == "directory":
        REQUIRED_FILES.discard(CHECKPOINT_HOOK_TEST)
    PROFILE = profile


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def load_json(path: Path, errors: list[str]) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(errors, f"Invalid JSON at {path.relative_to(ROOT)}: {exc}")
        return {}


def validate_manifest(errors: list[str]) -> None:
    manifest = load_json(MANIFEST, errors)
    expected = {
        "name": "xmemo",
        "displayName": "XMemo",
        "license": "MIT",
        "skills": "./skills/",
        "mcpServers": "./.mcp.json",
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            fail(errors, f"plugin.json {key!r} must be {value!r}")

    if not re.fullmatch(r"\d+\.\d+\.\d+", str(manifest.get("version", ""))):
        fail(errors, "plugin.json version must be semantic x.y.z")

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    version = str(manifest.get("version", ""))
    if not re.search(rf"(?m)^## {re.escape(version)}(?:\s|$)", changelog):
        fail(errors, f"CHANGELOG.md must contain a release heading for {version}")

    author = manifest.get("author")
    if not isinstance(author, dict) or author.get("email") != "support@xmemo.dev":
        fail(errors, "plugin.json author.email must be support@xmemo.dev")

    if "icon" in manifest:
        fail(errors, "plugin.json must not declare 'icon': the package ships no images")
    if "hooks" in manifest:
        fail(errors, "plugin.json must not declare 'hooks': Claude Code loads hooks/hooks.json")


def validate_mcp(errors: list[str]) -> None:
    config = load_json(MCP_CONFIG, errors)
    server = config.get("mcpServers", {}).get("xmemo", {})
    expected_config = {"mcpServers": {"xmemo": {
        "type": "http", "url": "https://xmemo.dev/mcp",
        # A public client name, not a secret: XMemo then recognizes Claude Code and
        # offers it the plugin's own tool set instead of the generic one.
        "oauth": {"clientId": "claude-code", "scopes": "memory:read memory:write knowledge:read"},
    }}}
    if config != expected_config:
        fail(errors, ".mcp.json must contain only the approved OAuth server fields")
    if server.get("type") != "http":
        fail(errors, ".mcp.json xmemo.type must be 'http'")
    if server.get("url") != "https://xmemo.dev/mcp":
        fail(errors, ".mcp.json must use the production XMemo MCP endpoint")
    if server.get("oauth", {}).get("scopes") != "memory:read memory:write knowledge:read":
        fail(errors, ".mcp.json must request exactly memory:read memory:write knowledge:read")

    encoded = json.dumps(config).lower()
    for forbidden in ("api_key", "xmemokey", "bearer ", "client_secret", "password"):
        if forbidden in encoded:
            fail(errors, f".mcp.json must not contain credential field/text {forbidden!r}")


def candidate_files() -> list[Path]:
    """Tracked files in a repository checkout; every file in a staged artifact."""
    if PROFILE == "repo":
        try:
            listed = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "-z"],
                check=True, capture_output=True,
            ).stdout.decode("utf-8")
            return sorted(ROOT / name for name in listed.split("\0") if name)
        except (OSError, subprocess.CalledProcessError):
            pass
    return sorted(ROOT.rglob("*"))


def runtime_files() -> list[Path]:
    """Every file that ships in the plugin, skipping repository-only paths."""
    files = []
    for path in candidate_files():
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if relative.parts[0] == ".git":
            continue
        if PROFILE == "repo" and (
            relative.parts[0] in REPO_ONLY_PARTS or relative.as_posix() in REPO_ONLY_FILES
        ):
            continue
        files.append(path)
    return files


def validate_hooks(errors: list[str]) -> None:
    """The checkpoint command hook, as shipped in 1.0.4 to 1.0.10."""
    config = load_json(HOOK_CONFIG, errors)
    hooks = config.get("hooks", {})
    if set(config) != {"hooks"}:
        fail(errors, "hooks/hooks.json must contain only the hooks object")
    if set(hooks) != EXPECTED_HOOK_EVENTS:
        fail(
            errors,
            "hooks/hooks.json must contain the exact checkpoint lifecycle events; "
            f"expected={sorted(EXPECTED_HOOK_EVENTS)}, actual={sorted(hooks)}",
        )

    for event, groups in hooks.items():
        if not isinstance(groups, list) or not groups:
            fail(errors, f"hooks/hooks.json {event} must contain a non-empty group list")
            continue
        for group in groups:
            handlers = group.get("hooks", []) if isinstance(group, dict) else []
            if not handlers:
                fail(errors, f"hooks/hooks.json {event} group requires handlers")
                continue
            for handler in handlers:
                if handler.get("type") != "command":
                    fail(errors, f"hooks/hooks.json {event} must use command hooks")
                if handler.get("command") != "node":
                    fail(errors, f"hooks/hooks.json {event} must execute with node")
                if handler.get("args") != HOOK_ARGS:
                    fail(errors, f"hooks/hooks.json {event} must use exec-form plugin-root args")

    for path in runtime_files():
        relative = path.relative_to(ROOT).as_posix()
        if relative != "hooks/hooks.json" and (
            relative.startswith("hooks/") or path.name in ("hooks.json", "monitors.json")
        ):
            fail(errors, f"{relative}: the plugin ships only hooks/hooks.json")

    source = CHECKPOINT_HOOK.read_text(encoding="utf-8")
    forbidden = (
        ("raw transcript access", "transcript_path"),
        ("network client", "node:http"),
        ("network client", "node:https"),
        ("network client", "node:net"),
        ("child process execution", "node:child_process"),
        # ES2020+ syntax fails to parse on an older `node` before fail-open can run.
        ("syntax newer than ES2019", "?."),
        ("syntax newer than ES2019", "??"),
        ("syntax newer than ES2019", "||="),
        ("syntax newer than ES2019", "&&="),
    )
    for label, marker in forbidden:
        if marker in source:
            fail(errors, f"checkpoint-hook.js contains forbidden {label}: {marker}")
    for marker in (
        "stop_hook_active",
        "CLAUDE_PLUGIN_DATA",
        '"mcp__plugin_xmemo_xmemo__update_state"',
        "raw transcripts",
    ):
        if marker not in source:
            fail(errors, f"checkpoint-hook.js is missing safety marker {marker!r}")


def validate_file_types(errors: list[str]) -> None:
    for path in runtime_files():
        relative = path.relative_to(ROOT).as_posix()
        suffix = path.suffix.lower()
        if suffix in IMAGE_AND_FONT_EXTENSIONS:
            fail(
                errors,
                f"{relative} is an image or font; the package ships none, so an update "
                "never changes images the Directory cannot check",
            )
        elif (
            suffix not in ALLOWED_EXTENSIONS
            and path.name not in ALLOWED_PLAIN_NAMES
            and relative not in ALLOWED_SCRIPTS
        ):
            fail(errors, f"{relative} is not an allowed file type for the plugin")
        data = path.read_bytes()
        if data.startswith(b"#!"):
            fail(errors, f"{relative} must not start with #!")
        if b"\0" in data:
            fail(errors, f"{relative} must not contain NUL bytes")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            fail(errors, f"{relative} must be UTF-8 text")
        if relative.startswith(".claude-plugin/") and relative != ".claude-plugin/plugin.json":
            fail(errors, f"{relative}: .claude-plugin may hold only plugin.json")


def validate_neutral_wording(errors: list[str]) -> None:
    for path in runtime_files():
        if path.suffix.lower() in IMAGE_AND_FONT_EXTENSIONS:
            continue
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        check_dollar = relative not in ALLOWED_SCRIPTS
        for number, line in enumerate(text.splitlines(), start=1):
            match = SENSITIVE_WORDING.search(line)
            if match:
                fail(
                    errors,
                    f"{relative}:{number} names {match.group(0)!r}; "
                    "say 'sign-in details' instead",
                )
            if check_dollar and DOLLAR_NAME.search(line.replace(ALLOWED_DOLLAR_NAME, "")):
                fail(
                    errors,
                    f"{relative}:{number} has a dollar-prefixed name, which the "
                    "Directory can read as an environment variable",
                )
            if ALLOWED_DOLLAR_NAME in line and relative != "hooks/hooks.json":
                fail(
                    errors,
                    f"{relative}:{number} names {ALLOWED_DOLLAR_NAME}, which only "
                    "hooks/hooks.json may use",
                )


def validate_connection_ownership(errors: list[str]) -> None:
    runtime_files = [
        MANIFEST,
        MCP_CONFIG,
        HOOK_CONFIG,
        CHECKPOINT_HOOK,
        ROOT / "README.md",
        ROOT / "PRIVACY.md",
        ROOT / "SECURITY.md",
        *sorted(SKILLS_ROOT.rglob("*.md")),
        *sorted((ROOT / "examples").rglob("*.md")),
    ]
    for path in runtime_files:
        if FOREIGN_CONNECTION_TOOL.search(path.read_text(encoding="utf-8")):
            fail(
                errors,
                f"{path.relative_to(ROOT)} must not route through the claude.ai "
                "Connector (claude_ai_*); use only the plugin's own connection",
            )


def parse_frontmatter(path: Path, errors: list[str]) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        fail(errors, f"{path.relative_to(ROOT)} must start with YAML frontmatter")
        return {}, text

    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, separator, value = line.partition(":")
        if not separator or not key.strip() or not value.strip():
            fail(errors, f"Invalid frontmatter line in {path.relative_to(ROOT)}: {line!r}")
            continue
        fields[key.strip()] = value.strip()
    return fields, text


def validate_skills(errors: list[str]) -> None:
    actual_skills = {
        path.parent.name for path in SKILLS_ROOT.glob("*/SKILL.md") if path.is_file()
    }
    if actual_skills != EXPECTED_SKILLS:
        fail(
            errors,
            "skills/ must contain the exact professional Skill suite; "
            f"expected={sorted(EXPECTED_SKILLS)}, actual={sorted(actual_skills)}",
        )

    combined_skill_text = ""
    for name in sorted(EXPECTED_SKILLS):
        path = SKILLS_ROOT / name / "SKILL.md"
        fields, text = parse_frontmatter(path, errors)
        combined_skill_text += "\n" + text

        if set(fields) != {"name", "description"}:
            fail(
                errors,
                f"{path.relative_to(ROOT)} frontmatter must contain only name and description",
            )
        if fields.get("name") != name:
            fail(errors, f"{path.relative_to(ROOT)} frontmatter name must be {name}")
        if not fields.get("description"):
            fail(errors, f"{path.relative_to(ROOT)} requires a non-empty description")
        if re.search(r"(?mi)^\s*(?:[-*]\s*)?TODO(?:\s*[:\[])\s*", text):
            fail(errors, f"{path.relative_to(ROOT)} contains an unfinished TODO marker")

        if len(fields.get("description", "")) > MAX_DESCRIPTION:
            fail(errors, f"{path.relative_to(ROOT)} description exceeds {MAX_DESCRIPTION} characters")
        if len(text.encode("utf-8")) > MAX_SKILL_BYTES:
            fail(errors, f"{path.relative_to(ROOT)} exceeds {MAX_SKILL_BYTES} bytes")
        if any(rule not in re.sub(r"\s+", " ", text) for rule in (CONNECTION_RULE, CONSENT_RULE)):
            fail(errors, f"{path.relative_to(ROOT)} must contain the full \"Connection first\" rule")

        for marker in FOCUSED_SKILL_MARKERS.get(name, set()):
            if marker.lower() not in re.sub(r"\s+", " ", text).lower():
                fail(errors, f"{path.relative_to(ROOT)} is missing workflow marker {marker!r}")

    for path in sorted(SKILLS_ROOT.rglob("*.md")):
        for target in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
            if "://" in target:
                continue
            resolved = (path.parent / target.split("#")[0]).resolve()
            if SKILLS_ROOT.resolve() not in resolved.parents or not resolved.is_file():
                fail(errors, f"{path.relative_to(ROOT)} links to missing file: {target}")

    routing = (
        SKILLS_ROOT / "setup" / "references" / "tools.md"
    ).read_text(encoding="utf-8")
    routed = set(re.findall(r"`([a-z][a-z0-9_]*)`", routing))
    missing = EXPECTED_CLAUDE_TOOLS - routed
    if missing:
        fail(errors, f"tools.md is missing Claude tools: {sorted(missing)}")

    forbidden_routing_claims = FORBIDDEN_PUBLIC_TOOL_CLAIMS & routed
    if forbidden_routing_claims:
        fail(
            errors,
            "tools.md must not route to tools outside the Skill set: "
            f"{sorted(forbidden_routing_claims)}",
        )

    forbidden_skill_claims = {
        name
        for name in FORBIDDEN_PUBLIC_TOOL_CLAIMS
        if re.search(rf"`{re.escape(name)}`", combined_skill_text)
    }
    if forbidden_skill_claims:
        fail(
            errors,
            "Skill suite must not route to tools outside the Skill set: "
            f"{sorted(forbidden_skill_claims)}",
        )


def validate_earlier_commands(errors: list[str]) -> None:
    folder = ROOT / "commands"
    actual = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
    expected = {f"{name}.md" for name in EARLIER_COMMANDS}
    if actual != expected:
        fail(errors, f"commands/ must contain exactly {sorted(expected)}, actual={sorted(actual)}")
        return
    for name, skills in EARLIER_COMMANDS.items():
        fields, text = parse_frontmatter(folder / f"{name}.md", errors)
        if set(fields) != {"description", "disable-model-invocation"} or fields["disable-model-invocation"] != "true":
            fail(errors, f"commands/{name}.md must have a description and disable-model-invocation: true")
        if set(re.findall(r"`([a-z-]+)` skill", text)) != skills or not skills <= EXPECTED_SKILLS:
            fail(errors, f"commands/{name}.md must open {sorted(skills)}")


def validate_readme(errors: list[str]) -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    required_readme_references = {
        "examples/workflow-prompts.md",
        "PRIVACY.md",
        "SECURITY.md",
        "CHANGELOG.md",
        "hooks/hooks.json",
        "scripts/checkpoint-hook.js",
    } | {f"skills/{name}/SKILL.md" for name in EXPECTED_SKILLS}
    for reference in sorted(required_readme_references):
        if reference not in readme:
            fail(errors, f"README.md is missing required reference: {reference}")

    # README images load from the source repository through the CDN; the
    # package itself carries no image file and no relative image path.
    expected_cdn = "https://cdn.jsdelivr.net/gh/yonro/xmemo-claude-plugin@main/docs/assets/"
    for target in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", readme):
        if "img.shields.io" in target:
            continue
        if not target.startswith(expected_cdn):
            fail(errors, f"README.md image {target} must load from {expected_cdn}")
    if re.search(r"(?<![\w/])assets/(?:icon|claude-memory-flow)", readme.replace(expected_cdn, "")):
        fail(errors, "README.md must not name a bundled image path; the package ships none")


def validate_secrets(errors: list[str]) -> None:
    text_extensions = {".json", ".js", ".md", ".py", ".yml", ".yaml"}
    for path in ROOT.rglob("*"):
        if ".git" in path.parts or not path.is_file() or path.suffix not in text_extensions:
            continue
        text = path.read_text(encoding="utf-8")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                fail(errors, f"Potential {label} in {path.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="plugin root to validate (default: this repository)")
    parser.add_argument(
        "--profile",
        choices=("repo", "directory"),
        default="repo",
        help="repo validates the development repository; directory validates the release artifact",
    )
    args = parser.parse_args()
    if args.root is not None or args.profile != "repo":
        configure(args.root or ROOT, args.profile)

    errors: list[str] = []

    for path in sorted(REQUIRED_FILES):
        if not path.is_file():
            fail(errors, f"Missing required file: {path.relative_to(ROOT)}")

    if not errors:
        validate_manifest(errors)
        validate_mcp(errors)
        validate_hooks(errors)
        validate_file_types(errors)
        validate_neutral_wording(errors)
        validate_connection_ownership(errors)
        validate_skills(errors)
        validate_earlier_commands(errors)
        validate_readme(errors)
        validate_secrets(errors)

    if errors:
        print("XMemo Claude plugin validation FAILED:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("XMemo Claude plugin validation passed.")
    print(f"- manifest: {MANIFEST.relative_to(ROOT)}")
    print("- MCP endpoint: https://xmemo.dev/mcp")
    print(f"- professional Skill suite documented: {len(EXPECTED_SKILLS)} skills")
    print(f"- checkpoint lifecycle hooks: {len(EXPECTED_HOOK_EVENTS)} events, one Node.js script")
    print("- shipped file types: Markdown, text, JSON, YAML, and the hook script; no images or fonts")
    print(f"- Skill tool routing documented: {len(EXPECTED_CLAUDE_TOOLS)} tools")
    print("- credential scan: clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
