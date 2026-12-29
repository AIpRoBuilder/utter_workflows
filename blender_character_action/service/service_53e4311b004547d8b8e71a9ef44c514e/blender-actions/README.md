# 白模动作库 (Blender Action Library)

这是 Utter 工作流 `blender_character_action` v12 使用的本地白模动作资产。

## 来源与使用边界

- 姿势名称/分类/编号来自 [ai-pose-gallery-zh](https://github.com/anhao/ai-pose-gallery-zh) 与 [POSE-DB-01](https://ai-pose-gallery.pages.dev/) 的「全身单人・标准系」安全模式。
- 该站点是 **2D 白模参考图/Depth 参考库**，不是 3D 动作捕捉数据。README 说明代码为 MIT，但图片与原始数据不在 MIT 范围，且原站禁止批量下载、复制公开、转售图片。因此本目录**不包含任何姿势图片**；只保存姿势名称/分类等元数据，并在本地 `CTRL_*` 白模骨架上手写近似的 3D 控制姿态。
- 全量敏感/性感、双人、上半身成人向体系均不纳入；首版只使用安全的「全身单人・标准系」共 73 组。
- `pose-catalog.json` 是 73 个安全姿势的元数据索引；`action-library.json` 是节点实际读取的动作库；`daily-actions.json` 是日常动作别名源的中间文件。

## 文件

| 文件 | 内容 |
| --- | --- |
| `white_model.blend` | v6 固定无染色标准白模：约 7.3 头身、小头细颈窄腰、胸臀与四肢塑形、球形关节、手指脚趾与中性头部十字线；无发/无服装，灰阶棚、相机、灯光、CTRL 控制层级，带隐藏凳子 |
| `build_white_model.py` | 从原角色 rig 重建 v6 白模的 Blender 脚本（会先移除旧造型/材质并重算 source root scale） |
| `pose-catalog.json` | 73 个安全全身标准姿势的 id/name/category/5 个角度元数据；不含图片 |
| `daily-actions.json` | 20 个日常动作及别名中间文件 |
| `action-library.json` | 73 个姿势的 3D 控制、20 个日常动作、姿势转换索引、类别默认/别名 |
| `build_action_library.py` | 由姿势目录和日常动作生成 `action-library.json` 的脚本 |

## 动作范围

- **73 个静态姿势**：`P001`–`P079`（安全标准全身系的 73 组）。
- **20 个日常动作**：`idle, wave, walk, run, jump, bow, turn, sit, dance, kneel_sway, kneel_sit, lie_open, punch, kick, clap, point, nod, shake_head, shrug, cheer`，支持中英文别名。`kneel_sway`（卧跪晃动）是双膝跪地、上身伏低的缓慢左右晃动动作，别名含「卧跪在地上晃动」「卧跪晃动」「跪地晃动」；`kneel_sit`（跪坐）是双膝并拢跪坐在地上、小腿收在身下的轻微呼吸摆动动作，别名含「跪坐在地上」「跪坐」「正坐」；`lie_open`（躺地张开双腿）是仰卧在地上、双腿向两侧张开的呼吸动作，别名含「躺在地上张开双腿」「仰卧张开双腿」「躺在地上分腿」。
- **姿势过渡**：任意两个姿势的有序组合，73×72 = **5,256** 个动态转换动作；也支持多段 `P015→P002→P073`。
- **日常转换别名**：`站起/起身/站起来/起立`、`躺下/躺下来`、`跪下/跪下来`、`蹲下/蹲下来`。
- **类别默认**：`站姿`→P015、`坐姿`→P002、`跪立`→P031、`侧坐・女孩坐`→P041、`趴卧`→P049、`蹲姿`→P061、`前倾`→P067、`后仰・挺背`→P073、`扭身`→P077。

## 查询方式

The automatic [ActionLibrary](../utter-workspaces/workflows/blender_character_action) node reads the action from `CharacterRequest`; no extra host input is required.

Examples:

```text
动作：挥手
动作：从站姿到坐姿
动作：站起
动作：P015→P002→P073
动作：站立・双手撩发
动作：坐下
```

- `从A到B` / `A到B` / `A→B` / `A转B` 会按姿势/类别解析为过渡。
- 日常动作精确匹配或用唯一包含词匹配。
- 静态姿势可写编号、完整名称或安全类别默认；存在多个同名候选时会要求更精确的名称。
- 未匹配会列出可用示例，不会联网搜索。

## 环境变量

| 变量 | 默认 | 用途 |
| --- | --- | --- |
| `BLENDER_ACTION_LIBRARY_ROOT` | `/Users/xiechuxi/Documents/deepseek-harness/default-workspace/blender-actions` | ActionLibrary 读取动作库的目录 |
| `BLENDER_WHITE_MODEL_PATH` | `.../blender-actions/white_model.blend` | BlenderAnimator 使用的固定白模 |

不需要任何 provider key。最终只交付白模 MP4 和**每 2 秒一张**的 PNG 截图（4 秒视频 = t=0/2 两张）；内部 `.blend` 不作为最终交付物。截图间隔由 FrameExporter 固定为 2 秒。
