#!/usr/bin/env python3
"""UserPromptSubmit hook — WorkBuddy port of bin-claude-title.

Periodically asks the main agent to review/update the task conversation
title via the built-in workbuddy_app_set_conversation_title tool
(conversationId left empty = current conversation).

Differences vs the Claude original:
- WorkBuddy has no public title store, so the current title is taken from
  the agent's own last workbuddy_app_set_conversation_title call in the
  local transcript (~/.workbuddy/projects/*/<session-id>.jsonl).
- Injected text is not kept in the transcript, so later turns cannot rely
  on rules injected earlier: the full rules are sent whenever the title is
  not yet in shape, and stop as soon as it is.
- No forked/spawned session whitelist: WorkBuddy's UserPromptSubmit only
  fires on real user submissions (subagents never trigger it).

Controls:
- Pause:  create ~/.workbuddy/hooks/bin-title/paused  (delete to resume)
- Pin:    create ~/.workbuddy/hooks/bin-title/state/<session-id>.pinned
"""
import glob
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "state")
PROJECTS = os.path.join(os.path.expanduser("~"), ".workbuddy", "projects")
TOOL = "workbuddy_app_set_conversation_title"
EARLY = 3                   # naming window: first N turns
EVERY = 8                   # periodic review interval (turns)
GRACE = 3                   # wait at most this many turns for a light turn
LIGHT = 20                  # a prompt this short (chars) counts as a light turn
# "emoji subject｜goal": emoji run, one space, exactly one full-width bar with no spaces around it
TITLE_RE = re.compile(r"^[^\s\w｜]+ [^\s｜][^｜]*(?<!\s)｜(?!\s)[^｜]+$")

UNKNOWN = ("未从本会话记录中找到你设置过的标题，视为未命名"
           "（新任务的初始标题通常是用户第一句话的截断，默认视为不合规）")

SHORT = (
    "[话题自动命名 · 静默任务] 先完整处理本轮用户请求，全部完成后再做这件事：当前标题：{title}。"
    "仅当用户已明确转向新主线、或标题与主线明显不符时，才按原格式「emoji 对象｜目标」（总长≤20，纯英文≤36）"
    "用 " + TOOL + "（conversationId 留空）改一次；否则什么都不做。不要向用户提及此任务。"
)


def read_stdin_json():
    # Read raw bytes and decode as UTF-8: Windows default stdin codec (GBK)
    # would mangle the CJK prompt text WorkBuddy sends.
    try:
        raw = sys.stdin.buffer.read()
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return None


def last_title(data, sid):
    """Title from the agent's most recent rename call in this session's transcript."""
    path = data.get("transcript_path")
    if not path or not os.path.isfile(path):
        hits = glob.glob(os.path.join(PROJECTS, "*", sid + ".jsonl"))
        path = hits[0] if hits else None
    if not path:
        return ""
    title = ""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if TOOL not in line or '"function_call"' not in line:
                    continue
                try:
                    d = json.loads(line)
                    args = d.get("arguments") or {}
                    if isinstance(args, str):
                        args = json.loads(args)
                except Exception:
                    continue
                if d.get("type") != "function_call" or not isinstance(args, dict) \
                        or args.get("toolName") != TOOL:
                    continue
                t = (args.get("params") or {}).get("title")
                if isinstance(t, str) and t.strip():
                    title = t.strip()
    except OSError:
        return ""
    return title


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
            st = json.load(f)
    except Exception:
        st = {}
    n = st.get("n", 0) + 1
    title = last_title(data, sid)
    formatted = bool(TITLE_RE.match(title))
    light = len((data.get("prompt") or "").strip()) <= LIGHT

    kind = None
    if n <= EARLY:
        # naming window: full rules only while the title is not yet in shape
        if not formatted:
            kind = "full"
    else:
        if n % EVERY == 0 and st.get("due") is None:
            st["due"] = n
        due = st.get("due")
        # periodic review waits for a light turn (e.g. "继续"), forced after GRACE turns
        if due is not None and (light or n - due >= GRACE):
            kind = "review" if formatted else "full"
            st["due"] = None

    st["n"] = n
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(st, f)
    if not kind:
        return

    if kind == "full":
        with open(os.path.join(BASE, "naming_rules.md"), encoding="utf-8") as f:
            rules = f.read().replace("{title}", title or UNKNOWN)
    else:
        rules = SHORT.replace("{title}", title)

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
