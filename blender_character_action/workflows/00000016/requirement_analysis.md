# Requirement v15 — gravity / comfort aware pose interpretation

## Background

`blender_character_action` v14 supports host-authored per-control override curves and labels. User feedback on recent custom poses: **“构建姿势的时候要考虑到姿势在重力对人体的舒适度的问题，有些姿势看起来就不舒服，不应该那么构建需要修改一下。”** The workflow must stop producing unsupported/strained poses (e.g., hips too low, torso flattened, neck extreme, feet/arms floating) and prefer the 73 safe library poses as anchors. Utter nodes do not call LLMs, so the gravity/comfort reasoning belongs in the ActionInterpreter host step; however it must become mandatory and partially machine-checked.

## Goals

- Require an explicit `comfort` object in every ActionInterpreter interpretation: `support` (non-empty list of real contact points), `balance` (how the center of mass sits over the support base), optional `notes`.
- Instruct the host to prefer safe library base poses and small natural overrides; weigh hips/feet/hands/forearms as support; avoid collapsing the torso/neck and avoid lowering hips to seem “grounded”.
- Add a deterministic guard for custom overrides: for non-lying seated poses, total pelvis+spine recline >55°, neck >45°, root z < -0.85 m, or pelvis vertical offset >0.25 m is rejected. A lying root (|root X| >=60°) is exempt so supine/prone actions remain possible.
- Propagate `comfort` through ActionPlan into the final CharacterResult/card so the reasoning is visible.
- Preserve v13/v14 channel splitting, custom overrides/labels, 20 daily actions, 73 safe poses, 5,256 transitions, fixed white model, 2-second screenshots and final-only MP4+PNG. No provider/LLM call.

## Scope

| module | requirement | change |
| --- | --- | --- |
| ActionInterpreter | required | v3: mandatory comfort plan + gravity guard + prompt. |
| ActionPlan | required | v14: propagate comfort to final plan/card. |
| CharacterResult | required | v15: propagate comfort into result/card. |
| Other nodes | unchanged | No topology change. |

## Functional Details

### Comfort object

```json
{"comfort":{"support":["臀部","双脚","双手/前臂"],"balance":"重心落在臀部-双脚-手部支撑面内","notes":"优先使用安全库坐姿，只做小幅腿部调整"}}
```

- `support` must be a non-empty array of non-empty strings; `balance` must be non-empty. Missing/invalid comfort fails at ActionInterpreter.
- The host prompt says: gravity/comfort first; prefer a safe library base pose; keep weight over a real support base; do not flatten torso/neck; avoid extreme root heights; use natural ranges; if a pose is strained, choose a more natural base instead of forcing overrides.

### Gravity guard (overrides only)

- Overrides are checked; no-override library actions remain trusted.
- If the first root override rotation has |X| >= 60°, treat as lying/prone and skip the seated torso/neck/height limit.
- Otherwise: total `pelvis.x + spine.x` > 55° -> error; |head.x| > 45° -> error; root z < -0.85 -> error; |pelvis location z| > 0.25 -> error.
- The guard prevents the recent low-flat custom pose pattern while still allowing custom lying actions.

### Propagation

- ActionInterpreter already outputs `comfort`; ActionPlan v14 adds `comfort` (support/balance/notes) to derived and final card.
- CharacterResult v15 copies `comfort` into final derived and adds a gravity-support row.

## Node design

| node | meta_node_kind | change |
| --- | --- | --- |
| ActionInterpreter | WorkflowStepNode | v3: comfort object, guard, prompt. |
| ActionPlan | WorkflowStepNode | v14: comfort propagation. |
| CharacterResult | WorkflowStepNode | v15: comfort propagation/card. |
| Others | WorkflowStepNode | Reused unchanged. |

## Acceptance

1. Missing comfort support/balance fails.
2. Seated torso recline >55° (with overrides) fails; lying root examples pass.
3. ActionPlan/CharacterResult carry comfort to the final result/card.
4. All node tests pass offline; verify ok.
5. A re-run of the seated action uses a safe library base (P003) with a comfort plan and a natural supported pose; 96-frame MP4 + 2 screenshots still produced.
