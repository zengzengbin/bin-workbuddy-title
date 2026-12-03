# bin-workbuddy-title

[English](README.md) | **简体中文**

让 WorkBuddy 桌面端的任务标题自动跟上你正在做的事。会话标题被自动命名为
`类别 emoji + 对象｜目标` 结构（如 `🧩 bin-title hook｜WorkBuddy 移植`），
再多会话也能一眼找到。

| Before | After |
|---|---|
| https://github.com/zengzengbin/bin-claude-title，我想适配给workbuddy，能… | 🧩 bin-title hook｜WorkBuddy 移植 |
| 帮我把这份季度数据做成对比图表 | 📈 季度数据｜对比图表 |

本工具是 [bin-claude-title](https://github.com/zengzengbin/bin-claude-title)
（Claude Code 桌面端移植版）在 **WorkBuddy 桌面端** 上的移植，命名规范与
克制策略（稳定主线、跟随用户语言）与原版一致。

## 致谢

本工具沿如下链条移植而来，命名规范、类别体系与整体设计均源自原作者 **oil**：

[oil-oil/oil-codex-title](https://github.com/oil-oil/oil-codex-title)（MIT, Codex 原版）
→ [zengzengbin/bin-claude-title](https://github.com/zengzengbin/bin-claude-title)（MIT, Claude Code 桌面端移植）
→ **bin-workbuddy-title**（本工具, WorkBuddy 桌面端移植）

## 实现方式

### 机制总览

```
用户提交消息
   │
   ▼
WorkBuddy 内核触发 UserPromptSubmit hook
   │  (stdin: session_id / prompt / cwd JSON)
   ▼
title_hook.py
   │  只读本会话记录 projects/*/<session_id>.jsonl，取 agent 最近一次设置的标题
   │  前 3 轮：标题还不合规 → 注入完整命名规则；已合规 → 不注入
   │  每 8 轮：安排一次复核，等到轻量轮次（≤20 字）再注入，最多再等 3 轮
   │         标题合规 → 简短复核（附当前标题）；不合规 → 完整规则
   │  其余轮次 → 静默退出（stdout 无输出）
   ▼
内核把规则包成 <system-reminder data-role="hook"> 追加到本轮 user 消息
   │  (API 请求级注入，不写入本地 transcript)
   ▼
主 agent 先完整处理用户请求，结束本轮前再按规则判断标题
   │  已合规 → 什么都不做
   │  需改名 → ToolSearch 加载 workbuddy_app_set_conversation_title
   │           → conversationId 留空（即当前会话）静默改名
   ▼
侧边栏标题更新为「emoji 对象｜目标」
```

### 与 Claude 原版的关键差异

| 差异点 | 原版（Claude Code 桌面） | 本版（WorkBuddy 桌面） |
|---|---|---|
| 读当前标题 | 扫描 `%LOCALAPPDATA%\Claude-Data` 会话文件 | 无公开标题存储，hook 从本会话记录（`~/.workbuddy/projects/*/<会话id>.jsonl`）读 agent 最近一次改名调用的标题 |
| 规则留存 | 注入内容留在对话历史里，后续几轮可只给一句提醒 | 注入内容不进对话记录，标题不合规时每次都给完整规则，合规后即停 |
| 改名工具 | `mcp__ccd_session_mgmt__set_session_title`（session_id="self"） | 内置 `workbuddy_app_set_conversation_title`（conversationId 留空） |
| 工具加载 | 已挂载 | 延迟加载，规则指示 agent 先 ToolSearch 再调用 |
| 子会话过滤 | 白名单排除 forked/spawned/btw | 不需要：UserPromptSubmit 仅用户真实提交时触发 |
| stdin 编码 | 默认 | 显式按 UTF-8 字节流解码，规避 Windows GBK 坏中文 |

### 不打扰主任务

命名只是顺带的事，不该抢走主 agent 的注意力，因此做了这些限制：

- **先做正事**：注入内容要求主 agent 先完整处理你的请求，结束本轮前再判断标题，且不在回复中提及。
- **合规即停**：前 3 轮里只要读到合规标题就不再注入；只有标题还不合规时才给完整规则。
- **复核挑空闲轮次**：每 8 轮的复核会等到轻量轮次（20 字以内的短消息，如「继续」）再注入，最多再等 3 轮。
- **复核只给一句话**：标题已合规时，复核只注入一句带当前标题的提醒，不重发完整规则。
- **已合规不动**：标题合规且主线没变就什么都不做；提交、推送、测试、临时排错都不算换主线。
- **只管真实提交**：UserPromptSubmit 只在用户真实提交时触发，子 agent 不会触发。

### 与 WorkBuddy 内置 AI 起名的关系

WorkBuddy 自带 SessionTitleService 会在首轮生成自然语言标题（如“讨论晚餐吃什么”）。
两套机制并存、互不冲突：agent 一旦调用改名工具即覆盖内置标题；
内置标题也让“问候式闲聊不改名”的场景仍有可读标题。

### 文件清单

- `hooks` 逻辑：`title_hook.py`（计数、读会话记录取当前标题、节流、输出注入 JSON）
- 命名规范：`naming_rules.md`（结构 / 20 个类别 emoji / 稳定性规则，注入给主 agent；想换 emoji 直接改此文件，重装后生效）
- 安装器：`install.py`（复制 + 注册 + 备份，幂等可重跑）

## 实现效果

**脚本模拟测试（2026-11-29，防分心改进后，模拟 stdin + 伪造会话记录）**

| 用例 | 结果 |
|---|---|
| 第 1 轮改名后：第 2~3 轮不再注入 | ✅ |
| 第 8 轮到期遇长消息延后，第 10 轮短消息「继续」时注入简短复核（带当前标题） | ✅ |
| 从未改名：第 1~3 轮注入完整规则，第 11 轮兜底注入完整规则 | ✅ |
| 标题缺空格（`💬学技能工作区｜…`）视为不合规，照常注入 | ✅ |
| 读取本机 3 份真实会话记录中的改名调用，标题解析正确 | ✅ |
| 空输入、`{}`、非法 JSON 容错不崩溃 | ✅ |

**端到端实测（2026-11-27，改进前版本，真实会话）**

| 会话类型 | 行为 | 结论 |
|---|---|---|
| 工具移植开发（正事） | 首轮注入后即设为「🧩 bin-title hook｜WorkBuddy 移植」 | ✅ 正常改名 |
| “学技能工作区用途”（正事，用户实测） | 第二轮改名成功 | ✅ 正常改名 |
| “晚餐吃什么”（问候式闲聊） | 保持内置标题“讨论晚餐吃什么”不动 | ✅ 按设计克制：仅问候/信息不足不改 |

成本：完整规则约 1.4KB 上下文，只在标题不合规时注入；合规后每 8 轮一次简短复核约 0.3KB；改名多一次工具调用；
无独立后台模型、无用量台账。

## 安装

要求：WorkBuddy 桌面端（Windows）、Python 3.7+。

```
python install.py
```

安装器把 `title_hook.py` / `naming_rules.md` 复制到
`~/.workbuddy/hooks/bin-title/`，并在 `~/.workbuddy/settings.json` 顶层
注册（备份为 `settings.json.pre-bin-title`，可安全重跑）：

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python <你的用户目录>/.workbuddy/hooks/bin-title/title_hook.py",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

新开一个 WorkBuddy 任务即可生效。

## 控制与卸载

- 暂停：`touch ~/.workbuddy/hooks/bin-title/paused`（删除恢复）
- 固定某会话标题：`touch ~/.workbuddy/hooks/bin-title/state/<会话id>.pinned`
- 完全卸载：删除 `~/.workbuddy/hooks/bin-title/`，并用
  `settings.json.pre-bin-title` 还原 settings.json（安装时若 settings.json
  不存在，安装器会新建它且不生成备份，卸载时删掉其中 `hooks.UserPromptSubmit`
  的 bin-title 项即可）

## 已知限制

- “当前标题”只认 agent 自己调用改名工具设置的标题；你在侧边栏手动改的名、
  内置 AI 起的名读不到，会被当作未命名。不想被改名就用 `.pinned` 固定。
- 会话记录路径与格式是 WorkBuddy 的内部实现，若升级后变动，hook 会退回到
  “视为未命名”，最坏情况是像改进前一样多注入几次规则。
- 问候式闲聊会话按设计不改名（保持内置 AI 标题）。
- 仅在 Windows + WorkBuddy 桌面端验证过；macOS / Linux 未测试。
- hook 依赖 `python` 命令在 WorkBuddy 进程 PATH 中（桌面版自带 Python 满足）。

## License

MIT。版权链条见 [LICENSE](LICENSE)。
