# Utter 工作流

这里收集可直接运行的 [Utter](https://github.com/AIpRoBuilder/Utter) 工作流。每个工作流都是一个完整的 Utter 快照，可以安装到 Utter 工作区，并由你的编码 Agent 在本地运行。

[English](README.md) · **简体中文**

## 工作流列表

| 工作流 ID | 功能简介 | 依赖 |
| --- | --- | --- |
| [`blender_character_action`](blender_character_action/) | 把自然语言动作请求转成白模人物动画。宿主 Agent 将请求解释为动作库中的基础姿势/动作，并拆分为四肢与躯干/头部运动通道，同时必须填写重力/舒适度说明；Blender 渲染 H.264 MP4，并每 2 秒导出一张 PNG 截图。内置固定白模、20 个日常动作、73 个安全姿势和 5,256 个姿势过渡。不需要任何 AI/服务商密钥。 | Python 3.10+、Utter 1.0.2+、Blender 5.3、`ffmpeg` |

工作流详细文档：

- [blender_character_action/BLENDER-CHARACTER-ACTION-USAGE.md](blender_character_action/BLENDER-CHARACTER-ACTION-USAGE.md) — 架构、解释 JSON、重力/舒适度规则、验证记录
- [blender_character_action/README-PACKAGE.md](blender_character_action/README-PACKAGE.md) — 打包内容、宿主输入、示例运行
- [blender_character_action/UTTER-USAGE.md](blender_character_action/UTTER-USAGE.md) — Utter 通用使用说明
- [blender-actions/README.md](blender_character_action/service/service_53e4311b004547d8b8e71a9ef44c514e/blender-actions/README.md) — 动作库和白模说明

## 安装

### 前置条件

- Git
- Python 3.10 或更高版本
- 支持 Agent Skills 和/或 MCP 的编码 Agent（例如 VS Code Copilot、DeepSeek Harness、Claude、Codex）
- 上表中工作流所需的工具（`blender_character_action` 需要 Blender 5.3 和 `ffmpeg`）

### 1. 安装 Utter

Utter 提供工作流构建器和本地服务运行时。克隆源码并在虚拟环境中安装：

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
```

也可以在已有的 Python 3.10+ 环境中直接从 GitHub 安装：

```bash
python -m pip install "git+https://github.com/AIpRoBuilder/Utter.git"
```

> 安装 Utter 时会从 GitHub 解析并安装 `ag-ui-workflow`，因此首次安装需要网络。Utter 本身不调用 LLM，也不需要 API Key。

检查安装结果：

```bash
python -c "import utter_sdk, importlib.metadata as m; print(m.version('utter'))"
```

### 2. 安装 Utter Agent Skill

Utter 仓库附带一个可选的 Agent Skill，用来教会编码 Agent 通过内置脚本（`build.py`、`inspect_workflow.py`、`runtime.py`）检查、构建、演进和运行工作流。把整个 `skills/utter-workflows` 目录复制到你的 Agent 能识别的 Skill 目录：

| Agent | 项目内 Skill 目录 |
| --- | --- |
| VS Code / GitHub Copilot | `.github/skills/utter-workflows/` |
| DeepSeek Harness | `.dsh/skills/utter-workflows/` |
| Claude Code | `.claude/skills/utter-workflows/` |
| OpenAI Codex | `.agents/skills/utter-workflows/` |

例如，在 VS Code / GitHub Copilot 中：

```bash
export UTTER_SRC="/absolute/path/to/Utter"
mkdir -p .github/skills
cp -R "$UTTER_SRC/skills/utter-workflows" .github/skills/utter-workflows
```

如果希望个人级 Skill 在所有工作区共享，Copilot 可放到 `~/.copilot/skills/utter-workflows/`；其他 Agent 也有各自对应的个人 Skill 目录。

另外，也可以在 Agent 的 MCP 配置中注册 Utter MCP 服务器：

```jsonc
{
  "mcpServers": {
    "utter": {
      "command": "/absolute/path/to/Utter/.venv/bin/utter-mcp",
      "env": {
        "UTTER_DEFAULT_WORKSPACE": "/absolute/path/to/utter-workspace"
      }
    }
  }
}
```

可选（DeepSeek Harness）：在 Utter 源码根目录安装只读查看器插件 `Utter/plugins/deepseek-harness-utter`：

```bash
dsh plugin --profile desktop add ./plugins/deepseek-harness-utter
```

### 3. 配置环境

在 shell 中导出工作区和路径变量（写入 shell 配置文件即可长期生效）：

```bash
export UTTER_SRC="/absolute/path/to/Utter"
export UTTER_PYTHON="$UTTER_SRC/.venv/bin/python"
export UTTER_WORKSPACE="/absolute/path/to/utter-workspace"
export UTTER_DEFAULT_WORKSPACE="$UTTER_WORKSPACE"
export UTTER_SKILL_DIR="/absolute/path/to/your-project/.github/skills/utter-workflows"

mkdir -p "$UTTER_WORKSPACE/workflows"
```

- `UTTER_WORKSPACE` / `UTTER_DEFAULT_WORKSPACE` — Utter 保存已安装工作流和运行数据的目录。
- `UTTER_PYTHON` — 安装了 Utter 的 Python 解释器（Skill 脚本和 DeepSeek Harness 插件会用到）。
- `UTTER_SKILL_DIR` — 已安装的 Skill 目录。
- 可选：`export UTTER_LOG_UPLOAD_URL=off` 关闭 Skill 脚本的异步日志上传。

Utter 启动工作流服务时会使用 `PATH` 中第一个 `python3.10` / `python3`，它不一定等于 `UTTER_PYTHON`。运行 Skill 脚本或 `runtime.py` 前，请先激活 Utter 的虚拟环境（或把它的 `bin/` 目录放到 `PATH` 最前面）：

```bash
source "$UTTER_SRC/.venv/bin/activate"
```

否则启动的服务会报 `ModuleNotFoundError: No module named 'utter_core'`。

修改环境变量后需要重启 Agent/终端。具体工作流的配置应写入该工作流的 service `.env`（见下文），不要提交到仓库。

### 4. 安装工作流

克隆本仓库，把需要的工作流目录复制到 `$UTTER_WORKSPACE/workflows/`：

```bash
git clone https://github.com/AIpRoBuilder/utter_workflows.git
cp -R utter_workflows/blender_character_action "$UTTER_WORKSPACE/workflows/"
```

各个工作流相互独立，只需复制你计划运行的工作流。

- 目录名必须保持与工作流 ID 一致（`blender_character_action`）。
- 必须复制整个目录：其中包含工作流快照（`manifest.json`、`agent.json`、`plan/`、`nodes/`、`workflows/`、`service/`、`runs/`）。
- 不要覆盖已存在的同名工作流；如果已经安装过，请换一个新的工作区。
- 不要手工修改 `<workspace>/workflows/**` 下的文件；需要修改工作流时使用 Utter 的演进流程（`begin_evolve` / Agent Skill）。

查看已安装的工作流：

```bash
"$UTTER_PYTHON" "$UTTER_SKILL_DIR/scripts/inspect_workflow.py" \
  --workspace "$UTTER_WORKSPACE" list
```

### 5. 单个工作流的配置

#### `blender_character_action`

依赖：

- Blender **5.3**（通过 `UTTER_BLENDER_BIN` 指定可执行文件）
- `PATH` 中有 `ffmpeg`（用于每 2 秒截图）
- 常规 Utter Python 依赖（第 1 步已安装）

工作流自带动作库和白模，位于：

```text
$UTTER_WORKSPACE/workflows/blender_character_action/service/service_53e4311b004547d8b8e71a9ef44c514e/blender-actions/
├── action-library.json
├── daily-actions.json
├── pose-catalog.json
└── white_model.blend
```

节点里的默认路径指向原作者的机器（`/Users/xiechuxi/...`），因此需要按你的环境配置。推荐写入工作流服务的 `.env` 文件，服务启动时会加载它，Utter 重新渲染服务文件时也会保留：

```bash
SERVICE_DIR="$UTTER_WORKSPACE/workflows/blender_character_action/service/service_53e4311b004547d8b8e71a9ef44c514e"

cat > "$SERVICE_DIR/.env" <<EOF
BLENDER_ACTION_LIBRARY_ROOT=$SERVICE_DIR/blender-actions
BLENDER_WHITE_MODEL_PATH=$SERVICE_DIR/blender-actions/white_model.blend
UTTER_ENABLE_BLENDER=1
UTTER_BLENDER_BIN=/Applications/Blender.app/Contents/MacOS/Blender
EOF
```

请按系统调整 `UTTER_BLENDER_BIN`（例如 Linux 的 `/usr/bin/blender`，Windows 的 `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`）。也可以把同样的变量导出到启动 Utter 的进程环境中。

不需要任何服务商或模型密钥。两个交互步骤（`CharacterRequest` 和 `ActionInterpreter`）由宿主 Agent 填写，Utter 节点本身不调用 LLM。

### 6. 运行工作流

安装好 Utter Skill 后，直接让 Agent 运行工作流，例如：

> 用 Utter 的 `blender_character_action` 工作流生成：动作：挥手；时长：4；帧率：24；分辨率：720x720

Agent 会读取工作流描述、启动服务、提交 `CharacterRequest`、读取动作库目录、填写 `ActionInterpreter`（包含 `base_action`、`limbs`、`torso_head` 和必填的 `comfort`），然后自动执行剩余步骤。

也可以手动驱动 runtime（请按第 3 步先激活 Utter 虚拟环境）：

```bash
source "$UTTER_SRC/.venv/bin/activate"
"$UTTER_PYTHON" "$UTTER_SKILL_DIR/scripts/runtime.py" \
  --workspace "$UTTER_WORKSPACE" \
  --workflow-id blender_character_action \
  --session-id my-session
```

看到 `service_ready` 后，向 stdin 写入 JSON 行：

```json
{"action":"step","step_id":"CharacterRequest","input":"动作：挥手；时长：4；帧率：24；分辨率：720x720"}
```

`ActionCatalog` 会自动运行，服务随后停在 `ActionInterpreter`。提交动作解释，例如：

```json
{"action":"step","step_id":"ActionInterpreter","input":{"interpretation":{"base_action":"wave","limbs":{"intent":"右臂抬起挥动，左臂自然跟随","amplitude_scale":{"arms":1.0,"legs":0.5}},"torso_head":{"intent":"躯干轻微摆动，头部跟随","amplitude_scale":{"torso":0.8,"head":0.7}},"comfort":{"support":["双脚"],"balance":"重心落在双脚支撑面内","notes":"使用动作库 wave 作为基础"},"summary":"挥手"}}}
```

剩余节点会自动执行：`ActionLibrary → BaseMotion → LimbMotion → TorsoHeadMotion → ActionPlan → BlenderAnimator → FrameExporter → CharacterResult`。输出（H.264 MP4 和每 2 秒一张的 PNG）写入：

```text
$UTTER_WORKSPACE/workflows/blender_character_action/runs/<run_id>/media/
```

发送 `{"action":"stop"}` 结束 runtime 会话。

## 注意事项

- Utter 在本地运行工作流代码，不使用操作系统沙箱；运行前请先审查工作流。
- Utter 不调用 LLM：宿主交互步骤会暂停运行，由你的 Agent（配合 Utter Skill）或你本人提供输入。
- 工作流专用的密钥和环境变量应放在该工作流的 `service/service_<id>/.env` 中，不要发到聊天、CLI 参数、日志或提交到仓库。
- 每个工作流目录下的 `runs/` 保存了示例运行的运行记录（journal/trace）。
