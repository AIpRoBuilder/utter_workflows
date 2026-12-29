# Blender 白模动作库 — 本地 Utter 工作流使用说明

最后验证：**2026-12-29 13:28（Asia/Shanghai）**

工作流 ID 为 `blender_character_action`，当前 **workflow version 16**（v15 gravity/comfort 修订）。它在 v6–v14 的固定白模、动作库、每 2 秒截图、通道规划和逐关节 override 基础上，新增了**重力/支撑/舒适度必填解释**与确定性 comfort guard；`ActionPlan` 与 `CharacterResult` 会携带 comfort 支撑说明。

## v16 架构（gravity/comfort 修订）

```text
CharacterRequest（用户动作）
  → ActionCatalog（读取动作库目录）
  → ActionInterpreter（助手/宿主解释并拆分）
  → ActionLibrary（解析被选中的基础动作）
  → BaseMotion（生成完整基础动作）
  → LimbMotion（四肢通道关节/幅度）
  → TorsoHeadMotion（躯干/头部通道关节/幅度）
  → ActionPlan（合并两通道）
  → BlenderAnimator（最终合成并渲染）
  → FrameExporter → CharacterResult
```

### 谁负责“解释用户输入”

Utter 工作流节点本身**不调用 LLM**。按 Utter 的宿主代理模式，新增的 `ActionInterpreter` 是一个**宿主输入节点**：

- `ActionCatalog` 自动列出动作库的 20 个日常动作、73 个安全标准全身姿势、转换语法以及四肢/躯干控制组。
- 服务在 `ActionInterpreter` 暂停，**由我（宿主助手）**读取动作库目录，选择 `base_action`，把动作拆成 `limbs` 和 `torso_head` 两部分并填写幅度缩放/关节范围。
- 之后 `ActionLibrary → BaseMotion → LimbMotion/TorsoHeadMotion → ActionPlan → BlenderAnimator` 全自动执行。

这意味着一次新的运行有两个宿主输入步骤：`CharacterRequest` 和 `ActionInterpreter`。助手会在运行过程中填写第二个步骤，用户无需手写 JSON。

### 解释 JSON 示例

```json
{
  "interpretation": {
    "base_action": "wave",
    "limbs": {
      "intent": "右臂抬起挥动，左臂自然跟随，双腿轻微支撑",
      "amplitude_scale": {"arms": 1.0, "legs": 0.5},
      "include": [],
      "notes": "双腿只保留一半摆动"
    },
    "torso_head": {
      "intent": "躯干轻微摆动，头部跟随",
      "amplitude_scale": {"torso": 0.8, "head": 0.7},
      "include": [],
      "notes": "躯干和头部作为次要跟随"
    },
    "summary": "挥手：右臂主挥动，左臂/躯干/头部自然跟随，腿部轻支撑。"
  }
}
```

- `base_action`：动作库里的日常动作 id/label/alias、姿势 id/name/category，或姿势转换（如 `P015→P002`）。
- `limbs.amplitude_scale`：0–2，数字或 `{"arms": ..., "legs": ...}`；`torso_head.amplitude_scale`：0–2，数字或 `{"torso": ..., "head": ...}`。缩放是相对**第一帧**的运动幅度，静态起始姿势保持不变。
- `include`：可选，只让列出的关节运动；未列出的关节保持第一帧姿态（防止躺/跪姿势被清零）。空或省略表示该通道全部关节。
- 四肢控制：`CTRL_upper_arm_R/L`、`CTRL_forearm_R/L`、`CTRL_hand_R/L`、`CTRL_thigh_R/L`、`CTRL_shin_R/L`、`CTRL_foot_R/L`。
- 躯干头部控制：`CTRL_root`、`CTRL_pelvis`、`CTRL_spine`、`CTRL_head`，以及 `CTRL_root`/`CTRL_pelvis` 的位置。

### 重力 / 舒适度（v15 修订，必填）

从 v15 修订起，`ActionInterpreter` 的解释 JSON 必须带 `comfort`：

```json
"comfort": {
  "support": ["臀部", "双脚", "双手/前臂"],
  "balance": "重心落在臀部—双脚—手部的支撑面内",
  "notes": "优先使用动作库安全坐姿，只做小幅腿部调整"
}
```

- `support` 必须是实际着力的接触点数组，`balance` 说明重心/支撑面关系；缺失或为空会被 ActionInterpreter 拒绝。
- 解释 prompt 强制优先使用 73 个安全库姿势作为基础，避免极端压低 root/压平躯干/颈部；不舒服时改用更自然的 base，而不是强行 override。
- **guard**：自定义 override 中，若为非躺姿（首帧 root X 绝对值 <60°），`pelvis.x + spine.x` 总后仰超过 55°、头颈超过 45°、root z 低于 -0.85、骨盆垂直偏移超过 0.25m，则直接拒绝。躺姿（root 约 ±90°）豁免，因此仰卧/俯卧动作仍可做。
- 约束只检查 override；无 override 的动作库基础姿势继续受信任。`ActionPlan`/`CharacterResult` 会把 comfort 写入最终卡片/结果。

