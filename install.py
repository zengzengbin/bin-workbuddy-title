#!/usr/bin/env python3
"""Install bin-workbuddy-title into WorkBuddy desktop.

Copies hooks to ~/.workbuddy/hooks/bin-title/ and registers the
UserPromptSubmit hook in ~/.workbuddy/settings.json (backed up first
as settings.json.pre-bin-title). Safe to re-run.

Requirements: WorkBuddy desktop (Windows), Python 3.7+.
"""
import json
import os
import shutil
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(os.path.expanduser("~"), ".workbuddy", "hooks", "bin-title")
SETTINGS = os.path.join(os.path.expanduser("~"), ".workbuddy", "settings.json")
BACKUP = SETTINGS + ".pre-bin-title"
HOOK_COMMAND = "python " + os.path.join(TARGET, "title_hook.py").replace("\\", "/")


def main():
    os.makedirs(TARGET, exist_ok=True)
    for name in ("title_hook.py", "naming_rules.md"):
        shutil.copy2(os.path.join(BASE, name), os.path.join(TARGET, name))
        print(f"copied {name} -> {TARGET}")

    # A fresh WorkBuddy install may not have settings.json yet.
    if os.path.exists(SETTINGS):
        with open(SETTINGS, encoding="utf-8") as f:
            settings = json.load(f)
    else:
        os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
        settings = {}
        print(f"{SETTINGS} not found, creating it")

    hooks = settings.setdefault("hooks", {})
    entries = hooks.setdefault("UserPromptSubmit", [])
    if any(h.get("command") == HOOK_COMMAND
           for e in entries for h in e.get("hooks", [])):
        print("hook already registered, nothing to do")
        return

    if os.path.exists(SETTINGS) and not os.path.exists(BACKUP):
        shutil.copy2(SETTINGS, BACKUP)
        print(f"backed up settings -> {BACKUP}")

    entries.append({"hooks": [{"type": "command", "command": HOOK_COMMAND, "timeout": 10}]})

    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"registered UserPromptSubmit hook in {SETTINGS}")
    print("done. start a NEW WorkBuddy task to see it in action.")


if __name__ == "__main__":
    sys.exit(main())
