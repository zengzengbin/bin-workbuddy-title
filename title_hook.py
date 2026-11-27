#!/usr/bin/env python3
"""UserPromptSubmit hook — WorkBuddy port of bin-claude-title.

Periodically asks the main agent to review/update the task conversation
title via the built-in workbuddy_app_set_conversation_title tool
(conversationId left empty = current conversation).

Differences vs the Claude original:
- The current title cannot be read from disk (no public session store),
  so rules are injected for the first 3 turns, then every 8th turn;
  the agent infers the current title from its own context.
- No forked/spawned session whitelist: WorkBuddy's UserPromptSubmit only
  fires on real user submissions (subagents never trigger it).

Controls:
- Pause:  create ~/.workbuddy/hooks/bin-title/paused  (delete to resume)
- Pin:    create ~/.workbuddy/hooks/bin-title/state/<session-id>.pinned
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "state")

SHORT = (
    "[话题自动命名 · 静默任务] 当前标题以你此前在本会话中调用 "
    "workbuddy_app_set_conversation_title 设置的结果为准(上下文中找不到则视为未命名)。"
    "仅当用户已明确转向新主线、或标题与主线明显不符时，"
    "才按原格式「emoji 对象｜目标」再改一次(conversationId 留空)；"
    "否则什么都不做。不要向用户提及此任务。"
)


def read_stdin_json():
    # Read raw bytes and decode as UTF-8: Windows default stdin codec (GBK)
    # would mangle the CJK prompt text WorkBuddy sends.
    try:
        raw = sys.stdin.buffer.read()
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return None


def main():
    data = read_stdin_json()
    if not isinstance(data, dict):
        return
    sid = data.get("session_id")
    if not sid:
        return

    if os.path.exists(os.path.join(BASE, "paused")) or os.path.exists(
        os.path.join(STATE, sid + ".pinned")
    ):
        return

    os.makedirs(STATE, exist_ok=True)
    sp = os.path.join(STATE, sid + ".json")
    try:
        with open(sp, encoding="utf-8") as f:
            n = json.load(f).get("n", 0)
    except Exception:
        n = 0
    n += 1
    with open(sp, "w", encoding="utf-8") as f:
        json.dump({"n": n}, f)

    # Fire: first 3 turns (full rules), then every 8th turn (short rules).
    if n <= 3:
        with open(os.path.join(BASE, "naming_rules.md"), encoding="utf-8") as f:
            rules = f.read()
    elif n % 8 == 0:
        rules = SHORT
    else:
        return

    out = {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": rules,
        }
    }
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(out, ensure_ascii=False))


main()
