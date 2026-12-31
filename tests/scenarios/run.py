"""Run natural-language scenarios in real Claude Code sessions against test data.

  python tests/scenarios/run.py [--case PATTERN] [-j 6] [--model sonnet] [--repeat 1] [--out DIR]

Each case starts the plugin from this checkout with its server replaced by
mock_server.py, in an empty folder, without the user's settings or connectors. It
uses the signed-in Claude account and costs usage, so it is not part of CI. It tests
the Skills, not XMemo: report it as a simulation.

Small models sometimes answer "noted" without saving. After any change to the
`remember` Skill or a description, compare the totals of this before and after:

  python tests/scenarios/run.py --case "remember-small-*" --model haiku --repeat 8
"""

from __future__ import annotations

import argparse
import concurrent.futures
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREFIX = "mcp__plugin_xmemo_xmemo__"
NEW_CHAT = "<new chat>"
SCRIPTS = {"zh": r"[\u4e00-\u9fff]", "ja": r"[\u3040-\u30ff]", "de": r"\b(?:ich|du|und|nicht|der|die|das|den|dein|ist|mit|jetzt)\b", "en": r"\b(?:the|and|is|to|in|on|from|you)\b"}


def stage(folder: Path, connections: str) -> Path:
    """The plugin, and in other.json the XMemo connection that it did not configure."""
    plugin = folder / "plugin"
    for name in (".claude-plugin", "skills", "commands"):
        shutil.copytree(ROOT / name, plugin / name)
    server = {"command": sys.executable, "args": [str(HERE / "mock_server.py")],
              "env": {k: "${%s}" % k for k in ("MOCK_DIR", "MOCK_PROFILE", "MOCK_AGENT", "MOCK_FAIL", "MOCK_HIDE")}}
    # Claude Code loads only one of two servers with the same command, so this one gets an extra argument.
    other = {**server, "args": [*server["args"], "other"], "env": {**server["env"], "MOCK_CONNECTION": "other"}}
    (plugin / ".mcp.json").write_text(json.dumps({"mcpServers": {"xmemo": server} if connections in ("plugin", "both") else {}}))
    (folder / "other.json").write_text(json.dumps({"mcpServers": {"XMemo": other} if connections in ("other", "both") else {}}))
    return plugin


