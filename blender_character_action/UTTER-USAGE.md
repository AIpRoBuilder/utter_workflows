# Utter 调研简报：本机安装、一句话运行与对话演进

本说明对应 **Utter**（不是之前的 FlowX 工作区）。安装与使用日期：2026-12-21。
全程没有配置、索取或发送任何模型密钥/服务商密钥；这个工作流本身不调用任何模型或外部网络。

> 2026-12-22 新增「网站内容介绍 PDF」工作流 `website_intro_pdf`，见 [WEBSITE-INTRO-PDF-USAGE.md](WEBSITE-INTRO-PDF-USAGE.md)。
>
> 2026-12-29 更新「Blender 白模动作库」工作流 `blender_character_action` v16（v15 重力/舒适度修订），见 [BLENDER-CHARACTER-ACTION-USAGE.md](BLENDER-CHARACTER-ACTION-USAGE.md)。ActionInterpreter 现强制要求 `comfort`（支撑点/重心/说明）并加入非躺姿躯干、颈部、root、骨盆的极端值 guard；prompt 要求优先使用 73 个安全库姿势、避免极端 override。ActionPlan/CharacterResult 传播 comfort。已用 P003 安全坐姿重做「坐在地上双手向后撑着身子…」；仍固定白模、20 个日常动作、73 个安全姿势、每 2 秒截图，最终只交付白模 MP4 + PNG；无 AI/Provider key。
>
> 2026-12-27 更新：源码已升级到上游最新提交 `d1149eb`（版本号仍为 1.0.2），`ag-ui-workflow` 升级为 v0.3.0，Agent Skill 也同步到同一提交并包含反馈演进循环（feedback evolution）；42 个节点测试、完整运行和 ScopeGate 暂停再次验证通过。当前英文说明见 [RESEARCH-BRIEF-USAGE.md](RESEARCH-BRIEF-USAGE.md)。本文关于旧依赖 v0.2.0 的安装记录仅保留为历史。

## 当前状态

