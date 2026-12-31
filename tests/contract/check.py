"""Contract between the plugin and the public XMemo MCP tools.

Default run (offline, no dependencies): checks the committed public lock, every
tool the Skills name, every example call, the OAuth scopes and the tool hints.

  python tests/contract/check.py                      offline check, used by CI
  python tests/contract/check.py --release            also fail while the plugin
                                                      relies on a requested tool
  python tests/contract/check.py --runtime FILE|DIR   compare the lock with the
                                                      service's descriptors
  python tests/contract/check.py --host FILE          compare with a tools/list
                                                      result from a real client
  python tests/contract/check.py --runtime ... --record "label"

The lock holds validation keywords only: tool names, parameters, types, limits,
hints and scopes that every signed-in client can already read. Descriptions,
defaults, examples and server metadata are never copied into this repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK = Path("tests/contract/tools.json")
SNAPSHOTS = "tests/data"
SNAPSHOT = "mcp_claude_plugin_tools_descriptor_snapshot.json"
REQUESTED_SNAPSHOT = "mcp_chatgpt_tools_descriptor_snapshot.json"
OLDER_SNAPSHOT = "mcp_ordinary_full_tools_descriptor_snapshot.json"
HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
CHILD_MAPS = ("properties", "$defs")
CHILD_LISTS = ("oneOf", "anyOf", "allOf")
CHILD = ("if", "then", "else", "items", "not", "additionalProperties")
SCALAR = (
    "type", "enum", "required", "const", "pattern", "minimum", "maximum",
    "minItems", "maxItems", "minLength", "maxLength", "minProperties",
)
DROPPED = ("title", "description", "default", "examples", "format")

# What each handoff step takes. The service ignores or refuses anything else.
HANDOFF_FIELDS = {
    "create": ({"project", "summary", "next_action", "workstream", "idempotency_key"},
               {"to_agent", "to_actor_id", "verified_refs", "unverified_refs",
                "unknown_refs", "do_not_repeat_refs"}),
    "ack": ({"project", "handoff_id", "expected_version", "idempotency_key"}, {"note"}),
    "complete": ({"project", "handoff_id", "expected_version", "note"}, set()),
    "reconcile": ({"project", "handoff_id", "expected_version", "workstream",
                   "checkpoint_version", "summary", "next_action"}, set()),
    "cancel": ({"project", "handoff_id", "expected_version"}, {"note"}),
}
REQUIRED_EXAMPLES = {
    ("project_handoff", action) for action in HANDOFF_FIELDS
} | {
    ("save_cloud_skill", "save"), ("save_cloud_skill", "archive"),
    ("save_cloud_skill", "restore"), ("recall_cloud_skill", "active"),
    ("recall_cloud_skill", "archived"), ("search_knowledge", ""),
    ("update_state", ""), ("get_project_state", ""), ("todo", "create"), ("todo", "list"),
}


class ContractError(Exception):
    """The plugin and the public tool contract disagree."""


def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ContractError(f"duplicate JSON field {key!r}")
        out[key] = value
    return out


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def shape(node):
    """Keep validation keywords only; refuse one this checker cannot evaluate."""
    if isinstance(node, bool):
        return node
    out = {}
    for key, value in node.items():
        if key in CHILD_MAPS:
            out[key] = {name: shape(child) for name, child in value.items()}
        elif key in CHILD_LISTS:
            out[key] = [shape(child) for child in value]
        elif key in CHILD:
            out[key] = shape(value)
        elif key in SCALAR or (key == "$ref" and value.startswith("#/")):
            out[key] = value
        elif key not in DROPPED:
            raise ContractError(f"unreviewed schema keyword {key!r}")
    return out


TYPES = {
    "object": dict, "array": list, "string": str, "boolean": bool, "null": type(None),
}


def is_type(value, name: str) -> bool:
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, TYPES[name])


def valid(schema, value, root=None) -> bool:
    """A small JSON Schema evaluator for exactly the keywords shape() keeps."""
    if isinstance(schema, bool):
        return schema
    root = schema if root is None else root
    if "$ref" in schema:
        target = root
        for part in schema["$ref"][2:].split("/"):
            target = target[part]
        if not valid(target, value, root):
            return False
    kinds = schema.get("type")
    if kinds is not None:
        names = [kinds] if isinstance(kinds, str) else kinds
        if not any(is_type(value, name) for name in names):
            return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if "const" in schema and value != schema["const"]:
        return False
    if isinstance(value, str):
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value)):
            return False
        if "pattern" in schema and not re.search(schema["pattern"], value):
            return False
    if is_type(value, "number"):
        if not schema.get("minimum", value) <= value <= schema.get("maximum", value):
            return False
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value)):
            return False
        if "items" in schema and not all(valid(schema["items"], v, root) for v in value):
            return False
    if isinstance(value, dict):
        if len(value) < schema.get("minProperties", 0):
            return False
        if any(name not in value for name in schema.get("required", ())):
            return False
        known = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for name, item in value.items():
            if not valid(known[name] if name in known else extra, item, root):
                return False
    if not all(valid(s, value, root) for s in schema.get("allOf", ())):
        return False
    if "anyOf" in schema and not any(valid(s, value, root) for s in schema["anyOf"]):
        return False
    if "oneOf" in schema and sum(valid(s, value, root) for s in schema["oneOf"]) != 1:
        return False
    if "not" in schema and valid(schema["not"], value, root):
        return False
    if "if" in schema:
        branch = "then" if valid(schema["if"], value, root) else "else"
        if not valid(schema.get(branch, True), value, root):
            return False
    return True


def names_in(schema) -> set[str]:
    if isinstance(schema, bool):
        return set()
    names = set(schema.get("properties", {}))
    for key in CHILD_LISTS:
        for branch in schema.get(key, ()):
            names |= names_in(branch)
    return names


def project(tool: dict) -> dict:
    schemes = tool.get("securitySchemes") or tool.get("_meta", {}).get("securitySchemes") or []
    if len(schemes) != 1 or schemes[0].get("type") != "oauth2":
        raise ContractError("expected exactly one OAuth2 scheme per tool")
    hints = tool.get("annotations", {})
    return {
        "input": shape(tool["inputSchema"]),
        "output": shape(tool.get("outputSchema") or {}),
        "scopes": sorted(schemes[0]["scopes"]),
        "hints": {key: hints.get(key) for key in HINTS},
    }


def descriptors(path: Path, snapshot: str = SNAPSHOT) -> dict:
    data = load(path / SNAPSHOTS / snapshot if path.is_dir() else path)
    data = data.get("result", data)
    if data.get("nextCursor"):
        raise ContractError("the tools/list result is incomplete; pass every page")
    tools = data.get("tools", data)
    if isinstance(tools, list):
        tools = unique((tool["name"], tool) for tool in tools)
    return tools


def calls(root: Path):
    """Every example call in the shipped Markdown, as (file, tool, arguments)."""
    for path in sorted([*(root / "skills").rglob("*.md"), *(root / "examples").rglob("*.md")]):
        text = path.read_text(encoding="utf-8")
        where = path.relative_to(root).as_posix()
        if len(re.findall(r"^```", text, re.MULTILINE)) % 2:
            raise ContractError(f"{where}: unbalanced code fence")
        for block in re.findall(r"^```json[ \t]*\n(.*?)^```[ \t]*$", text, re.DOTALL | re.MULTILINE):
            for line in filter(str.strip, block.splitlines()):
                try:
                    call = json.loads(line, object_pairs_hook=unique)
                except json.JSONDecodeError as exc:
                    raise ContractError(f"{where}: example is not one JSON call per line") from exc
                if set(call) != {"tool", "arguments"}:
                    raise ContractError(f"{where}: an example needs exactly tool and arguments")
                yield where, call["tool"], call["arguments"]


def selector(name: str, args: dict) -> str:
    if name == "save_cloud_skill":
        return args.get("action", "save")
    if name == "recall_cloud_skill":
        return args.get("list", "lookup")
    return args.get("action", "")


def problem(tool: dict, name: str, args: dict) -> str | None:
    """Why a call is not acceptable, or None. Stricter than the server on writes."""
    unknown = set(args) - names_in(tool["input"])
    if unknown:
        return f"unknown parameters {sorted(unknown)}"
    if not valid(tool["input"], args):
        return "arguments do not match the input schema"
    if any(isinstance(v, str) and not v.strip() for v in args.values()):
        return "blank argument"
    if name == "project_handoff":
        required, optional = HANDOFF_FIELDS[args["action"]]
        missing, extra = required - set(args), set(args) - required - optional - {"action"}
        if missing or extra:
            return f"handoff {args['action']}: missing {sorted(missing)}, not allowed {sorted(extra)}"
        if args["action"] == "create" and not {"to_agent", "to_actor_id"} & set(args):
            return "a handoff needs a named recipient"
        if any(args.get(k, 1) < 1 for k in ("expected_version", "checkpoint_version")):
            return "versions start at 1"
        if len(args.get("note", "")) > 1000:
            return "a handoff note has at most 1000 characters"
        refs = [ref for k, v in args.items() if k.endswith("_refs") for ref in v or ()]
        if len(refs) != len(set(refs)):
            return "evidence lists must not overlap"
    if name == "update_state" and "project" in args and "expected_version" not in args:
        return "a project slot write needs expected_version"
    if name == "todo" and args["action"] in ("create", "update") and not args.get("client_mutation_id"):
        return "todo create and update need client_mutation_id"
    if name == "todo" and args["action"] == "list" and "owner_timezone" not in args:
        return "todo list needs owner_timezone"
    if name == "recall_cloud_skill" and not {"list", "name", "query"} & set(args):
        return "needs list, name or query"
    if name == "recall_cloud_skill" and "list" in args and {"name", "query"} & set(args):
        return "list cannot be combined with name or query"
    if name == "save_cloud_skill" and args.get("action", "save") != "save":
        if set(args) != {"action", "skill_id", "expected_version", "idempotency_key"}:
            return "archive and restore take skill_id, expected_version and idempotency_key only"
    return None


def routed_tools(root: Path) -> set[str]:
    """Tool names in the routing tables: the first cell or cells of each row."""
    text = (root / "skills/setup/references/tools.md").read_text(encoding="utf-8")
    found = set()
    for row in re.findall(r"^\|(?!\s*-)(.+)\|\s*$", text, re.MULTILINE):
        found.update(re.findall(r"`([a-z]+(?:_[a-z]+)*)`", row.split("|")[-1]))
    return found


def check(root: Path = ROOT, release: bool = False) -> dict:
    lock = load(root / LOCK)
    tools, requested, older = lock["tools"], lock["requested"], lock["older_connection"]
    if lock["digest"] != digest({k: v for k, v in lock.items() if k != "digest"}):
        raise ContractError("the lock was edited by hand; record it again")
    if set(tools) & set(requested):
        raise ContractError("a requested tool is now public; record the lock again")
    known = {**tools, **requested}

    for name, tool in known.items():
        hints, scopes = tool["hints"], tool["scopes"]
        if any(type(hints[key]) is not bool for key in HINTS):
            raise ContractError(f"{name}: every hint must be true or false")
        if hints["readOnlyHint"] and hints["destructiveHint"]:
            raise ContractError(f"{name}: read-only and destructive")
        expected = (["knowledge:read"] if name == "search_knowledge"
                    else ["memory:read"] if hints["readOnlyHint"] else ["memory:write"])
        if scopes != expected:
            raise ContractError(f"{name}: scopes {scopes}, expected {expected}")

    config = load(root / ".mcp.json")["mcpServers"]["xmemo"]["oauth"]["scopes"].split()
    needed = {scope for tool in known.values() for scope in tool["scopes"]}
    if set(config) != needed:
        raise ContractError(f".mcp.json scopes {sorted(config)} differ from {sorted(needed)}")

    routed = routed_tools(root)
    if routed - set(known):
        raise ContractError(f"tools.md routes to unknown tools {sorted(routed - set(known))}")

    seen, used = set(), set()
    for where, name, args in calls(root):
        if name not in known:
            raise ContractError(f"{where}: {name} is not a public tool")
        if name not in routed:
            raise ContractError(f"{where}: {name} is missing from tools.md")
        why = problem(known[name], name, args)
        if why:
            raise ContractError(f"{where}: {name}: {why}")
        seen.add((name, selector(name, args)))
        used.add(name)
    missing = {item for item in REQUIRED_EXAMPLES if item not in seen}
    if missing:
        raise ContractError(f"missing example calls {sorted(missing)}")

    # Any other tool name in the shipped text must exist somewhere real.
    every = set(known) | set(older)
    vocabulary = {p for tool in known.values() for p in names_in(tool["input"])}
    for path in sorted((root / "skills").rglob("*.md")):
        if path.parent.name == "assets":  # file templates with their own status words
            continue
        for word in re.findall(r"`([a-z]+(?:_[a-z]+)+)`", path.read_text(encoding="utf-8")):
            if word not in every and word not in vocabulary and word not in lock["result_words"]:
                raise ContractError(f"{path.relative_to(root)}: unknown name `{word}`")

    pending = sorted(routed & set(requested))
    if release and pending:
        raise ContractError(
            "not releasable: the service does not offer these tools to the plugin yet: "
            + ", ".join(pending))
    return {"tools": len(tools), "routed": len(routed), "examples": len(seen),
            "pending": pending, "digest": lock["digest"]}


def compare(expected: dict, actual: dict, label: str) -> None:
    changes = []
    for name in sorted(set(expected) | set(actual)):
        if name not in actual:
            changes.append(f"- {name}")
        elif name not in expected:
            changes.append(f"+ {name}")
        else:
            changes += [f"~ {name}.{key}" for key in expected[name]
                        if expected[name][key] != actual[name].get(key)]
    if changes:
        raise ContractError(f"{label} differs from the lock: " + ", ".join(changes))


def host_projection(tools: dict) -> dict:
    """A client may not relay scopes, so compare what tools/list always carries."""
    return {name: {"input": shape(t["inputSchema"]),
                   "hints": {k: t.get("annotations", {}).get(k) for k in HINTS}}
            for name, t in tools.items()}


def record(root: Path, runtime: Path, label: str) -> None:
    if not re.fullmatch(r"[\w .()-]+", label):
        raise ContractError("use a short public label")
    old = load(root / LOCK) if (root / LOCK).is_file() else {"result_words": []}
    tools = {name: project(t) for name, t in sorted(descriptors(runtime).items())}
    wanted = ("recall_cloud_skill", "save_cloud_skill", "search_knowledge")
    requested = {}
    if runtime.is_dir():
        source = descriptors(runtime, REQUESTED_SNAPSHOT)
        requested = {name: project(source[name]) for name in wanted if name not in tools}
        previous = descriptors(runtime, OLDER_SNAPSHOT)
        older = {name: sorted(names_in(t["inputSchema"])) for name, t in sorted(previous.items())}
    else:
        requested = {k: v for k, v in old["requested"].items() if k not in tools}
        older = old["older_connection"]
    lock = {"source": label, "tools": tools, "requested": requested,
            "older_connection": older, "result_words": old["result_words"]}
    lock["digest"] = digest(lock)
    (root / LOCK).write_text(json.dumps(lock, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--host", type=Path)
    parser.add_argument("--record", metavar="LABEL")
    args = parser.parse_args()
    try:
        if args.record:
            if not args.runtime:
                parser.error("--record needs --runtime")
            record(args.root, args.runtime, args.record)
        lock = load(args.root / LOCK)
        if args.runtime:
            compare(lock["tools"], {n: project(t) for n, t in descriptors(args.runtime).items()},
                    "the service")
        if args.host:
            compare({n: {k: t[k] for k in ("input", "hints")} for n, t in lock["tools"].items()},
                    host_projection(descriptors(args.host)), "the connected client")
        result = check(args.root, args.release)
    except (ContractError, KeyError, ValueError, OSError) as exc:
        print(f"contract check failed: {exc}", file=sys.stderr)
        return 1
    print(f"contract ok: {result['tools']} public tools, {result['routed']} used by the Skills, "
          f"{result['examples']} example calls, digest {result['digest'][:16]}")
    print("service: " + ("matches the lock" if args.runtime else "not compared in this run")
          + "; client: " + ("matches the lock" if args.host else "not compared in this run"))
    if result["pending"]:
        print("requested, not offered yet (blocks a release): " + ", ".join(result["pending"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
