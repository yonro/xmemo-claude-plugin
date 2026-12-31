"""Tests for check.py: every rule must reject the mistake it is there for."""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402

LOCK = check.load(check.ROOT / check.LOCK)
KNOWN = {**LOCK["tools"], **LOCK["requested"]}


def examples():
    return [(name, args) for _, name, args in check.calls(check.ROOT)]


def example(tool, **match):
    for name, args in examples():
        if name == tool and all(args.get(k) == v for k, v in match.items()):
            return copy.deepcopy(args)
    raise AssertionError(f"no example for {tool} {match}")


class Calls(unittest.TestCase):
    def reject(self, tool, args, reason):
        why = check.problem(KNOWN[tool], tool, args)
        self.assertIsNotNone(why, f"accepted: {reason}")

    def test_shipped_examples_are_valid(self):
        for name, args in examples():
            self.assertIsNone(check.problem(KNOWN[name], name, args), (name, args))

    def test_unknown_and_missing_parameters(self):
        for name, args in examples():
            self.reject(name, {**args, "not_a_parameter": 1}, "unknown parameter")
        self.reject("remember", {}, "content is required")
        self.reject("search_knowledge", {}, "query is required")

    def test_handoff_steps(self):
        for action, (required, _) in check.HANDOFF_FIELDS.items():
            args = example("project_handoff", action=action)
            for field in required:
                self.reject("project_handoff", {k: v for k, v in args.items() if k != field},
                            f"{action} without {field}")
        create = example("project_handoff", action="create")
        create.pop("to_agent")
        self.reject("project_handoff", create, "no receiver")
        create = example("project_handoff", action="create")
        self.reject("project_handoff",
                    {**create, "unverified_refs": create["verified_refs"]}, "overlapping evidence")
        done = example("project_handoff", action="complete")
        self.reject("project_handoff", {**done, "note": "x" * 1001}, "note too long")
        self.reject("project_handoff", {**done, "note": " "}, "blank note")
        self.reject("project_handoff", {**done, "expected_version": 0}, "version 0")
        self.reject("project_handoff", {**done, "idempotency_key": "k"}, "key on complete")
        ack = example("project_handoff", action="ack")
        self.reject("project_handoff", {**ack, "summary": "done"}, "ack is not a result")
        self.reject("project_handoff", {**ack, "action": "accept"}, "unknown action")

    def test_state_and_todo(self):
        slot = next(a for n, a in examples() if n == "update_state" and "project" in a)
        slot.pop("expected_version")
        self.reject("update_state", slot, "slot without version")
        self.reject("todo", {"action": "create", "title": "x"}, "no client_mutation_id")
        self.reject("todo", {"action": "list"}, "no time zone")

    def test_saved_workflows(self):
        recall, save = "recall_cloud_skill", "save_cloud_skill"
        self.reject(recall, {}, "no selector")
        self.reject(recall, {"list": "all"}, "unknown list")
        self.reject(recall, {"list": "active", "query": "x"}, "mixed selectors")
        self.reject(recall, {"list": "active", "status": "active"}, "unknown field")
        self.reject(recall, {"query": "x", "limit": 6}, "limit too high")
        saved = example(save, name="Weekly report")
        self.reject(save, {**saved, "steps": []}, "no steps")
        self.reject(save, {**saved, "steps": ["x"] * 51}, "too many steps")
        archive = example(save, action="archive")
        self.reject(save, {**archive, "name": "x"}, "archive with other fields")
        for field in ("skill_id", "expected_version", "idempotency_key"):
            self.reject(save, {k: v for k, v in archive.items() if k != field}, f"no {field}")

    def test_knowledge_search(self):
        self.reject("search_knowledge", {"query": "x" * 501}, "query too long")
        self.reject("search_knowledge", {"query": "x", "limit": 11}, "limit too high")
        self.reject("search_knowledge", {"query": "x", "knowledge_base_name": "HR"}, "base by name")


