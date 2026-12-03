# bin-workbuddy-title

**English** | [简体中文](README.zh-CN.md)

Keep your **WorkBuddy desktop** task titles in step with what you are actually doing. Conversations are auto-named as `category emoji + subject｜goal`, so they stay easy to find no matter how many you have.

| Before | After |
| --- | --- |
| https://github.com/zengzengbin/bin-claude-title, I'd like to adapt it for WorkBuddy, can… | 🧩 bin-title hook｜WorkBuddy port |
| Turn this quarter's data into comparison charts for me | 📈 Quarterly data｜Charts |

This is a **WorkBuddy desktop** port of [bin-claude-title](https://github.com/zengzengbin/bin-claude-title) (itself a Claude Code desktop port). It keeps the same naming convention and the same restraint: a stable main thread, and titles in the user's language.

## Acknowledgements

This project was ported along the chain below. The naming convention, the category system and the overall design all come from the original author, **[oil](https://github.com/oil-oil)**:

[oil-oil/oil-codex-title](https://github.com/oil-oil/oil-codex-title) (MIT, the Codex original)
→ [zengzengbin/bin-claude-title](https://github.com/zengzengbin/bin-claude-title) (MIT, Claude Code desktop port)
→ **bin-workbuddy-title** (this project, WorkBuddy desktop port)

## How it works

### Overview

```
You submit a message
   │
   ▼
WorkBuddy triggers the UserPromptSubmit hook
   │  (stdin: JSON with session_id / prompt / cwd)
   ▼
title_hook.py
   │  Reads this session's transcript (projects/*/<session_id>.jsonl, read-only)
   │  to find the last title the agent set
   │  Turns 1-3: title not compliant → inject the full rules; compliant → inject nothing
   │  Every 8 turns: a review falls due, waits for a light turn (20 characters
   │         or fewer), forced after 3 more turns at most
   │         compliant → short review with the current title; otherwise → full rules
   │  All other turns → exit silently (no stdout)
   ▼
WorkBuddy wraps the rules in <system-reminder data-role="hook"> and appends them
to this turn's user message
   │  (added to the API request only, not written to the local transcript)
   ▼
The main agent finishes your request first, then checks the title before ending the turn
   │  Already compliant → does nothing
   │  Needs a rename → loads workbuddy_app_set_conversation_title via ToolSearch
   │                   → renames silently, conversationId left empty (= current one)
   ▼
The sidebar title becomes "emoji subject｜goal"
```

### Key differences from the Claude version

| Aspect | Claude Code desktop version | This version (WorkBuddy desktop) |
| --- | --- | --- |
| Reading the current title | Scans the session files under `%LOCALAPPDATA%\Claude-Data` | There is no public title store, so the hook reads the agent's last rename call from this session's transcript (`~/.workbuddy/projects/*/<session-id>.jsonl`) |
| Keeping the rules | Injected text stays in the conversation history, so later turns only need a one-line reminder | Injected text is not kept in the transcript, so the full rules are sent whenever the title is not compliant, and stop once it is |
| Rename tool | `mcp__ccd_session_mgmt__set_session_title` (session_id="self") | Built-in `workbuddy_app_set_conversation_title` (conversationId left empty) |
| Loading the tool | Already mounted | Loaded on demand: the rules tell the agent to use ToolSearch first |
| Filtering sub-sessions | Whitelist that excludes forked/spawned/btw sessions | Not needed: UserPromptSubmit fires only on real user submissions |
| stdin encoding | Default | Decoded explicitly as UTF-8 bytes, so Windows GBK does not garble Chinese text |

### Staying out of your way

Naming is a side task, so it is kept from pulling the main agent off your request:

- **Your request first**: the injected text tells the agent to finish your request completely and only then, before ending the turn, consider the title, without mentioning it to you.
- **Stops once compliant**: during the first 3 turns, nothing more is injected as soon as a compliant title is found. The full rules are sent only while the title is not compliant.
- **Reviews wait for a quiet turn**: the 8-turn review waits for a light turn (a prompt of 20 characters or fewer, such as "continue"), forced after 3 more turns at most.
- **Reviews are short**: when the title already complies, a review is just a brief reminder with the current title, not the full rules again.
- **Compliant titles are left alone**: nothing happens while the title complies and the main thread is unchanged; commits, pushes, tests and quick debugging do not count as a new thread.
- **Real submissions only**: UserPromptSubmit fires only when you submit a message; subagents never trigger it.

### Working alongside WorkBuddy's built-in naming

WorkBuddy's own SessionTitleService creates a plain-language title on the first turn (for example "Discussing what to have for dinner"). The two coexist without conflict: once the agent calls the rename tool, its title replaces the built-in one. The built-in title also means that small-talk conversations, which this tool does not rename, still have a readable title.

### Files

- `title_hook.py`: the hook logic (counts turns, reads the current title from the transcript, limits how often it fires, outputs the injection JSON)
- `naming_rules.md`: the naming convention injected into the main agent (structure, 20 category emoji, stability rules). To use your own emoji, edit this file and reinstall.
- `install.py`: the installer (copies, registers and backs up; safe to re-run)

## Test results

**Script simulation (2026-11-29, after the changes that keep the agent from being distracted; simulated stdin and made-up transcripts)**

| Case | Result |
| --- | --- |
| Renamed on turn 1: nothing more is injected on turns 2-3 | ✅ |
| Review due on turn 8 is postponed by long messages; the short message "continue" on turn 10 gets the short review with the current title | ✅ |
| Never renamed: full rules on turns 1-3, and again on turn 11 as a fallback | ✅ |
| A title missing the space (`💬学技能工作区｜…`) counts as non-compliant and is injected as usual | ✅ |
| Rename calls in 3 real local transcripts are read and the titles parsed correctly | ✅ |
| Empty input, `{}` and invalid JSON do not crash it | ✅ |

**End-to-end test (2026-11-27, version before those changes, real conversations)**

| Conversation type | Behavior | Verdict |
| --- | --- | --- |
| Porting this tool (real work) | Renamed right after the first-turn injection to "🧩 bin-title hook｜WorkBuddy 移植" | ✅ Renamed as expected |
| "What the skill-learning workspace is for" (real work, tested by the user) | Renamed on the second turn | ✅ Renamed as expected |
| "What to have for dinner" (small talk) | Kept the built-in title "讨论晚餐吃什么" ("Discussing what to have for dinner") | ✅ Restrained by design: greetings or too little information means no rename |

Cost: the full rules take about 1.4 KB of context and are injected only while the title is not compliant. Once it is, there is one short review of about 0.3 KB every 8 turns. A rename adds one extra tool call. There is no separate background model and no usage ledger.

## Install

Requirements: WorkBuddy desktop (Windows), Python 3.7+.

```powershell
git clone https://github.com/zengzengbin/bin-workbuddy-title
cd bin-workbuddy-title
python install.py
```

The installer copies `title_hook.py` and `naming_rules.md` to `~/.workbuddy/hooks/bin-title/` and registers the hook at the top level of `~/.workbuddy/settings.json` (backed up as `settings.json.pre-bin-title`; safe to re-run):

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python <your home directory>/.workbuddy/hooks/bin-title/title_hook.py",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

Start a new WorkBuddy task to try it.

## Controls and uninstall

- Pause: create the file `~/.workbuddy/hooks/bin-title/paused`; delete it to resume.
- Pin a conversation's title: create `~/.workbuddy/hooks/bin-title/state/<session-id>.pinned`.
- Uninstall: delete `~/.workbuddy/hooks/bin-title/` and restore settings.json from `settings.json.pre-bin-title`. If settings.json did not exist when you installed, the installer created it without a backup; in that case just remove the bin-title entry under `hooks.UserPromptSubmit`.

## Known limitations

- The "current title" is only what the agent set through the rename tool. Titles you typed in the sidebar, and titles from the built-in naming, cannot be read and count as unnamed. To keep a title from being changed, pin it with `.pinned`.
- The transcript's path and format are internal to WorkBuddy. If an update changes them, the hook falls back to treating the conversation as unnamed; at worst the rules are injected a few more times.
- Small-talk conversations are not renamed, by design (the built-in title stays).
- Verified only on Windows with WorkBuddy desktop; macOS and Linux are untested.
- The hook needs the `python` command on the WorkBuddy process PATH (the Python bundled with the desktop app covers this).

## License

[MIT](LICENSE). See that file for the chain of copyright holders.
