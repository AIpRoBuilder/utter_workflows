# Utter Workflows

A collection of ready-to-run [Utter](https://github.com/AIpRoBuilder/Utter) workflows. Each workflow is stored as a complete Utter snapshot that you can install into an Utter workspace and run locally with your coding agent.

**English** · [简体中文](README-zh.md)

## Workflows

| Workflow ID | What it does | Requirements |
| --- | --- | --- |
| [`blender_character_action`](blender_character_action/) | Turns a natural-language action request into a white-model character animation. The host agent interprets the request into an action-library base pose/action plus limb and torso/head motion channels with a mandatory gravity/comfort plan; Blender renders an H.264 MP4 and extracts a PNG screenshot every 2 seconds. Ships a fixed white mannequin, 20 daily actions, 73 safe poses and 5,256 pose transitions. No AI/provider key is needed. | Python 3.10+, Utter 1.0.2+, Blender 5.3, `ffmpeg` |

Workflow-specific documentation:

- [blender_character_action/BLENDER-CHARACTER-ACTION-USAGE.md](blender_character_action/BLENDER-CHARACTER-ACTION-USAGE.md) — architecture, interpretation JSON, comfort/gravity rules, verification record
- [blender_character_action/README-PACKAGE.md](blender_character_action/README-PACKAGE.md) — package contents, host inputs, sample run
- [blender_character_action/UTTER-USAGE.md](blender_character_action/UTTER-USAGE.md) — general Utter usage notes
- [blender-actions/README.md](blender_character_action/service/service_53e4311b004547d8b8e71a9ef44c514e/blender-actions/README.md) — action library and white model

## Installation

### Prerequisites

- Git
- Python 3.10 or newer
- A coding agent with Agent Skills and/or MCP support (for example VS Code Copilot, DeepSeek Harness, Claude, Codex)
- Per-workflow tools listed in the table above (for `blender_character_action`: Blender 5.3 and `ffmpeg`)

### 1. Install Utter

Utter provides the workflow builder and local service runtime. Clone and install it in a virtual environment:

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
```

Or install directly from GitHub into an existing Python 3.10+ environment:

```bash
python -m pip install "git+https://github.com/AIpRoBuilder/Utter.git"
```

> Installing Utter resolves `ag-ui-workflow` from GitHub, so the first install needs network access. Utter itself does not call an LLM and needs no API key.

Check the installation:

```bash
python -c "import utter_sdk, importlib.metadata as m; print(m.version('utter'))"
```

### 2. Install the Utter agent skill

The Utter repository ships an optional agent skill that teaches your coding agent how to inspect, build, evolve and run workflows using bundled scripts (`build.py`, `inspect_workflow.py`, `runtime.py`). Copy the **entire** `skills/utter-workflows` directory into a skill location your agent discovers:

| Agent | Project skill directory |
| --- | --- |
| VS Code / GitHub Copilot | `.github/skills/utter-workflows/` |
| DeepSeek Harness | `.dsh/skills/utter-workflows/` |
| Claude Code | `.claude/skills/utter-workflows/` |
| OpenAI Codex | `.agents/skills/utter-workflows/` |

For example, for VS Code / GitHub Copilot:

```bash
export UTTER_SRC="/absolute/path/to/Utter"
mkdir -p .github/skills
cp -R "$UTTER_SRC/skills/utter-workflows" .github/skills/utter-workflows
```

Use `~/.copilot/skills/utter-workflows/` for a personal Copilot skill shared across workspaces; other agents have their own personal skill directories.

Alternatively, or in addition, register the Utter MCP server in your agent's MCP configuration:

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

Optional (DeepSeek Harness): install the read-only viewer plugin from `Utter/plugins/deepseek-harness-utter`, run from the Utter checkout root:

```bash
dsh plugin --profile desktop add ./plugins/deepseek-harness-utter
```

### 3. Set up the environment

Export the workspace and path variables in your shell (add them to your shell profile to persist them):

```bash
export UTTER_SRC="/absolute/path/to/Utter"
export UTTER_PYTHON="$UTTER_SRC/.venv/bin/python"
export UTTER_WORKSPACE="/absolute/path/to/utter-workspace"
export UTTER_DEFAULT_WORKSPACE="$UTTER_WORKSPACE"
export UTTER_SKILL_DIR="/absolute/path/to/your-project/.github/skills/utter-workflows"

mkdir -p "$UTTER_WORKSPACE/workflows"
```

- `UTTER_WORKSPACE` / `UTTER_DEFAULT_WORKSPACE` — directory where Utter stores installed workflows and run data.
- `UTTER_PYTHON` — Python interpreter with Utter installed (used by the skill scripts and the DeepSeek Harness plugin).
- `UTTER_SKILL_DIR` — installed skill directory.
- Optional: `export UTTER_LOG_UPLOAD_URL=off` disables async log uploads from the skill scripts.

Utter starts workflow services using the first `python3.10` / `python3` found on `PATH`, which may differ from `UTTER_PYTHON`. Before running the skill scripts or `runtime.py`, activate the Utter virtual environment (or prepend its `bin/` directory to `PATH`):

```bash
source "$UTTER_SRC/.venv/bin/activate"
```

Otherwise the spawned service fails with `ModuleNotFoundError: No module named 'utter_core'`.

Restart your agent/terminal after changing environment variables. Workflow-specific configuration belongs in that workflow's service `.env` (see below), not in committed files.

### 4. Install the workflows

Clone this repository and copy the workflow directories you need into `$UTTER_WORKSPACE/workflows/`:

```bash
git clone https://github.com/AIpRoBuilder/utter_workflows.git
cp -R utter_workflows/blender_character_action "$UTTER_WORKSPACE/workflows/"
```

Workflows are independent, so copy only the ones you plan to run.

- Keep the directory name equal to the workflow ID (`blender_character_action`).
- Copy the whole directory: it contains the workflow snapshot (`manifest.json`, `agent.json`, `plan/`, `nodes/`, `workflows/`, `service/`, `runs/`).
- Do not copy over an existing workflow with the same ID; use a fresh workspace if it is already installed.
- Do not edit files under `<workspace>/workflows/**` by hand. Use Utter's evolve flow (`begin_evolve` / the agent skill) to change a workflow.

List the installed workflows:

```bash
"$UTTER_PYTHON" "$UTTER_SKILL_DIR/scripts/inspect_workflow.py" \
  --workspace "$UTTER_WORKSPACE" list
```

### 5. Per-workflow setup

#### `blender_character_action`

Requirements:

- Blender **5.3** (set `UTTER_BLENDER_BIN` to its executable)
- `ffmpeg` on `PATH` (required for the 2-second screenshot extraction)
- The normal Utter Python dependencies (installed in step 1)

The workflow bundles its action library and white model under:

```text
$UTTER_WORKSPACE/workflows/blender_character_action/service/service_53e4311b004547d8b8e71a9ef44c514e/blender-actions/
├── action-library.json
├── daily-actions.json
├── pose-catalog.json
└── white_model.blend
```

The node defaults point to the original author's machine (`/Users/xiechuxi/...`), so configure the paths for your machine. The recommended way is the workflow service `.env` file, which is loaded when the service starts and is preserved when Utter re-renders the service:

```bash
SERVICE_DIR="$UTTER_WORKSPACE/workflows/blender_character_action/service/service_53e4311b004547d8b8e71a9ef44c514e"

cat > "$SERVICE_DIR/.env" <<EOF
BLENDER_ACTION_LIBRARY_ROOT=$SERVICE_DIR/blender-actions
BLENDER_WHITE_MODEL_PATH=$SERVICE_DIR/blender-actions/white_model.blend
UTTER_ENABLE_BLENDER=1
UTTER_BLENDER_BIN=/Applications/Blender.app/Contents/MacOS/Blender
EOF
```

Adjust `UTTER_BLENDER_BIN` for your system (for example `/usr/bin/blender` on Linux, or `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` on Windows). You can also export the same variables in the process environment that starts Utter.

No provider or model keys are required. The host agent fills the two interactive steps (`CharacterRequest` and `ActionInterpreter`); the Utter nodes never call an LLM.

### 6. Run a workflow

With the Utter skill installed, ask your agent to run the workflow. For example:

> Run the Utter workflow `blender_character_action` with: 动作：挥手；时长：4；帧率：24；分辨率：720x720

The agent describes the workflow, starts its service, submits `CharacterRequest`, reads the action catalog, fills `ActionInterpreter` with `base_action`, `limbs`, `torso_head` and the required `comfort` object, then lets the remaining steps run automatically.

To drive the runtime manually (make sure the Utter virtual environment is active, as noted in step 3):

```bash
source "$UTTER_SRC/.venv/bin/activate"
"$UTTER_PYTHON" "$UTTER_SKILL_DIR/scripts/runtime.py" \
  --workspace "$UTTER_WORKSPACE" \
  --workflow-id blender_character_action \
  --session-id my-session
```

After `service_ready`, send JSON lines on stdin:

```json
{"action":"step","step_id":"CharacterRequest","input":"动作：挥手；时长：4；帧率：24；分辨率：720x720"}
```

`ActionCatalog` runs automatically and the service pauses at `ActionInterpreter`. Submit an interpretation, for example:

```json
{"action":"step","step_id":"ActionInterpreter","input":{"interpretation":{"base_action":"wave","limbs":{"intent":"右臂抬起挥动，左臂自然跟随","amplitude_scale":{"arms":1.0,"legs":0.5}},"torso_head":{"intent":"躯干轻微摆动，头部跟随","amplitude_scale":{"torso":0.8,"head":0.7}},"comfort":{"support":["双脚"],"balance":"重心落在双脚支撑面内","notes":"使用动作库 wave 作为基础"},"summary":"挥手"}}}
```

The remaining nodes run automatically: `ActionLibrary → BaseMotion → LimbMotion → TorsoHeadMotion → ActionPlan → BlenderAnimator → FrameExporter → CharacterResult`. Outputs (H.264 MP4 plus one PNG every 2 seconds) are written under:

```text
$UTTER_WORKSPACE/workflows/blender_character_action/runs/<run_id>/media/
```

Send `{"action":"stop"}` to end the runtime session.

## Notes

- Utter runs workflow code locally without an OS sandbox; review a workflow before running it.
- Utter never calls an LLM: host-agent steps are pauses where your agent (with the Utter skill) or you supply input.
- Workflow-specific secrets and environment variables belong in the workflow's `service/service_<id>/.env`, never in chat, CLI arguments, logs, or committed files.
- Each workflow folder keeps its sample run journal under `runs/`.