class Repository(unittest.TestCase):
    """Change one thing in a copy of the plugin and expect a failure."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name in ("skills", "examples", "tests/contract"):
            shutil.copytree(check.ROOT / name, self.root / name)
        shutil.copy(check.ROOT / ".mcp.json", self.root)

    def edit(self, path, old, new):
        file = self.root / path
        text = file.read_text(encoding="utf-8")
        self.assertIn(old, text)
        file.write_text(text.replace(old, new, 1), encoding="utf-8")

    def relock(self, change):
        lock = check.load(self.root / check.LOCK)
        lock.pop("digest")
        change(lock)
        lock["digest"] = check.digest(lock)
        (self.root / check.LOCK).write_text(json.dumps(lock), encoding="utf-8")

    def fails(self, pattern, **kwargs):
        with self.assertRaisesRegex(check.ContractError, pattern):
            check.check(self.root, **kwargs)

    def test_unchanged_copy_passes(self):
        check.check(self.root)

    def test_hand_edited_lock(self):
        self.edit(check.LOCK, '"memory:read"', '"memory:write"')
        self.fails("edited by hand")

    def test_scopes(self):
        self.edit(".mcp.json", " knowledge:read", "")
        self.fails("scopes")

    def test_extra_scope(self):
        self.edit(".mcp.json", "knowledge:read", "knowledge:read knowledge:write")
        self.fails("scopes")

    def test_tool_removed_from_service(self):
        self.relock(lambda lock: lock["tools"].pop("project_handoff"))
        self.fails("unknown tools")

    def test_wrong_hint(self):
        self.relock(lambda lock: lock["tools"]["remember"]["hints"].update(readOnlyHint=True))
        self.fails("remember")

    def test_missing_hint(self):
        self.relock(lambda lock: lock["tools"]["recall"]["hints"].update(destructiveHint=None))
        self.fails("true or false")

    def test_new_required_parameter(self):
        self.relock(lambda lock: lock["tools"]["update_state"]["input"].update(required=["scope"]))
        self.fails("input schema")

    def test_invented_tool_in_text(self):
        self.edit("skills/recall/SKILL.md", "`recall_context`", "`recall_everything`")
        self.fails("recall_everything")

    def test_example_with_wrong_tool(self):
        self.edit("skills/handoff/references/steps.md", '"tool":"project_handoff"', '"tool":"handoff_project"')
        self.fails("not a public tool")

    def test_missing_example(self):
        self.edit("skills/my-workflows/references/manage.md", '"list":"archived"', '"list":"active"')
        self.fails("missing example")

    def test_release_needs_every_tool(self):
        def withdraw(lock):
            lock["requested"]["search_knowledge"] = lock["tools"].pop("search_knowledge")
        self.relock(withdraw)
        check.check(self.root)
        self.fails("not releasable", release=True)

    def test_release_passes_once_offered(self):
        self.assertEqual(check.check(self.root, release=True)["pending"], [])


class Comparison(unittest.TestCase):
    def test_service_drift(self):
        for change, expected in (
            (lambda t: t.pop("recall"), "- recall"),
            (lambda t: t.update(extra=t["recall"]), r"\+ extra"),
            (lambda t: t["recall"].update(scopes=["memory:write"]), "~ recall.scopes"),
            (lambda t: t["recall"]["input"].update(required=["x"]), "~ recall.input"),
        ):
            tools = copy.deepcopy(LOCK["tools"])
            change(tools)
            with self.assertRaisesRegex(check.ContractError, expected):
                check.compare(LOCK["tools"], tools, "service")

    def test_partial_tool_list_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "page.json")
            path.write_text('{"tools": [], "nextCursor": "more"}', encoding="utf-8")
            with self.assertRaisesRegex(check.ContractError, "incomplete"):
                check.descriptors(path)

    def test_unreviewed_schema_keyword(self):
        with self.assertRaisesRegex(check.ContractError, "unreviewed"):
            check.shape({"type": "object", "patternProperties": {}})

    def test_lock_is_sanitized(self):
        allowed = {"source", "digest", "tools", "requested", "older_connection", "result_words"}
        self.assertEqual(set(LOCK), allowed)
        for tool in KNOWN.values():
            self.assertEqual(set(tool), {"input", "output", "scopes", "hints"})
            for part in ("input", "output"):
                self.assertEqual(check.shape(tool[part]), tool[part])


if __name__ == "__main__":
    unittest.main()