### 逐关节覆盖曲线（v14 新增）

当基础动作的默认曲线不够表达用户要求时，助手可以在 `ActionInterpreter` 的 JSON 里添加 `overrides`：

```json
{
  "base_action": "lie_open",
  "label": "躺在地上从双腿合并再张开双腿",
  "limbs": {
    "intent": "仰卧躺地，双腿从并拢开始张开再合拢",
    "overrides": {
      "CTRL_thigh_R": {"rotations": [
        {"at": 0.0, "value": [0, 0, 0]},
        {"at": 0.15, "value": [0, 0, 0]},
        {"at": 0.35, "value": [0, 22, 0]},
        {"at": 0.55, "value": [0, 22, 0]},
        {"at": 0.75, "value": [0, 0, 0]},
        {"at": 1.0, "value": [0, 10, 0]}
      ]}
    }
  },
  "torso_head": {
    "intent": "仰卧保持躯干",
    "overrides": {"CTRL_root": {
      "rotations": [{"at": 0, "value": [-90, 0, 0]}],
      "locations": [{"at": 0, "value": [0, 0, 0.2]}]
    }}
  }
}
```

- `at` 是 0–1 的归一化时间，`value` 是该关节的绝对旋转值（度）；躯干/头部通道的 root/pelvis 还可写 `locations`（米）。
- 覆盖控制优先于 `amplitude_scale`/`include`；曲线按线性插值采样。
- 通道节点始终保留 BaseMotion 的全部原始帧，并加入覆盖曲线的关键时间点（`frame = round(1 + at * (frame_count - 1))`）；因此 4 秒视频中能出现 0.35/0.55/0.75 等中间姿态。
- 左右腿对称时同时覆盖 `CTRL_thigh_R` 和 `CTRL_thigh_L`（Y 轴取相反符号）。
- `label` 可自定义最终动作名称，例如 `躺在地上从双腿合并再张开双腿`。

### 通道节点输出什么

- **LimbMotion**：输出 12 个四肢控制的通道关键帧、`joints`（每个控制每个轴的 min/max/amplitude）、`moved_joints`、`held_controls`、`joint_summary`。例如：
  `CTRL_upper_arm_R: X 8° / Y 92°；CTRL_forearm_R: X 6° / Y 56°…`。
- **TorsoHeadMotion**：输出 root/pelvis/spine/head 的旋转幅度，以及 root/pelvis 的位置幅度（米）；同样有 `joints`/`moved_joints`/`held_controls`。
- **ActionPlan**：把两个通道在相同帧上合并为 16 个旋转 + 2 个位置的最终计划，保留基础动作标签，并带上 `channels` 报告；`BlenderAnimator` 只接收这个最终计划。
- **CharacterResult**：最终仍只交付 MP4 + 每 2 秒 PNG，同时在结果元数据中带回 `base_action` 和 `channels`（四肢/躯干头部的关节幅度摘要）。

## 当前状态

| 项目 | 值 |
| --- | --- |
| Utter | 1.0.2，源码 editable 安装；上游提交 `d1149eb` |
| Blender | 5.3.0，`/Applications/Blender.app/Contents/MacOS/Blender` |
| 工作流 | `blender_character_action`，**version 16**（v15 comfort 修订） |
| 节点版本 | CharacterRequest 2、ActionCatalog 1、ActionInterpreter 3、ActionLibrary 4、BaseMotion 1、LimbMotion 4、TorsoHeadMotion 4、ActionPlan 14、BlenderAnimator 15、FrameExporter 2、CharacterResult 16 |
| 完整性 | `verify_workflow` → `ok: true`，无外部修改 |
| 节点测试 | **75 passed**（dry-run，无 Blender、无网络、无 provider key） |
| 服务 | `http://127.0.0.1:8767`（仅回环） |
| 当前会话 | `bca-v16-comfort-20261229` |
| 白模资产 | [white_model.blend](blender-actions/white_model.blend)，固定无染色 v6 白模 |
| 动作库 | [blender-actions/](blender-actions/README.md)：73 个安全姿势、20 个日常动作、5,256 个有序姿势转换；不含图片 |
| 动作库目录 | [action-library.json](blender-actions/action-library.json) |
| 最终输出 | 白模 H.264 MP4 + 每 2 秒 PNG 截图；4 秒视频 = 2 张（t=0、t=2） |
| 宿主输入 | CharacterRequest + ActionInterpreter（助手解释；Utter 节点不调用 LLM） |
| AI / 外部 API | 无；CharacterLookup/AIVideo 已从活动 graph 移除 |

## 动作库与白模

- 动作库仍是 73 个安全标准全身姿势、20 个日常动作（含卧跪晃动、跪坐、躺地张开双腿）和 5,256 个姿势转换；README 在 [blender-actions/README.md](blender-actions/README.md)。
- 白模仍是 v6：约 7.3 头身、无染色、小头/细颈/窄腰、头部十字参考线、球形关节、手指脚趾、低机位相机；动作库的 73 姿势控制保持兼容。
- 参考图只用于比例和姿势名称/分类语义；没有复制任何图库图片。

