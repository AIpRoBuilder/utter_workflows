# Blender Character Action Workflow — Package v16

Snapshot: **2026-12-29 15:20 Asia/Shanghai**

This package contains the current Utter workflow `blender_character_action` (workflow version **16**; v15 gravity/comfort revision), its local white-model action library, the Utter 1.0.2 source used to run it, the host-agent skill scripts, and one completed sample run.

## Contents

```
blender-character-action-v16/
├── README-PACKAGE.md
├── BLENDER-CHARACTER-ACTION-USAGE.md   # current usage/architecture guide
├── UTTER-USAGE.md                       # general Utter usage
├── blender-actions/                     # required assets
│   ├── action-library.json              # 20 daily actions, 73 poses, 5256 transitions
│   ├── daily-actions.json
│   ├── pose-catalog.json
│   ├── white_model.blend                # fixed uncoloured v6 white model
│   ├── build_action_library.py
│   ├── build_white_model.py
│   └── README.md
├── utter-src/                           # Utter 1.0.2 source (no .venv/.git/.env)
├── .dsh/skills/utter-workflows/         # Utter build/runtime skill scripts
├── examples/
│   ├── p003-seated-interpretation.json  # host ActionInterpreter JSON that produced the sample run
│   └── service.env.example              # environment variables (no secrets)
└── utter-workspaces/workflows/blender_character_action/
    ├── plan/                            # requirement + verified workflow graph
    ├── nodes/                           # node source + tests, all published versions
    ├── service/                         # rendered service (runtime .env omitted)
    ├── workflows/                       # Utter workflow version history
    ├── manifest.json / agent.json / build/
    └── runs/latest.json + runs/f2a5…/   # completed sample run (MP4, 2s PNGs, metadata)
```

The package does **not** include `utter-src/.venv`, `.git`, any `.env` file, provider keys, or the internal rendered `.blend` from the sample run. The generated white-model scene `.blend` is intentionally not a deliverable.

## Requirements

- Utter 1.0.2 (source is included; see below).
- Python 3.10+.
- Blender 5.3, normally `/Applications/Blender.app/Contents/MacOS/Blender`.
- `ffmpeg` on PATH (required by the 2-second screenshot extraction).
- The normal Utter Python dependencies (Pillow, FastAPI, uvicorn, ag-ui-workflow, etc.; see `utter-src/pyproject.toml`).
- No AI/video provider key is needed. No character lookup or initial image is used.

If a compatible Utter environment already exists, use its Python and skip the included-source installation. Otherwise:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ./utter-src
```

Installing `utter-src` resolves `ag-ui-workflow` from GitHub, so a first install may need network access.

## Environment

From the extracted package root (replace `/ABSOLUTE/PATH` as needed):

```bash
export PKG="$PWD"
export BLENDER_ACTION_LIBRARY_ROOT="$PKG/blender-actions"
export BLENDER_WHITE_MODEL_PATH="$PKG/blender-actions/white_model.blend"
export UTTER_ENABLE_BLENDER=1
export UTTER_BLENDER_BIN="/Applications/Blender.app/Contents/MacOS/Blender"
export UTTER_DEFAULT_WORKSPACE="$PKG/utter-workspaces"
export UTTER_LOG_UPLOAD_URL=off
export PY="$PKG/.venv/bin/python"   # or an existing Utter environment's Python
```

`examples/service.env.example` has the same values for a workflow service `.env`. Either export the variables before starting `runtime.py` or copy the example to the service folder as `.env`.

## Run

Keep stdin open for the runtime command. From the package root:

```bash
"$PY" "$PKG/.dsh/skills/utter-workflows/scripts/runtime.py" \
  --workspace "$PKG/utter-workspaces" \
  --workflow-id blender_character_action \
  --session-id my-session
```

The service uses the included rendered workflow. The built/verified workflow version is **16** (ActionInterpreter 3, ActionLibrary 4, LimbMotion 4, TorsoHeadMotion 4, ActionPlan 14, BlenderAnimator 15, CharacterResult 16, ActionCatalog 1, BaseMotion 1, CharacterRequest 2, FrameExporter 2).

### Host inputs

This workflow deliberately has two host-input steps. Utter nodes do not call an LLM.

1. `CharacterRequest` — plain text, for example:
   ```json
   {"action":"step","step_id":"CharacterRequest","input":"动作：坐在地上双手向后撑着身子，双腿屈着脚踩地慢慢张开双腿；时长：4；帧率：24；分辨率：720x720"}
   ```
2. `ActionCatalog` runs automatically. The service pauses at `ActionInterpreter`. The host assistant (this workspace's agent) reads the catalog/action library and submits:
   ```json
   {"action":"step","step_id":"ActionInterpreter","input":{"interpretation": { ... }}}
   ```
   Use `examples/p003-seated-interpretation.json` as a working interpretation. It contains the required `comfort` object. A missing/invalid `comfort`, or a non-lying override with excessive torso/neck/root/pelvis values, is rejected by the current guard.

Then ActionLibrary → BaseMotion → LimbMotion → TorsoHeadMotion → ActionPlan → BlenderAnimator → FrameExporter → CharacterResult run automatically. If using DeepSeek Harness with the included skill, the assistant handles the `ActionInterpreter` pause for you.

### Comfort / gravity contract

Every interpretation must provide:

```json
"comfort": {
  "support": ["臀部", "双脚", "双手/前臂"],
  "balance": "重心落在臀部—双脚—双手/前臂支撑面内",
  "notes": "使用安全库 P003 坐姿，只调整腿部"
}
```

The host prompt requires a safe library base and natural support. For custom overrides, the guard rejects non-lying torso recline >55°, neck >45°, root z < -0.85 m, and pelvis vertical offset >0.25 m. Lying/prone root (|X| >=60°) is exempt. This is a practical guard plus host reasoning, not a full biomechanical simulation.

## Sample run

- run `f2a5b1ac-ea74-4a5b-8390-2c949a2e1f4c`
- session `bca-v16-comfort-20261229`
- user action: 坐在地上双手向后撑着身子，双腿屈着脚踩地慢慢张开双腿
- base: safe library pose **P003**; only legs override (thigh Y ±5° → ±30°, shin 40°)
- 4 s, 24 fps, 720×720, 96 frames, exactly 2 screenshots at t=0 and t=2
- sample folder: `utter-workspaces/workflows/blender_character_action/runs/f2a5b1ac-ea74-4a5b-8390-2c949a2e1f4c/`
- video: `.../media/BlenderAnimator/character_action.mp4`
- screenshots: `.../media/FrameExporter/screenshot_frames/screenshot_0001.png` and `screenshot_0002.png`

## Verification

- completed workflow version: **16**
- node tests: **75 passed** in the source workspace (dry-run, no provider/network)
- workflow `verify_workflow`: `ok: true`
- latest sample run completed successfully; all 11 nodes ran.

## Notes

- The documentation's default machine paths (`/Users/xiechuxi/...`) reflect the original workspace. Set the environment variables above after extracting elsewhere; the nodes' default action-library root is not portable.
- The workflow can be evolved/run with Utter, but never hand-edit files under `utter-workspaces/workflows/**`. Use Utter `begin_evolve` / task submissions. Copies are read-only snapshots.
- Gallery/reference images are not included; the 3D white-model poses are local approximations. The fixed white model and 73 safe poses are included; the daily action library is included; the 2-second screenshot cadence and final-only MP4+PNG contract remain.
- If you only need the finished media, use the sample run folder. If you want to run a new action, use the workflow plus the host interpretation step.