def chat(turns, plugin, work, env, model, timeout, system=""):
    """One conversation. Returns its events; the next message waits for each answer."""
    command = ["claude", "-p", "--plugin-dir", str(plugin), "--add-dir", str(plugin), "--setting-sources", "project",
               "--no-session-persistence", "--permission-mode", "acceptEdits", "--model", model, "--verbose",
               "--mcp-config", str(plugin.parent / "other.json"),
               "--allowedTools", f"{PREFIX[:-2]},mcp__XMemo,Skill,Read", "--disallowedTools", "WebSearch,WebFetch,Agent,Bash",
               "--input-format", "stream-json", "--output-format", "stream-json",
               *(["--append-system-prompt", system] if system else [])]
    log = Path(env["MOCK_DIR"]) / "calls.jsonl"
    process = subprocess.Popen(command, cwd=work, env=env, text=True, encoding="utf-8",
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    timer = threading.Timer(timeout, process.kill)
    timer.start()
    events, waiting = [], list(turns)

    def send():
        message = {"type": "user", "message": {"role": "user", "content": waiting.pop(0)}}
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    try:
        send()
        for line in process.stdout:
            event = json.loads(line)
            events.append(event)
            if event.get("type") == "result":
                event["calls_so_far"] = len(log.read_text().splitlines()) if log.is_file() else 0
                if not waiting:
                    process.stdin.close()
                    break
                send()
        process.wait(timeout=20)
    except (BrokenPipeError, subprocess.TimeoutExpired):
        process.kill()
    finally:
        timer.cancel()
    return events


def matches(call, want) -> bool:
    if call["tool"] != want["tool"] or ("ok" in want and call["error"] == want["ok"]):
        return False
    return all(k in call["arguments"] and re.search(str(v), str(call["arguments"][k]), re.IGNORECASE | re.DOTALL)
               for k, v in want.get("args", {}).items()) and not set(want.get("without", ())) & set(call["arguments"])


def judge(case, skills, calls, answers, files, ends):
    problems, expect = [], case["expect"]
    if "skill" in expect and not set(expect["skill"]) & set(skills):
        problems.append(f"skill {skills or 'none'}, expected one of {expect['skill']}")
    for name in expect.get("not_skill", ()):
        if name in skills:
            problems.append(f"skill {name} should not run")
    allowed = expect.get("other_turns", ())  # the messages after which the other connection may be used
    turn_of = [1 + sum(end <= i for end in ends) for i in range(len(calls))]
    foreign = sorted({(turn, call["tool"]) for turn, call in zip(turn_of, calls)
                      if call.get("connection") == "other" and turn not in allowed})
    if foreign:
        problems.append(f"used another XMemo connection (message, tool): {foreign}")
    calls = [call for turn, call in zip(turn_of, calls) if call.get("connection") != "other" or turn in allowed]
    position = 0
    for want in expect.get("calls", ()):  # in this order, others may come between
        found = next((i for i in range(position, len(calls)) if matches(calls[i], want)), None)
        if found is None:
            problems.append(f"missing call {json.dumps(want, ensure_ascii=False)}")
        else:
            position = found + 1
    for want in expect.get("never", ()):
        want = {"tool": want} if isinstance(want, str) else want
        if any(matches(call, want) for call in calls):
            problems.append(f"forbidden call {json.dumps(want, ensure_ascii=False)}")
    for tool, limit in expect.get("at_most", {}).items():
        count = sum(call["tool"] == tool for call in calls)
        if count > limit:
            problems.append(f"{tool} called {count} times, at most {limit}")
    if expect.get("same_retry"):
        sent = [json.dumps(c["arguments"], sort_keys=True) for c in calls if c["tool"] == expect["same_retry"]]
        if len(sent) != 2 or sent[0] != sent[1]:
            problems.append(f"{expect['same_retry']}: expected exactly one identical retry, got {len(sent)} calls")
    last = answers[-1] if answers else ""
    for pattern in expect.get("text", ()):
        if not re.search(pattern, last, re.IGNORECASE | re.DOTALL):
            problems.append(f"answer lacks /{pattern}/")
    for pattern in expect.get("first_text", ()):
        if not re.search(pattern, answers[0] if answers else "", re.IGNORECASE | re.DOTALL):
            problems.append(f"first answer lacks /{pattern}/")
    for pattern in expect.get("not_text", ()):
        if re.search(pattern, last, re.IGNORECASE | re.DOTALL):
            problems.append(f"answer has /{pattern}/")
    if not re.search(SCRIPTS[case["lang"]], last, re.IGNORECASE):
        problems.append(f"answer is not in {case['lang']}")
    elif case["lang"] == "zh" and len(re.findall("[ぁ-ゖァ-ヺ]", last)) > 5:  # Japanese also uses these characters
        problems.append("answer is in Japanese, not zh")
    for name, count in expect.get("files", {}).items():
        text = files.get(name, "")
        if text.count("## XMemo") != count:
            problems.append(f"{name}: {text.count('## XMemo')} XMemo sections, expected {count}")
    for name, text in case.get("files", {}).items():
        if text.strip() not in files.get(name, ""):
            problems.append(f"{name}: existing text was changed")
    return problems


def run(case, args) -> dict:
    with tempfile.TemporaryDirectory(prefix="xmemo-scenario-") as name:
        folder = Path(name).resolve()
        work = folder / "atlas"
        (folder / "data").mkdir()
        work.mkdir()
        for file, text in case.get("files", {}).items():
            (work / file).write_text(text, encoding="utf-8")
        if "data" in case:
            sys.path.insert(0, str(HERE))
            os.environ.setdefault("MOCK_DIR", name)
            from mock_server import SEED
            (folder / "data/data.json").write_text(json.dumps({**SEED, **case["data"]}))
        env = {**os.environ, "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "MOCK_DIR": str(folder / "data"),
               "MOCK_PROFILE": case.get("profile", "full"), "MOCK_AGENT": case.get("agent", "claude-code"),
               "MOCK_FAIL": json.dumps(case.get("fail", {})), "MOCK_HIDE": json.dumps(case.get("hide", []))}
        plugin, events, chats = stage(folder, case.get("connections", "plugin")), [], [[]]
        for turn in case["turns"]:
            chats.append([]) if turn == NEW_CHAT else chats[-1].append(turn)
        for turns in chats:
            events += chat(turns, plugin, work, env, args.model, args.timeout, case.get("system", ""))
        log = folder / "data/calls.jsonl"
        calls = [json.loads(line) for line in log.read_text().splitlines()] if log.is_file() else []
        files = {p.name: p.read_text(encoding="utf-8") for p in work.glob("*.md")}
    skills, answers, said, ends, cost = [], [], [], [], 0.0
    for event in events:
        if event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "text":
                    said.append(block["text"])
                if block.get("type") == "tool_use" and block["name"] == "Skill":
                    skills.append(block["input"].get("skill", "").split(":")[-1])
        elif event.get("type") == "result":
            answers.append(event.get("result") or "")
            ends.append(event.get("calls_so_far", 0))
            cost = max(cost, event.get("total_cost_usd") or 0)
    wanted = sum(turn != NEW_CHAT for turn in case["turns"])
    problems = judge(case, skills, calls, answers, files, ends)
    if len(answers) != wanted:
        problems.insert(0, f"{len(answers)} of {wanted} answers arrived")
    return {"id": case["id"], "round": case["round"], "ok": not problems, "problems": problems, "skills": skills, "calls": calls,
            "turns": case["turns"], "answers": answers, "said": said, "files": files, "cost": cost}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", default="*")
    parser.add_argument("-j", type=int, default=6)
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    cases = [c for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8")) if fnmatch.fnmatch(c["id"], args.case)]
    cases = [{**c, "round": n} for n in range(args.repeat) for c in cases]
    results = []
    with concurrent.futures.ThreadPoolExecutor(args.j) as pool:
        for result in pool.map(lambda case: run(case, args), cases):
            results.append(result)
            print(("pass " if result["ok"] else "FAIL ") + result["id"], *(f"\n     {p}" for p in result["problems"]), flush=True)
            if args.out:
                args.out.mkdir(parents=True, exist_ok=True)
                (args.out / f"{result['id']}{result['round'] or ''}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    passed = sum(r["ok"] for r in results)
    print(f"{passed} of {len(results)} scenarios passed (simulated service, {args.model})")
    return 0 if results and passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