| 项目 | 位置/值 |
| --- | --- |
| Utter | `utter-src/`，editable 安装，版本 1.0.2（2026-12-27 升级到提交 `d1149eb`） |
| 虚拟环境 | `utter-src/.venv/bin/python`（Python 3.10.4） |
| DSH 接入 | Skill：`.dsh/skills/utter-workflows/`（已同步上游 `d1149eb` 的完整 Skill + JSON-lines 脚本，含 trace/feedback/attribution/evaluation/improvement 操作）+ 只读查看器插件 `dsh-utter-plugin` 0.1.0（已启用） |
| Utter 工作区 | `utter-workspaces/` |
| 工作流 | `research_brief`，显示名「调研简报」，当前 **version 3** |
| 节点版本 | ResearchRequest 1、ScopeGate 2、SourceCollection 1、CrossCheck 1、BriefComposer 2、BriefResult 3 |
| 服务绑定 | `127.0.0.1:8765`，仅本机回环（已从默认 `0.0.0.0` 改掉） |
| 完整性校验 | `verify_workflow`: `ok: true`，无外部修改 |
| 节点测试 | 42 个 pytest 全部通过 |
| 手册与源码 | [Utter 手册](https://www.myutter.com/manual.zh-CN.html#install) · [GitHub](https://github.com/AIpRoBuilder/Utter) |

演示时服务地址为 `http://127.0.0.1:8765`，会话为 `utter-research-demo-v3`；演示结束后服务已停止。
下一次一句话调用时会按需重新启动，不需要常驻端口。

示例产物：

- [最终版调研简报](outputs/utter-demo/research-brief-v3.md)
- [本次使用的来源台账](outputs/utter-demo/research-brief-v3-sources.json)
- [Utter 最终结果（含 readiness、引用检查、哈希）](outputs/utter-demo/research-brief-v3-result.json)
- [演示记录：清晰请求自动运行 + 模糊请求暂停](outputs/utter-demo/demo-transcript.md)

## 以后怎么一句话运行

把主题、受众和关注点一句话说清楚，我（宿主 Agent）会按这个 Skill 自动完成启动、交互、搜集来源、核对和输出：

> 用「调研简报」工作流调研：企业引入 AI 编程助手对开发者生产力的影响；深度标准；受众为研发管理者；关注点：实测证据、开发者信任与组织落地条件。

我会先把这句话规范成工作流输入（`主题：……；深度：standard；受众：……；关注点：……`），再启动它。
底层依次是 `ResearchRequest →（按需 ScopeGate）→ SourceCollection → CrossCheck → BriefComposer → BriefResult`。

- 如果请求里**同时给了受众和关注点**，或信息已经足够明确，`ScopeGate` 会自动通过，不会停下。
- 如果只说「调研 AI 编程助手」这类**方向不清**的请求，`ScopeGate` 会返回 `input_required`，给出候选方向；同一会话里回复：
  - `B` / `2`（选择候选），或
  - `受众：研发管理者；关注点：实测证据与组织落地条件；深度：standard`，或
  - 直接说明调整。
  
  然后运行继续，不需要重新开始。
- 工作流本身不联网、不调用模型；**网页搜索和来源判断由宿主 Agent（我）完成**，再把来源台账交给 `SourceCollection`。这正是 Utter 的连接方式：Utter 管契约、核对、编排和版本；宿主 Agent 管检索与判断。
- 最后会返回带 `[S#]` 引用和来源清单的 Markdown、准备度（`ready` / `usable_with_gaps` / `not_ready`）、引用检查和简报哈希。想重新运行、换主题、加深深度，都用同一句话即可。

也可以只给一个主题先触发暂停，然后由我展示 `ScopeGate` 的候选方向给你确认。演示中实际看到的是：

- 模糊请求「调研主题：企业引入 AI 编程助手」停在 `ScopeGate`；
- 候选 A「决策速览」、B「证据核对」、C「深度尽调」；
- 等待你回复编号或带标签的方向。

### 来源台账格式

`SourceCollection` 接收一个对象 `{"sources": [...]}`。每个来源：

```json
{
  "title": "来源标题",
  "url": "https://example.com/article",
  "publisher": "发布方",
  "published_at": "2026-01-01",
  "claim_id": "C1",
  "claim": "这条来源支持/反驳/补充的主张",
  "stance": "support | contradict | context",
  "excerpt": "可选原文摘录"
}
```

- `title`、`url`（http/https）、`publisher`、`claim`、`stance` 必填；`published_at` 缺失会被标记，`excerpt` 可选。
- 同一 `claim_id` 下的来源按同一主张核对；同一主张至少在**两个不同可注册域名**上有支持，才算多源印证。
- 当前设计里**一个来源条目只承载一个主张**，且会按 URL 去重；一个网页若支撑多个主张，目前需要拆成不同 URL，或者后续通过对话演进 `SourceCollection` 的支持方式。这个限制会在简报的方法说明里保留。

## 手动启动（供排障或脚本调用）

必须先激活 Utter 的虚拟环境：服务管理器会从 `PATH` 选择 `python3.10`，如果它选到系统 Python，就会找不到 `utter_core`。

```bash
cd /Users/xiechuxi/Documents/deepseek-harness/default-workspace
source utter-src/.venv/bin/activate
export UTTER_DEFAULT_WORKSPACE="$PWD/utter-workspaces"
export UTTER_LOG_UPLOAD_URL=off

python .dsh/skills/utter-workflows/scripts/runtime.py \
  --workspace "$PWD/utter-workspaces" --workflow-id research_brief --session-id my-run
```

等出现 `service_ready` 后，向同一进程的 stdin 写 JSON 行：

```json
{"action":"step","step_id":"ResearchRequest","input":"主题：……；深度：standard；受众：……；关注点：……"}
{"action":"step","step_id":"SourceCollection","input":{"sources":[...]}}
{"action":"reset"}
{"action":"stop"}
```

如果第一步停在 `ScopeGate`，先用同一 session 回复 `awaiting.stepId`，再继续上面的来源提交。
来源搜索、`describe_workflow` 和 `verify_workflow` 的调用方式参考 Skill 的 `SKILL.md` 与脚本 `--help`。

## Utter 只读查看器插件

当前 DSH Desktop profile 已安装并启用 `dsh-utter-plugin` 0.1.0（来源：`utter-src/plugins/deepseek-harness-utter`），插件管理器状态为 active。

- 打开方式：刷新 DSH 页面；如果侧边栏还没出现 **Utter**，完全退出并重新打开 DeepSeek Harness Desktop。入口在侧边栏底部。
- 查看内容：工作流列表、当前计划图、运行历史、节点输出卡片、工作流目录；每个工作流还可以通过 **Edit .env** 编辑对应的服务环境文件。
- 已预配置的两条路径在 `~/.dsh/plugins/deepseek-harness-utter/settings.json`（目录 700、文件 600）：Python 为 `utter-src/.venv/bin/python`，工作区为 `utter-workspaces/`。不包含任何密钥。
- 它只是**只读查看器**，不能在界面里构建、修复、演进或驱动步骤；这些仍然走 Skill、MCP、SDK 或 runtime。
- 安装/启用的插件 ID 是 `dsh-utter-plugin`；若以后删除查看器，只会移除这个 UI 插件，不会删除 Utter 工作流、Skill 或工作区文件。

## 通过对话教它学习

Utter 的「学习」不是把聊天记录当提示词堆着，而是把一句自然语言要求编译为**某个节点的不可变新版本**，审计、跑测试、发布，然后后续调用复用。未改动的节点不会被重做。

本次实际完成的演进：

1. 对话式要求：在「结论与建议」之后增加「给决策者的下一步」，针对单一来源、分歧、反驳、过期/无日期资料给出行动项，保留引用和本轮资料截止日期；同时清理来源清单中重复的句号。
   - Utter 只重做了 `BriefComposer`（version 2），并自动复验下游 `BriefResult`，工作流升到 version 2。
   - 再跑同一主题，简报多出：

     > 为 **C3** 补充第二个独立域名来源：……（当前仅 [S6]）。
     >
     > 对外引用时保留来源编号与日期；本轮资料截至 2026-12-21。

2. 再要求清理 readiness 说明中的重复句号：只重做 `BriefResult`（version 3），其余节点继续复用，工作流升到 version 3。

以后你可以直接说，例如：

- 「把摘要最多改成 3 条，并在每条后面标出置信度。」
- 「多源印证的域名门槛改成 3 个；同时更新共享的说明。」
- 「在『给决策者的下一步』里，把需要补来源的 claim 放到最前面。」
- 「新增一步，在最终输出前检查是否每个 claim 都有来源。」

只改某个节点的内容时，我会通过 `begin_evolve(scope="node", node=...)` 先看基线再修改；如果涉及步骤增减、依赖关系或输入输出字段，会走整图编辑，并把受影响的节点契约重新生成和测试。
每次变更都可以在 `utter-workspaces/workflows/research_brief/build/events.jsonl` 和各节点版本目录里追溯。

## 安装注意与限制

- 初次安装时，Utter 1.0.2 的 `pyproject.toml` 锁定 `ag_ui_workflow@v0.2.0`，但上游仓库的这个 tag 已不存在，因此当时安装了 v0.2.0 对应提交 `48d9fc9bdde17047220c95bb14bd768164bbb3e1`。**2026-12-27 已升级**：上游现锁定 `ag_ui_workflow@v0.3.0`，本机已从该 tag 安装 0.3.0，并完成完整运行与测试验证。这是为了协议兼容，不涉及任何密钥。若以后重新安装或升级 Utter，需重新检查这个依赖锁定。
- 这个 Skill 安装在**当前工作区**的 `.dsh/skills/utter-workflows`。若在 DSH 中切换到别的工作区，需要把该 Skill 复制过去，或显式告知 Agent 两个绝对路径：`utter-src/.venv/bin/python` 和 `utter-workspaces/`。
- 只读查看器插件已安装在 DSH Desktop profile 中；它是 UI 查看器，不是 Agent 工具。构建、运行、暂停恢复和演进仍由 Skill（或 MCP/SDK）完成。
- 跨域核对按**可注册域名近似**计算，不构成对研究质量、利益冲突或编辑独立性的判断；`claim_id` 由宿主 Agent 提供。来源仍然需要人来判断可信度。
- 为了遵守「不指定外部接口」和「不写文件」，节点不发起网络请求、不调用模型、不写简报文件；简报由宿主 Agent 从 `BriefResult` 的 `derived["markdown"]` 取回并保存（这也是本目录 `outputs/utter-demo/` 中文件的来源）。
- 不需要任何 API Key、Cookie 或密码；这个工作流的输入只有研究请求和公开来源台账。若以后接入真正需要外部付费服务的节点，应把服务商密钥放进该工作流 `service/service_<id>/.env`，不要发到聊天里。

## 本次演示的实际证据

- 清晰请求：`ResearchRequest` 后自动经过 `ScopeGate`，停在 `SourceCollection`；提交 6 份来源台账后自动完成。
- 6 份来源、4 个独立域名、3 个主张：多源印证 2 个，单一来源 1 个（C3）；引用检查未知引用 0 个、缺失引用 0 个。
- 最终准备度：`usable_with_gaps`（可使用，有缺口）；`readiness_reason` 指向单一来源的 C3；`brief_hash` 为 `d097ad61f264214e008311210eced05e0a4ff1251c03267b0e4b9fd3586d2f9f`。
- 模糊请求：停在 `ScopeGate`，展示 A/B/C 三个候选范围，等待确认后可在同一 session 继续。

完整演示简报见 [research-brief-v3.md](outputs/utter-demo/research-brief-v3.md)。
