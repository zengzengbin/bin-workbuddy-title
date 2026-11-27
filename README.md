# bin-workbuddy-title

让 WorkBuddy 桌面端的任务标题自动跟上你正在做的事。会话标题被自动命名为
`类别 emoji + 对象｜目标` 结构（如 `🧩 bin-title hook｜WorkBuddy 移植`），
再多会话也能一眼找到。

| Before | After |
|---|---|
| https://github.com/zengzengbin/bin-claude-title，我想适配给workbuddy，能… | 🧩 bin-title hook｜WorkBuddy 移植 |
| 帮我把这份季度数据做成对比图表 | 📊 季度数据｜对比图表 |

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
   │  按 session 计数：前 3 轮 → 注入完整命名规则
   │               每 8 轮 → 注入简短复核规则
   │  其余轮次 → 静默退出（stdout 无输出）
   ▼
内核把规则包成 <system-reminder data-role="hook"> 追加到本轮 user 消息
   │  (API 请求级注入，不写入本地 transcript)
   ▼
主 agent 边回复用户、边按规则判断标题
   │  已合规 → 什么都不做
   │  需改名 → ToolSearch 加载 workbuddy_app_set_conversation_title
   │           → conversationId 留空（即当前会话）静默改名
   ▼
侧边栏标题更新为「emoji 对象｜目标」
```

### 与 Claude 原版的关键差异

| 差异点 | 原版（Claude Code 桌面） | 本版（WorkBuddy 桌面） |
|---|---|---|
| 读当前标题 | 扫描 `%LOCALAPPDATA%\Claude-Data` 会话文件 | 无公开数据目录，由 agent 从自身上下文回顾已设标题 |
| 改名工具 | `mcp__ccd_session_mgmt__set_session_title`（session_id="self"） | 内置 `workbuddy_app_set_conversation_title`（conversationId 留空） |
| 工具加载 | 已挂载 | 延迟加载，规则指示 agent 先 ToolSearch 再调用 |
| 子会话过滤 | 白名单排除 forked/spawned/btw | 不需要：UserPromptSubmit 仅用户真实提交时触发 |
| stdin 编码 | 默认 | 显式按 UTF-8 字节流解码，规避 Windows GBK 坏中文 |

### 与 WorkBuddy 内置 AI 起名的关系

WorkBuddy 自带 SessionTitleService 会在首轮生成自然语言标题（如“讨论晚餐吃什么”）。
两套机制并存、互不冲突：agent 一旦调用改名工具即覆盖内置标题；
内置标题也让“问候式闲聊不改名”的场景仍有可读标题。

### 文件清单

- `hooks` 逻辑：`title_hook.py`（计数、节流、输出注入 JSON）
- 命名规范：`naming_rules.md`（结构 / 类别 / 稳定性规则，注入给主 agent）
- 安装器：`install.py`（复制 + 注册 + 备份，幂等可重跑）

## 实现效果

2026-11-27 在 WorkBuddy 桌面端（Windows）实测：

**脚本单元测试（模拟 stdin 全链路）**

| 用例 | 结果 |
|---|---|
| n=1/2/3 注入完整规则（UTF-8 无乱码） | ✅ |
| n=4~7 静默跳过，n=8 注入简短复核规则 | ✅ |
| `paused` 文件 / `state/<sid>.pinned` 拦截 | ✅ |
| 非法 JSON、空对象输入容错不崩溃 | ✅ |
| settings.json 注册后 JSON 校验合法 | ✅ |

**端到端实测（真实会话）**

| 会话类型 | 行为 | 结论 |
|---|---|---|
| 工具移植开发（正事） | 首轮注入后即设为「🧩 bin-title hook｜WorkBuddy 移植」 | ✅ 正常改名 |
| “学技能工作区用途”（正事，用户实测） | 第二轮改名成功 | ✅ 正常改名 |
| “晚餐吃什么”（问候式闲聊） | 保持内置标题“讨论晚餐吃什么”不动 | ✅ 按设计克制：仅问候/信息不足不改 |

成本：每次注入约 2KB 上下文（前 3 轮 + 每 8 轮），改名多一次工具调用；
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

- “当前标题”由 agent 从上下文回顾，上下文压缩后可能短暂失忆；
  每 8 轮的复核注入会重新对齐格式。
- 问候式闲聊会话按设计不改名（保持内置 AI 标题）。
- 仅在 Windows + WorkBuddy 桌面端验证过；macOS / Linux 未测试。
- hook 依赖 `python` 命令在 WorkBuddy 进程 PATH 中（桌面版自带 Python 满足）。

## License

MIT。版权链条见 [LICENSE](LICENSE)。