## 本次真实运行（gravity/comfort 修正）

- run `f2a5b1ac-ea74-4a5b-8390-2c949a2e1f4c`
- session `bca-v16-comfort-20261229`
- 用户动作：`坐在地上双手向后撑着身子，双腿屈着脚踩地慢慢张开双腿`。
- 不再用极端低 root / 压平躯干的自定义姿势；`base_action` 选用安全库 **P003「双手后撑挺胸」**，手臂和躯干沿用安全库，保持自然坐姿与重力支撑。
- 仅对双腿做小幅 override：大腿 X=-100°、起始 Y=±5° → 结束 ±30°，小腿 X=40°，脚 0°；缓慢张开。
- `comfort.support`：臀部、双脚、双手/前臂；`balance`：重心落在臀部—双脚—手部支撑面内；结果中可见。
- 完整步骤成功：CharacterRequest → ActionCatalog → ActionInterpreter → ActionLibrary → BaseMotion → LimbMotion → TorsoHeadMotion → ActionPlan → BlenderAnimator → FrameExporter → CharacterResult。
- [白模视频](utter-workspaces/workflows/blender_character_action/runs/f2a5b1ac-ea74-4a5b-8390-2c949a2e1f4c/media/BlenderAnimator/character_action.mp4)：H.264、720×720、24fps、4 秒、96 帧。
- 每 2 秒截图：[t=0](utter-workspaces/workflows/blender_character_action/runs/f2a5b1ac-ea74-4a5b-8390-2c949a2e1f4c/media/FrameExporter/screenshot_frames/screenshot_0001.png)、[t=2](utter-workspaces/workflows/blender_character_action/runs/f2a5b1ac-ea74-4a5b-8390-2c949a2e1f4c/media/FrameExporter/screenshot_frames/screenshot_0002.png)。

## 服务环境

```text
BLENDER_ACTION_LIBRARY_ROOT=/Users/xiechuxi/Documents/deepseek-harness/default-workspace/blender-actions
BLENDER_WHITE_MODEL_PATH=/Users/xiechuxi/Documents/deepseek-harness/default-workspace/blender-actions/white_model.blend
UTTER_ENABLE_BLENDER=1
UTTER_BLENDER_BIN=/Applications/Blender.app/Contents/MacOS/Blender
```

启动和运行仍用 Utter Skill 的 `runtime.py`；当前服务绑定 `127.0.0.1:8767`。在 `CharacterRequest` 后，服务会停在 `ActionInterpreter`，宿主助手读取目录后提交解释 JSON，然后其余步骤自动完成。不要重复启动第二个服务占用 8767。

## 验证记录

- v16 发布节点：CharacterRequest 2、ActionCatalog 1、ActionInterpreter 3、ActionLibrary 4、BaseMotion 1、LimbMotion 4、TorsoHeadMotion 4、ActionPlan 14、BlenderAnimator 15、FrameExporter 2、CharacterResult 16。
- `verify_workflow` → `ok: true`。
- **75 passed**：ActionInterpreter 校验/解析 label、per-control overrides 与强制 comfort；guard 验证非躺姿躯干/颈部/root/骨盆阈值；ActionPlan/CharacterResult 传播 comfort；其余节点覆盖通道、override、帧对齐与输出合同。
- 真实运行 `坐在地上双手向后撑着身子，双腿屈着脚踩地慢慢张开双腿`（P003 安全基础 + 腿部小幅 override）成功，输出 MP4 + 2 张 2 秒截图，无 provider 调用。

## 限制

- 助手解释结果决定基础动作与通道幅度；节点本身没有 LLM。若选择的基础动作不存在，ActionLibrary 会失败并给出支持的动作列表。
- 通道缩放基于第一帧的运动差量，静态起始姿势（如躺卧、跪姿的 root 姿态）不会被缩放清零。
- 一个基础动作生成一套基础运动再拆成两个通道；仍可在通道里添加确定性 override 曲线表达逐个关节时序，但 comfort guard 会拒绝极端非躺姿后仰/过低 root。
- 姿势的舒适度最终由宿主解释判断；ActionInterpreter 的 comfort 字段和 guard 是强制审核，不是完整的人体生物力学仿真。
- 最终仍只交付 MP4 + 每 2 秒 PNG；`.blend` 不返回；没有 AI/角色库/初始图。
- 3D 姿势仍是 2D 参考的近似重建；参考图片不打包。

## 后续改造

继续通过 Utter 对话式演进，不手改 workflow 文件：

- 修改 ActionInterpreter 的输入结构或允许通道选择不同基础动作；
- 继续扩展逐关节多段覆盖曲线、左右手/左右腿独立幅度或更多通道；
- 调整白模、动作库、截图间隔；
- 以 channel 报告做更细的动作质量评估。

通用操作见 [Utter Skill](.dsh/skills/utter-workflows/SKILL.md) 与 [UTTER-USAGE.md](UTTER-USAGE.md)。
