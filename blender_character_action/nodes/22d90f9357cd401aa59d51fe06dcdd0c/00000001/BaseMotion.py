from __future__ import annotations

from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_ROTATION_CONTROLS = (
    "CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head",
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_LOCATION_CONTROLS = ("CTRL_root", "CTRL_pelvis")


def _pose(t: float, rotations: dict[str, list[float]] | None = None, locations: dict[str, list[float]] | None = None):
    return (float(t), dict(rotations or {}), dict(locations or {}))


_WALK_A = {
    "CTRL_thigh_L": [-32, 0, 0], "CTRL_shin_L": [18, 0, 0],
    "CTRL_thigh_R": [26, 0, 0], "CTRL_shin_R": [32, 0, 0],
    "CTRL_upper_arm_R": [-30, 0, 0], "CTRL_forearm_R": [-20, 0, 0],
    "CTRL_upper_arm_L": [24, 0, 0], "CTRL_forearm_L": [-12, 0, 0],
    "CTRL_spine": [4, 0, 10], "CTRL_head": [0, 0, -5],
}
_WALK_B = {
    "CTRL_thigh_R": [-32, 0, 0], "CTRL_shin_R": [18, 0, 0],
    "CTRL_thigh_L": [26, 0, 0], "CTRL_shin_L": [32, 0, 0],
    "CTRL_upper_arm_L": [-30, 0, 0], "CTRL_forearm_L": [-20, 0, 0],
    "CTRL_upper_arm_R": [24, 0, 0], "CTRL_forearm_R": [-12, 0, 0],
    "CTRL_spine": [4, 0, -10], "CTRL_head": [0, 0, 5],
}
_WALK_PASS_R = {
    "CTRL_thigh_L": [-8, 0, 0], "CTRL_shin_L": [10, 0, 0],
    "CTRL_thigh_R": [-10, 0, 0], "CTRL_shin_R": [58, 0, 0],
    "CTRL_upper_arm_R": [-8, 0, 0], "CTRL_forearm_R": [-15, 0, 0],
    "CTRL_upper_arm_L": [8, 0, 0], "CTRL_forearm_L": [-15, 0, 0],
    "CTRL_spine": [3, 0, 2], "CTRL_head": [0, 0, -2],
}
_WALK_PASS_L = {
    "CTRL_thigh_R": [-8, 0, 0], "CTRL_shin_R": [10, 0, 0],
    "CTRL_thigh_L": [-10, 0, 0], "CTRL_shin_L": [58, 0, 0],
    "CTRL_upper_arm_L": [-8, 0, 0], "CTRL_forearm_L": [-15, 0, 0],
    "CTRL_upper_arm_R": [8, 0, 0], "CTRL_forearm_R": [-15, 0, 0],
    "CTRL_spine": [3, 0, -2], "CTRL_head": [0, 0, 2],
}
_RUN_A = {
    "CTRL_thigh_L": [-54, 0, 0], "CTRL_shin_L": [48, 0, 0],
    "CTRL_thigh_R": [34, 0, 0], "CTRL_shin_R": [58, 0, 0],
    "CTRL_upper_arm_R": [-55, 0, 0], "CTRL_forearm_R": [-85, 0, 0],
    "CTRL_upper_arm_L": [45, 0, 0], "CTRL_forearm_L": [-80, 0, 0],
    "CTRL_spine": [16, 0, 6], "CTRL_head": [-6, 0, 0],
}
_RUN_B = {
    "CTRL_thigh_R": [-54, 0, 0], "CTRL_shin_R": [48, 0, 0],
    "CTRL_thigh_L": [34, 0, 0], "CTRL_shin_L": [58, 0, 0],
    "CTRL_upper_arm_L": [-55, 0, 0], "CTRL_forearm_L": [-85, 0, 0],
    "CTRL_upper_arm_R": [45, 0, 0], "CTRL_forearm_R": [-80, 0, 0],
    "CTRL_spine": [16, 0, -6], "CTRL_head": [-6, 0, 0],
}
_RUN_PASS_R = {
    "CTRL_thigh_L": [-10, 0, 0], "CTRL_shin_L": [25, 0, 0],
    "CTRL_thigh_R": [-25, 0, 0], "CTRL_shin_R": [70, 0, 0],
    "CTRL_upper_arm_R": [-25, 0, 0], "CTRL_forearm_R": [-75, 0, 0],
    "CTRL_upper_arm_L": [15, 0, 0], "CTRL_forearm_L": [-75, 0, 0],
    "CTRL_spine": [15, 0, 2], "CTRL_head": [-4, 0, 0],
}
_RUN_PASS_L = {
    "CTRL_thigh_R": [-10, 0, 0], "CTRL_shin_R": [25, 0, 0],
    "CTRL_thigh_L": [-25, 0, 0], "CTRL_shin_L": [70, 0, 0],
    "CTRL_upper_arm_L": [-25, 0, 0], "CTRL_forearm_L": [-75, 0, 0],
    "CTRL_upper_arm_R": [15, 0, 0], "CTRL_forearm_R": [-75, 0, 0],
    "CTRL_spine": [15, 0, -2], "CTRL_head": [-4, 0, 0],
}
_DANCE_A = {
    "CTRL_upper_arm_R": [-12, 100, 0], "CTRL_forearm_R": [0, 45, 0],
    "CTRL_upper_arm_L": [-12, -65, 0], "CTRL_forearm_L": [0, -35, 0],
    "CTRL_spine": [2, 10, 18], "CTRL_head": [0, -6, -10],
    "CTRL_pelvis": [0, 0, -8],
    "CTRL_thigh_L": [-20, 0, 0], "CTRL_shin_L": [28, 0, 0],
    "CTRL_thigh_R": [6, 0, 0], "CTRL_shin_R": [8, 0, 0],
}
_DANCE_B = {
    "CTRL_upper_arm_L": [-12, -100, 0], "CTRL_forearm_L": [0, -45, 0],
    "CTRL_upper_arm_R": [-12, 65, 0], "CTRL_forearm_R": [0, 35, 0],
    "CTRL_spine": [2, -10, -18], "CTRL_head": [0, 6, 10],
    "CTRL_pelvis": [0, 0, 8],
    "CTRL_thigh_R": [-20, 0, 0], "CTRL_shin_R": [28, 0, 0],
    "CTRL_thigh_L": [6, 0, 0], "CTRL_shin_L": [8, 0, 0],
}
_DANCE_MID = {
    "CTRL_upper_arm_R": [-8, 55, 0], "CTRL_forearm_R": [0, 20, 0],
    "CTRL_upper_arm_L": [-8, -55, 0], "CTRL_forearm_L": [0, -20, 0],
    "CTRL_spine": [0, 0, 0], "CTRL_head": [0, 0, 0],
    "CTRL_pelvis": [0, 0, 0],
    "CTRL_thigh_L": [-5, 0, 0], "CTRL_shin_L": [12, 0, 0],
    "CTRL_thigh_R": [-5, 0, 0], "CTRL_shin_R": [12, 0, 0],
}

_KNEEL_SWAY_BASE = {
    "CTRL_shin_R": [88, 0, 0], "CTRL_shin_L": [88, 0, 0],
    "CTRL_spine": [58, 0, 0], "CTRL_head": [12, 0, 0],
    "CTRL_upper_arm_R": [-45, 8, 0], "CTRL_forearm_R": [-38, 0, 0],
    "CTRL_upper_arm_L": [-45, -8, 0], "CTRL_forearm_L": [-38, 0, 0],
}
_KNEEL_SWAY_R = {
    **_KNEEL_SWAY_BASE,
    "CTRL_pelvis": [-3, 12, 0], "CTRL_spine": [62, 26, 4], "CTRL_head": [8, -6, 0],
    "CTRL_upper_arm_R": [-40, 8, 0], "CTRL_forearm_R": [-35, 0, 0],
    "CTRL_upper_arm_L": [-72, -5, 0], "CTRL_forearm_L": [-12, 0, 0],
}
_KNEEL_SWAY_L = {
    **_KNEEL_SWAY_BASE,
    "CTRL_pelvis": [-3, -12, 0], "CTRL_spine": [62, -26, -4], "CTRL_head": [8, 6, 0],
    "CTRL_upper_arm_R": [-72, 5, 0], "CTRL_forearm_R": [-12, 0, 0],
    "CTRL_upper_arm_L": [-40, -8, 0], "CTRL_forearm_L": [-35, 0, 0],
}

_SEIZA_SWAY = {
    "CTRL_thigh_R": [-20, 8, 0], "CTRL_thigh_L": [-20, -8, 0],
    "CTRL_shin_R": [90, 0, 0], "CTRL_shin_L": [90, 0, 0],
    "CTRL_foot_R": [80, 0, 0], "CTRL_foot_L": [80, 0, 0],
    "CTRL_spine": [5, 4, 0], "CTRL_head": [2, -2, 0],
    "CTRL_upper_arm_R": [-34, 10, 0], "CTRL_forearm_R": [-60, 0, 0],
    "CTRL_upper_arm_L": [-34, -10, 0], "CTRL_forearm_L": [-60, 0, 0],
}
_SEIZA_SWAY_L = {
    "CTRL_thigh_R": [-20, 8, 0], "CTRL_thigh_L": [-20, -8, 0],
    "CTRL_shin_R": [90, 0, 0], "CTRL_shin_L": [90, 0, 0],
    "CTRL_foot_R": [80, 0, 0], "CTRL_foot_L": [80, 0, 0],
    "CTRL_spine": [5, -4, 0], "CTRL_head": [2, 2, 0],
    "CTRL_upper_arm_R": [-34, 10, 0], "CTRL_forearm_R": [-60, 0, 0],
    "CTRL_upper_arm_L": [-34, -10, 0], "CTRL_forearm_L": [-60, 0, 0],
}
_SEIZA_BASE = {
    "CTRL_thigh_R": [-20, 8, 0], "CTRL_thigh_L": [-20, -8, 0],
    "CTRL_shin_R": [90, 0, 0], "CTRL_shin_L": [90, 0, 0],
    "CTRL_foot_R": [80, 0, 0], "CTRL_foot_L": [80, 0, 0],
    "CTRL_spine": [5, 0, 0], "CTRL_head": [2, 0, 0],
    "CTRL_upper_arm_R": [-34, 10, 0], "CTRL_forearm_R": [-60, 0, 0],
    "CTRL_upper_arm_L": [-34, -10, 0], "CTRL_forearm_L": [-60, 0, 0],
}

_LIE_OPEN_BASE = {
    "CTRL_root": [-90, 0, 0],
    "CTRL_thigh_R": [0, 20, 0], "CTRL_thigh_L": [0, -20, 0],
    "CTRL_shin_R": [0, 0, 0], "CTRL_shin_L": [0, 0, 0],
    "CTRL_foot_R": [0, 0, 0], "CTRL_foot_L": [0, 0, 0],
    "CTRL_spine": [0, 0, 0], "CTRL_head": [0, 0, 0],
    "CTRL_upper_arm_R": [0, 0, 0], "CTRL_upper_arm_L": [0, 0, 0],
    "CTRL_forearm_R": [0, 0, 0], "CTRL_forearm_L": [0, 0, 0],
}

_PRESET_SPECS: dict[str, dict[str, Any]] = {
    "idle": {
        "label": "待机", "description": "轻微呼吸与重心摆动。", "seconds": 4.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.25, {"CTRL_spine": [1.5, 0, 0], "CTRL_head": [0, 1, 0]}, {"CTRL_pelvis": [0, 0, 0.012]}),
            _pose(0.50),
            _pose(0.75, {"CTRL_spine": [1.0, 0, 0], "CTRL_head": [0, -1, 0]}, {"CTRL_pelvis": [0, 0, 0.006]}),
            _pose(1.00),
        ],
    },
    "wave": {
        "label": "挥手", "description": "缓慢抬起右手挥动，肩膀、另一只手臂、躯干和腿部自然跟随。", "seconds": 4.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.12, {
                "CTRL_upper_arm_R": [-4, 22, 0], "CTRL_forearm_R": [-6, 0, 0], "CTRL_hand_R": [0, 0, 0],
                "CTRL_upper_arm_L": [0, -2, 0], "CTRL_forearm_L": [0, -1, 0],
                "CTRL_spine": [1, -0.5, 0.8], "CTRL_head": [0, -0.5, 1],
                "CTRL_thigh_R": [-0.5, 0, 0], "CTRL_shin_R": [1, 0, 0],
                "CTRL_thigh_L": [-0.5, 0, 0], "CTRL_shin_L": [1, 0, 0],
            }, {"CTRL_pelvis": [0.002, 0, -0.002]}),
            _pose(0.28, {
                "CTRL_upper_arm_R": [-8, 78, 0], "CTRL_forearm_R": [-5, 20, 0], "CTRL_hand_R": [0, 4, 0],
                "CTRL_upper_arm_L": [0, -6, 0], "CTRL_forearm_L": [-1, -3, 0],
                "CTRL_spine": [1, -2, -2], "CTRL_head": [0, -1.2, -3],
                "CTRL_thigh_R": [-1.2, 0, 0], "CTRL_shin_R": [3, 0, 0],
                "CTRL_thigh_L": [-1, 0, 0], "CTRL_shin_L": [2.5, 0, 0],
            }, {"CTRL_pelvis": [0.006, 0, -0.005]}),
            _pose(0.40, {
                "CTRL_upper_arm_R": [-8, 92, 0], "CTRL_forearm_R": [-4, 56, 0], "CTRL_hand_R": [0, 10, 0],
                "CTRL_upper_arm_L": [0, -8, 0], "CTRL_forearm_L": [-2, -5, 0],
                "CTRL_spine": [1.5, -2.8, -3], "CTRL_head": [0, -1.5, -5],
                "CTRL_thigh_R": [-2, 0, 0], "CTRL_shin_R": [5, 0, 0],
                "CTRL_thigh_L": [-1.5, 0, 0], "CTRL_shin_L": [4, 0, 0],
            }, {"CTRL_pelvis": [0.009, 0, -0.007]}),
            _pose(0.52, {
                "CTRL_upper_arm_R": [-8, 92, 0], "CTRL_forearm_R": [-4, 28, 0], "CTRL_hand_R": [0, -8, 0],
                "CTRL_upper_arm_L": [0, -8, 0], "CTRL_forearm_L": [-2, -5, 0],
                "CTRL_spine": [1.5, -3, -2.5], "CTRL_head": [0, -1.6, -4.5],
                "CTRL_thigh_R": [-2, 0, 0], "CTRL_shin_R": [5, 0, 0],
                "CTRL_thigh_L": [-1.5, 0, 0], "CTRL_shin_L": [4, 0, 0],
            }, {"CTRL_pelvis": [0.009, 0, -0.007]}),
            _pose(0.64, {
                "CTRL_upper_arm_R": [-8, 92, 0], "CTRL_forearm_R": [-4, 52, 0], "CTRL_hand_R": [0, 8, 0],
                "CTRL_upper_arm_L": [0, -7, 0], "CTRL_forearm_L": [-2, -4, 0],
                "CTRL_spine": [1.2, -2.6, -2], "CTRL_head": [0, -1.4, -4],
                "CTRL_thigh_R": [-1.8, 0, 0], "CTRL_shin_R": [4.5, 0, 0],
                "CTRL_thigh_L": [-1.3, 0, 0], "CTRL_shin_L": [3.5, 0, 0],
            }, {"CTRL_pelvis": [0.008, 0, -0.006]}),
            _pose(0.76, {
                "CTRL_upper_arm_R": [-6, 80, 0], "CTRL_forearm_R": [-5, 20, 0], "CTRL_hand_R": [0, 2, 0],
                "CTRL_upper_arm_L": [0, -5, 0], "CTRL_forearm_L": [-1, -3, 0],
                "CTRL_spine": [1, -1.8, -1.5], "CTRL_head": [0, -1, -2.5],
                "CTRL_thigh_R": [-1.2, 0, 0], "CTRL_shin_R": [3, 0, 0],
                "CTRL_thigh_L": [-0.8, 0, 0], "CTRL_shin_L": [2, 0, 0],
            }, {"CTRL_pelvis": [0.005, 0, -0.004]}),
            _pose(0.88, {
                "CTRL_upper_arm_R": [-3, 34, 0], "CTRL_forearm_R": [-6, 2, 0], "CTRL_hand_R": [0, 0, 0],
                "CTRL_upper_arm_L": [0, -2, 0], "CTRL_forearm_L": [0, -1, 0],
                "CTRL_spine": [0.5, -0.7, -0.5], "CTRL_head": [0, -0.4, -1],
                "CTRL_thigh_R": [-0.5, 0, 0], "CTRL_shin_R": [1, 0, 0],
                "CTRL_thigh_L": [-0.4, 0, 0], "CTRL_shin_L": [0.8, 0, 0],
            }, {"CTRL_pelvis": [0.002, 0, -0.002]}),
            _pose(0.95, {
                "CTRL_upper_arm_R": [-1, 8, 0], "CTRL_forearm_R": [0, 0, 0], "CTRL_hand_R": [0, 0, 0],
                "CTRL_upper_arm_L": [0, -0.5, 0],
            }, {"CTRL_pelvis": [0.001, 0, -0.001]}),
            _pose(1.00),
        ],
    },
    "walk": {
        "label": "走路", "description": "原地摆臂迈步的行走循环。", "seconds": 1.2, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00, _WALK_A, {"CTRL_pelvis": [0, 0, 0.025]}),
            _pose(0.25, _WALK_PASS_R, {"CTRL_pelvis": [0, 0, 0.05]}),
            _pose(0.50, _WALK_B, {"CTRL_pelvis": [0, 0, 0.025]}),
            _pose(0.75, _WALK_PASS_L, {"CTRL_pelvis": [0, 0, 0.05]}),
            _pose(1.00, _WALK_A, {"CTRL_pelvis": [0, 0, 0.025]}),
        ],
    },
    "run": {
        "label": "跑步", "description": "前倾、摆臂并抬膝的跑步循环。", "seconds": 0.7, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00, _RUN_A, {"CTRL_pelvis": [0, 0, 0.02]}),
            _pose(0.25, _RUN_PASS_R, {"CTRL_pelvis": [0, 0, 0.10]}),
            _pose(0.50, _RUN_B, {"CTRL_pelvis": [0, 0, 0.02]}),
            _pose(0.75, _RUN_PASS_L, {"CTRL_pelvis": [0, 0, 0.10]}),
            _pose(1.00, _RUN_A, {"CTRL_pelvis": [0, 0, 0.02]}),
        ],
    },
    "jump": {
        "label": "跳跃", "description": "下蹲蓄力、起跳、腾空和落地循环。", "seconds": 1.6, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.10, {"CTRL_thigh_L": [-30, 0, 0], "CTRL_shin_L": [65, 0, 0], "CTRL_thigh_R": [-30, 0, 0], "CTRL_shin_R": [65, 0, 0], "CTRL_spine": [15, 0, 0], "CTRL_head": [6, 0, 0], "CTRL_upper_arm_R": [20, 0, 0], "CTRL_upper_arm_L": [20, 0, 0], "CTRL_forearm_R": [-20, 0, 0], "CTRL_forearm_L": [-20, 0, 0]}, {"CTRL_root": [0, 0, -0.10]}),
            _pose(0.26, {"CTRL_thigh_L": [-5, 0, 0], "CTRL_shin_L": [15, 0, 0], "CTRL_thigh_R": [-5, 0, 0], "CTRL_shin_R": [15, 0, 0], "CTRL_upper_arm_R": [-10, 70, 0], "CTRL_upper_arm_L": [-10, -70, 0], "CTRL_forearm_R": [0, 20, 0], "CTRL_forearm_L": [0, -20, 0], "CTRL_spine": [5, 0, 0]}, {"CTRL_root": [0, 0, 0.04]}),
            _pose(0.46, {"CTRL_thigh_L": [-34, 0, 0], "CTRL_shin_L": [62, 0, 0], "CTRL_thigh_R": [-34, 0, 0], "CTRL_shin_R": [62, 0, 0], "CTRL_upper_arm_R": [-10, 100, 0], "CTRL_upper_arm_L": [-10, -100, 0], "CTRL_forearm_R": [0, 25, 0], "CTRL_forearm_L": [0, -25, 0], "CTRL_spine": [8, 0, 0]}, {"CTRL_root": [0, 0, 0.34]}),
            _pose(0.66, {"CTRL_thigh_L": [-25, 0, 0], "CTRL_shin_L": [50, 0, 0], "CTRL_thigh_R": [-25, 0, 0], "CTRL_shin_R": [50, 0, 0], "CTRL_upper_arm_R": [-10, 75, 0], "CTRL_upper_arm_L": [-10, -75, 0], "CTRL_forearm_R": [0, 20, 0], "CTRL_forearm_L": [0, -20, 0], "CTRL_spine": [8, 0, 0]}, {"CTRL_root": [0, 0, 0.14]}),
            _pose(0.82, {"CTRL_thigh_L": [-30, 0, 0], "CTRL_shin_L": [65, 0, 0], "CTRL_thigh_R": [-30, 0, 0], "CTRL_shin_R": [65, 0, 0], "CTRL_upper_arm_R": [15, 0, 0], "CTRL_upper_arm_L": [15, 0, 0], "CTRL_forearm_R": [-20, 0, 0], "CTRL_forearm_L": [-20, 0, 0], "CTRL_spine": [14, 0, 0]}, {"CTRL_root": [0, 0, -0.08]}),
            _pose(0.93, {"CTRL_thigh_L": [-8, 0, 0], "CTRL_shin_L": [18, 0, 0], "CTRL_thigh_R": [-8, 0, 0], "CTRL_shin_R": [18, 0, 0], "CTRL_spine": [3, 0, 0]}, {"CTRL_root": [0, 0, -0.01]}),
            _pose(1.00),
        ],
    },
    "bow": {
        "label": "鞠躬", "description": "上身向前鞠躬并恢复。", "seconds": 2.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.15, {"CTRL_spine": [12, 0, 0], "CTRL_head": [4, 0, 0], "CTRL_upper_arm_R": [5, 0, 0], "CTRL_upper_arm_L": [5, 0, 0]}),
            _pose(0.35, {"CTRL_spine": [46, 0, 0], "CTRL_head": [12, 0, 0], "CTRL_upper_arm_R": [8, 0, 0], "CTRL_upper_arm_L": [8, 0, 0]}),
            _pose(0.55, {"CTRL_spine": [46, 0, 0], "CTRL_head": [12, 0, 0], "CTRL_upper_arm_R": [8, 0, 0], "CTRL_upper_arm_L": [8, 0, 0]}),
            _pose(0.75, {"CTRL_spine": [20, 0, 0], "CTRL_head": [5, 0, 0], "CTRL_upper_arm_R": [3, 0, 0], "CTRL_upper_arm_L": [3, 0, 0]}),
            _pose(1.00),
        ],
    },
    "turn": {
        "label": "转身", "description": "原地绕竖轴旋转 360 度。", "seconds": 2.0, "single_cycle": True,
        "needs_seat": False, "frames": [
            _pose(0.00, {"CTRL_root": [0, 0, 0]}),
            _pose(0.25, {"CTRL_root": [0, 0, 90]}),
            _pose(0.50, {"CTRL_root": [0, 0, 180]}),
            _pose(0.75, {"CTRL_root": [0, 0, 270]}),
            _pose(1.00, {"CTRL_root": [0, 0, 360]}),
        ],
    },
    "sit": {
        "label": "坐下", "description": "下蹲坐到凳子上、稍作停留后起身。", "seconds": 4.0, "single_cycle": True,
        "needs_seat": True, "frames": [
            _pose(0.00),
            _pose(0.18, {"CTRL_thigh_L": [-25, 0, 0], "CTRL_shin_L": [40, 0, 0], "CTRL_thigh_R": [-25, 0, 0], "CTRL_shin_R": [40, 0, 0], "CTRL_spine": [8, 0, 0], "CTRL_upper_arm_R": [-5, 0, 0], "CTRL_upper_arm_L": [-5, 0, 0]}, {"CTRL_root": [0, 0, -0.05]}),
            _pose(0.32, {"CTRL_thigh_L": [-84, 0, 0], "CTRL_shin_L": [84, 0, 0], "CTRL_thigh_R": [-84, 0, 0], "CTRL_shin_R": [84, 0, 0], "CTRL_spine": [5, 0, 0], "CTRL_upper_arm_R": [-10, 12, 0], "CTRL_upper_arm_L": [-10, -12, 0], "CTRL_forearm_R": [-42, 0, 0], "CTRL_forearm_L": [-42, 0, 0]}, {"CTRL_root": [0, 0, -0.42]}),
            _pose(0.68, {"CTRL_thigh_L": [-84, 0, 0], "CTRL_shin_L": [84, 0, 0], "CTRL_thigh_R": [-84, 0, 0], "CTRL_shin_R": [84, 0, 0], "CTRL_spine": [5, 0, 0], "CTRL_upper_arm_R": [-10, 12, 0], "CTRL_upper_arm_L": [-10, -12, 0], "CTRL_forearm_R": [-42, 0, 0], "CTRL_forearm_L": [-42, 0, 0]}, {"CTRL_root": [0, 0, -0.42]}),
            _pose(0.80, {"CTRL_thigh_L": [-30, 0, 0], "CTRL_shin_L": [45, 0, 0], "CTRL_thigh_R": [-30, 0, 0], "CTRL_shin_R": [45, 0, 0], "CTRL_spine": [10, 0, 0], "CTRL_upper_arm_R": [-5, 0, 0], "CTRL_upper_arm_L": [-5, 0, 0]}, {"CTRL_root": [0, 0, -0.10]}),
            _pose(0.90, {"CTRL_thigh_L": [-8, 0, 0], "CTRL_shin_L": [16, 0, 0], "CTRL_thigh_R": [-8, 0, 0], "CTRL_shin_R": [16, 0, 0]}, {"CTRL_root": [0, 0, -0.01]}),
            _pose(1.00),
        ],
    },
    "kneel_sit": {
        "label": "跪坐", "description": "双膝并拢跪坐在地上，小腿向后收在身下，上身轻微呼吸摆动。", "seconds": 4.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00, _SEIZA_BASE, {"CTRL_root": [0, 0, -0.30]}),
            _pose(0.25, _SEIZA_SWAY, {"CTRL_root": [0.005, 0, -0.30]}),
            _pose(0.50, _SEIZA_BASE, {"CTRL_root": [0, 0, -0.30]}),
            _pose(0.75, _SEIZA_SWAY_L, {"CTRL_root": [-0.005, 0, -0.30]}),
            _pose(1.00, _SEIZA_BASE, {"CTRL_root": [0, 0, -0.30]}),
        ],
    },
    "lie_open": {
        "label": "躺地张开双腿", "description": "仰卧在地上，双腿向两侧自然张开，呼吸轻微起伏。", "seconds": 4.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00, _LIE_OPEN_BASE, {"CTRL_root": [0, 0, 0.2]}),
            _pose(0.25, {**_LIE_OPEN_BASE, "CTRL_thigh_R": [0, 22, 0], "CTRL_thigh_L": [0, -22, 0]}, {"CTRL_root": [0, 0, 0.2]}),
            _pose(0.50, _LIE_OPEN_BASE, {"CTRL_root": [0, 0, 0.2]}),
            _pose(0.75, {**_LIE_OPEN_BASE, "CTRL_thigh_R": [0, 22, 0], "CTRL_thigh_L": [0, -22, 0]}, {"CTRL_root": [0, 0, 0.2]}),
            _pose(1.00, _LIE_OPEN_BASE, {"CTRL_root": [0, 0, 0.2]}),
        ],
    },
    "dance": {
        "label": "跳舞", "description": "左右摆动髋部并交替抬臂的舞蹈循环。", "seconds": 2.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00, _DANCE_A, {"CTRL_pelvis": [0.03, 0, 0.01]}),
            _pose(0.25, _DANCE_MID, {"CTRL_pelvis": [0, 0, 0.05]}),
            _pose(0.50, _DANCE_B, {"CTRL_pelvis": [-0.03, 0, 0.01]}),
            _pose(0.75, _DANCE_MID, {"CTRL_pelvis": [0, 0, 0.05]}),
            _pose(1.00, _DANCE_A, {"CTRL_pelvis": [0.03, 0, 0.01]}),
        ],
    },
    "kneel_sway": {
        "label": "卧跪晃动", "description": "双膝跪地、上身伏低，髋部与上身缓慢左右晃动。", "seconds": 4.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00, _KNEEL_SWAY_R, {"CTRL_root": [-0.10, 0, -0.48]}),
            _pose(0.25, _KNEEL_SWAY_BASE, {"CTRL_root": [0, 0, -0.48]}),
            _pose(0.50, _KNEEL_SWAY_L, {"CTRL_root": [0.10, 0, -0.48]}),
            _pose(0.75, _KNEEL_SWAY_BASE, {"CTRL_root": [0, 0, -0.48]}),
            _pose(1.00, _KNEEL_SWAY_R, {"CTRL_root": [-0.10, 0, -0.48]}),
        ],
    },
    "punch": {
        "label": "出拳", "description": "收拳蓄力后向前出右拳，再收回。", "seconds": 1.2, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.15, {"CTRL_upper_arm_R": [30, 0, 0], "CTRL_forearm_R": [-95, 0, 0], "CTRL_upper_arm_L": [-25, 0, 0], "CTRL_forearm_L": [-40, 0, 0], "CTRL_spine": [0, 0, -15], "CTRL_head": [0, 0, -8], "CTRL_thigh_L": [-10, 0, 0], "CTRL_shin_L": [18, 0, 0]}),
            _pose(0.35, {"CTRL_upper_arm_R": [-95, 0, 0], "CTRL_forearm_R": [0, 0, 0], "CTRL_upper_arm_L": [5, 0, 0], "CTRL_forearm_L": [-60, 0, 0], "CTRL_spine": [3, 0, 20], "CTRL_head": [0, 0, -4], "CTRL_thigh_L": [-10, 0, 0], "CTRL_shin_L": [18, 0, 0]}),
            _pose(0.50, {"CTRL_upper_arm_R": [-95, 0, 0], "CTRL_forearm_R": [0, 0, 0], "CTRL_upper_arm_L": [5, 0, 0], "CTRL_forearm_L": [-60, 0, 0], "CTRL_spine": [3, 0, 20], "CTRL_head": [0, 0, -4], "CTRL_thigh_L": [-10, 0, 0], "CTRL_shin_L": [18, 0, 0]}),
            _pose(0.70, {"CTRL_upper_arm_R": [-40, 0, 0], "CTRL_forearm_R": [-80, 0, 0], "CTRL_upper_arm_L": [-10, 0, 0], "CTRL_forearm_L": [-50, 0, 0], "CTRL_spine": [1, 0, 8], "CTRL_head": [0, 0, -2], "CTRL_thigh_L": [-5, 0, 0], "CTRL_shin_L": [10, 0, 0]}),
            _pose(1.00),
        ],
    },
    "kick": {
        "label": "踢腿", "description": "抬右膝并向前踢腿，再收回。", "seconds": 1.4, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.20, {"CTRL_thigh_R": [-65, 0, 0], "CTRL_shin_R": [85, 0, 0], "CTRL_upper_arm_R": [-10, 35, 0], "CTRL_upper_arm_L": [-10, -35, 0], "CTRL_spine": [-2, 0, 0]}),
            _pose(0.42, {"CTRL_thigh_R": [-88, 0, 0], "CTRL_shin_R": [15, 0, 0], "CTRL_upper_arm_R": [-10, 45, 0], "CTRL_upper_arm_L": [-10, -45, 0], "CTRL_spine": [-8, 0, 0], "CTRL_head": [4, 0, 0]}),
            _pose(0.58, {"CTRL_thigh_R": [-88, 0, 0], "CTRL_shin_R": [15, 0, 0], "CTRL_upper_arm_R": [-10, 45, 0], "CTRL_upper_arm_L": [-10, -45, 0], "CTRL_spine": [-8, 0, 0], "CTRL_head": [4, 0, 0]}),
            _pose(0.78, {"CTRL_thigh_R": [-30, 0, 0], "CTRL_shin_R": [55, 0, 0], "CTRL_upper_arm_R": [-5, 20, 0], "CTRL_upper_arm_L": [-5, -20, 0], "CTRL_spine": [-3, 0, 0]}),
            _pose(1.00),
        ],
    },
    "clap": {
        "label": "鼓掌", "description": "双手在胸前合拢、分开的鼓掌循环。", "seconds": 1.2, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.15, {"CTRL_upper_arm_R": [-62, 0, 14], "CTRL_upper_arm_L": [-62, 0, -14], "CTRL_forearm_R": [-15, 0, 0], "CTRL_forearm_L": [-15, 0, 0], "CTRL_spine": [3, 0, 0]}),
            _pose(0.32, {"CTRL_upper_arm_R": [-72, 0, 22], "CTRL_upper_arm_L": [-72, 0, -22], "CTRL_forearm_R": [-15, 0, 0], "CTRL_forearm_L": [-15, 0, 0], "CTRL_spine": [3, 0, 0]}),
            _pose(0.44, {"CTRL_upper_arm_R": [-72, 0, 14], "CTRL_upper_arm_L": [-72, 0, -14], "CTRL_forearm_R": [-15, 0, 0], "CTRL_forearm_L": [-15, 0, 0], "CTRL_spine": [3, 0, 0]}),
            _pose(0.56, {"CTRL_upper_arm_R": [-72, 0, 22], "CTRL_upper_arm_L": [-72, 0, -22], "CTRL_forearm_R": [-15, 0, 0], "CTRL_forearm_L": [-15, 0, 0], "CTRL_spine": [3, 0, 0]}),
            _pose(0.68, {"CTRL_upper_arm_R": [-72, 0, 14], "CTRL_upper_arm_L": [-72, 0, -14], "CTRL_forearm_R": [-15, 0, 0], "CTRL_forearm_L": [-15, 0, 0], "CTRL_spine": [3, 0, 0]}),
            _pose(0.80, {"CTRL_upper_arm_R": [-72, 0, 22], "CTRL_upper_arm_L": [-72, 0, -22], "CTRL_forearm_R": [-15, 0, 0], "CTRL_forearm_L": [-15, 0, 0], "CTRL_spine": [3, 0, 0]}),
            _pose(0.90, {"CTRL_upper_arm_R": [-30, 0, 10], "CTRL_upper_arm_L": [-30, 0, -10], "CTRL_forearm_R": [-10, 0, 0], "CTRL_forearm_L": [-10, 0, 0], "CTRL_spine": [2, 0, 0]}),
            _pose(1.00),
        ],
    },
    "point": {
        "label": "指向", "description": "抬起右臂指向前方并转头注视。", "seconds": 2.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.15, {"CTRL_upper_arm_R": [-55, 15, 0], "CTRL_forearm_R": [-15, 0, 0], "CTRL_spine": [0, 0, -4]}),
            _pose(0.30, {"CTRL_upper_arm_R": [-85, 5, 0], "CTRL_forearm_R": [-3, 0, 0], "CTRL_spine": [0, 0, -10], "CTRL_head": [0, 0, -18]}),
            _pose(0.65, {"CTRL_upper_arm_R": [-85, 5, 0], "CTRL_forearm_R": [-3, 0, 0], "CTRL_spine": [0, 0, -10], "CTRL_head": [0, 0, -18]}),
            _pose(0.80, {"CTRL_upper_arm_R": [-45, 10, 0], "CTRL_forearm_R": [-10, 0, 0], "CTRL_spine": [0, 0, -4], "CTRL_head": [0, 0, -6]}),
            _pose(1.00),
        ],
    },
    "nod": {
        "label": "点头", "description": "上下点头两次。", "seconds": 1.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.20, {"CTRL_head": [18, 0, 0]}),
            _pose(0.40),
            _pose(0.60, {"CTRL_head": [18, 0, 0]}),
            _pose(0.80),
            _pose(1.00),
        ],
    },
    "shake_head": {
        "label": "摇头", "description": "左右摇头。", "seconds": 1.2, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.20, {"CTRL_head": [0, 0, -22]}),
            _pose(0.40),
            _pose(0.60, {"CTRL_head": [0, 0, 22]}),
            _pose(0.80),
            _pose(1.00),
        ],
    },
    "shrug": {
        "label": "耸肩", "description": "双肩抬起、摊开双手。", "seconds": 1.5, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.20, {"CTRL_upper_arm_R": [-20, 42, 0], "CTRL_forearm_R": [-55, 0, 0], "CTRL_upper_arm_L": [-20, -42, 0], "CTRL_forearm_L": [-55, 0, 0], "CTRL_head": [0, 8, 0]}),
            _pose(0.60, {"CTRL_upper_arm_R": [-20, 42, 0], "CTRL_forearm_R": [-55, 0, 0], "CTRL_upper_arm_L": [-20, -42, 0], "CTRL_forearm_L": [-55, 0, 0], "CTRL_head": [0, 8, 0]}),
            _pose(0.80, {"CTRL_upper_arm_R": [-10, 20, 0], "CTRL_forearm_R": [-25, 0, 0], "CTRL_upper_arm_L": [-10, -20, 0], "CTRL_forearm_L": [-25, 0, 0], "CTRL_head": [0, 4, 0]}),
            _pose(1.00),
        ],
    },
    "cheer": {
        "label": "欢呼", "description": "双臂高举并欢呼。", "seconds": 2.0, "single_cycle": False,
        "needs_seat": False, "frames": [
            _pose(0.00),
            _pose(0.18, {"CTRL_upper_arm_R": [-10, 118, 0], "CTRL_forearm_R": [0, 25, 0], "CTRL_upper_arm_L": [-10, -118, 0], "CTRL_forearm_L": [0, -25, 0], "CTRL_spine": [-4, 0, 0], "CTRL_head": [-8, 0, 0]}, {"CTRL_root": [0, 0, 0.06]}),
            _pose(0.42, {"CTRL_upper_arm_R": [-10, 124, 0], "CTRL_forearm_R": [0, 30, 0], "CTRL_upper_arm_L": [-10, -124, 0], "CTRL_forearm_L": [0, -30, 0], "CTRL_spine": [-4, 0, 0], "CTRL_head": [-8, 0, 0]}, {"CTRL_root": [0, 0, 0.02]}),
            _pose(0.65, {"CTRL_upper_arm_R": [-10, 118, 0], "CTRL_forearm_R": [0, 25, 0], "CTRL_upper_arm_L": [-10, -118, 0], "CTRL_forearm_L": [0, -25, 0], "CTRL_spine": [-4, 0, 0], "CTRL_head": [-8, 0, 0]}, {"CTRL_root": [0, 0, 0.06]}),
            _pose(0.82, {"CTRL_upper_arm_R": [-5, 55, 0], "CTRL_forearm_R": [0, 10, 0], "CTRL_upper_arm_L": [-5, -55, 0], "CTRL_forearm_L": [0, -10, 0], "CTRL_spine": [0, 0, 0]}, {"CTRL_root": [0, 0, 0.01]}),
            _pose(1.00),
        ],
    },
}
_PRESET_ALIASES = {
    "idle": "idle", "待机": "idle", "站立": "idle",
    "wave": "wave", "挥手": "wave", "挥手打招呼": "wave", "招手": "wave",
    "walk": "walk", "走路": "walk", "行走": "walk", "步行": "walk",
    "run": "run", "跑步": "run", "奔跑": "run",
    "jump": "jump", "跳跃": "jump", "跳": "jump",
    "bow": "bow", "鞠躬": "bow",
    "turn": "turn", "转身": "turn", "旋转": "turn",
    "sit": "sit", "坐下": "sit", "坐": "sit", "坐姿": "sit",
    "dance": "dance", "跳舞": "dance", "舞蹈": "dance",
    "lie_open": "lie_open", "躺在地上张开双腿": "lie_open", "躺地张开双腿": "lie_open",
    "仰卧张开双腿": "lie_open", "躺在地上分腿": "lie_open", "lying_open_legs": "lie_open",
    "kneel_sit": "kneel_sit", "跪坐": "kneel_sit", "跪坐在地上": "kneel_sit",
    "seiza": "kneel_sit", "正坐": "kneel_sit",
    "kneel_sway": "kneel_sway", "卧跪晃动": "kneel_sway", "卧跪在地上晃动": "kneel_sway",
    "卧跪在地上左右晃动": "kneel_sway", "跪地晃动": "kneel_sway", "ground_sway": "kneel_sway",
    "punch": "punch", "出拳": "punch", "打拳": "punch", "冲拳": "punch",
    "kick": "kick", "踢腿": "kick", "踢": "kick",
    "clap": "clap", "鼓掌": "clap", "拍手": "clap",
    "point": "point", "指向": "point", "指": "point",
    "nod": "nod", "点头": "nod",
    "shake_head": "shake_head", "摇头": "shake_head",
    "shrug": "shrug", "耸肩": "shrug",
    "cheer": "cheer", "欢呼": "cheer", "庆祝": "cheer",
}


def _empty_rotations() -> dict[str, list[float]]:
    return {name: [0.0, 0.0, 0.0] for name in _ROTATION_CONTROLS}


def _empty_locations() -> dict[str, list[float]]:
    return {name: [0.0, 0.0, 0.0] for name in _LOCATION_CONTROLS}


def _validate_triple(value: Any, label: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{label} 必须是包含 3 个数字的数组。")
    result: list[float] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError(f"{label} 必须是包含 3 个数字的数组。")
        result.append(round(float(item), 3))
    return result


def _fill_rotations(raw: Any) -> dict[str, list[float]]:
    values = _empty_rotations()
    if raw is None:
        return values
    if not isinstance(raw, dict):
        raise ValueError("rotations 必须是对象，键为控制节点名、值为 [x, y, z] 角度。")
    for name, value in raw.items():
        if name not in _ROTATION_CONTROLS:
            raise ValueError(f"未知动作控制节点 rotation：{name}。允许的控制节点：{', '.join(_ROTATION_CONTROLS)}。")
        values[name] = _validate_triple(value, f"rotations.{name}")
    return values


def _fill_locations(raw: Any) -> dict[str, list[float]]:
    values = _empty_locations()
    if raw is None:
        return values
    if not isinstance(raw, dict):
        raise ValueError("locations 必须是对象，键为 CTRL_root/CTRL_pelvis，值为 [x, y, z] 米偏移。")
    for name, value in raw.items():
        if name not in _LOCATION_CONTROLS:
            raise ValueError(f"未知地点控制节点 location：{name}。仅允许：{', '.join(_LOCATION_CONTROLS)}。")
        values[name] = _validate_triple(value, f"locations.{name}")
    return values


def _canonical_preset(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("plan.preset 必须是字符串。")
    key = value.strip().casefold()
    if not key or key == "custom":
        return None
    canonical = _PRESET_ALIASES.get(key)
    if canonical is None:
        raise ValueError(
            f"未知动作预设 {value!r}。支持：{', '.join(_PRESET_SPECS)}。"
        )
    return canonical


def _cycles_for(spec: dict[str, Any], seconds: float) -> int:
    if spec["single_cycle"]:
        return 1
    return max(1, int(seconds / float(spec["seconds"]) + 0.5))


def _preset_entries(preset: str, seconds: float, offset: float = 0.0) -> list[tuple[float, dict[str, Any], dict[str, Any]]]:
    spec = _PRESET_SPECS[preset]
    cycles = _cycles_for(spec, seconds)
    cycle_seconds = seconds / cycles
    entries: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
    for cycle in range(cycles):
        for t, rotations, locations in spec["frames"]:
            entries.append((offset + cycle * cycle_seconds + t * cycle_seconds, rotations, locations))
    return entries


def _finalize(entries, fps: int, frame_count: int) -> list[dict[str, Any]]:
    by_frame: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {}
    for raw_time, rotations, locations in entries:
        frame = min(frame_count, max(1, 1 + round(float(raw_time) * fps)))
        by_frame[frame] = (_fill_rotations(rotations), _fill_locations(locations))
    if 1 not in by_frame:
        by_frame[1] = (_empty_rotations(), _empty_locations())
    if frame_count not in by_frame:
        by_frame[frame_count] = (_empty_rotations(), _empty_locations())
    return [
        {"frame": frame, "rotations": by_frame[frame][0], "locations": by_frame[frame][1]}
        for frame in sorted(by_frame)
    ]


class BaseMotion(WorkflowStepNode):
    STEP_ID = "BaseMotion"
    TITLE = "生成动作库基础动作"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "ActionLibrary"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        request = dependency_results.get("CharacterRequest")
        library = dependency_results.get("ActionLibrary")
        if request is None:
            raise ValueError("BaseMotion requires the CharacterRequest output.")
        if library is None:
            raise ValueError("BaseMotion requires the ActionLibrary output.")
        try:
            duration = float(request.derived["duration_seconds"])
            fps = int(request.derived["fps"])
            frame_count = int(request.derived["frame_count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing duration/fps/frame_count.") from exc
        if duration <= 0 or fps <= 0 or frame_count <= 0:
            raise ValueError("CharacterRequest output has invalid duration/fps/frame_count.")
        character_name = str(request.derived.get("name") or "白模")
        action_text = str(library.derived.get("action_label") or request.derived.get("action") or "")
        plan = library.derived.get("plan")
        if not isinstance(plan, dict):
            raise ValueError("ActionLibrary output is missing the resolved plan object.")
        allowed = {"preset", "segments", "keyframes", "needs_seat", "label", "description"}
        unknown = sorted(set(plan) - allowed)
        if unknown:
            raise ValueError(f"plan 包含未知字段：{', '.join(unknown)}。允许字段：{', '.join(sorted(allowed))}。")
        requested_seat = plan.get("needs_seat", False)
        if not isinstance(requested_seat, bool):
            raise ValueError("plan.needs_seat 必须是布尔值。")
        plan_label = str(plan.get("label") or "").strip()
        plan_description = str(plan.get("description") or "").strip()
        preset_value = plan.get("preset")
        segments_raw = plan.get("segments")
        keyframes_raw = plan.get("keyframes")
        if segments_raw is not None and not isinstance(segments_raw, list):
            raise ValueError("plan.segments 必须是数组。")
        if keyframes_raw is not None and not isinstance(keyframes_raw, list):
            raise ValueError("plan.keyframes 必须是数组。")
        segments = segments_raw or []
        keyframes = keyframes_raw or []
        has_segments = bool(segments)
        has_keyframes = bool(keyframes)
        canonical = _canonical_preset(preset_value)
        if canonical and (has_segments or has_keyframes):
            raise ValueError("plan 只能提供 preset、segments 或 keyframes 中的一种动作来源。")
        if has_segments and has_keyframes:
            raise ValueError("plan 不能同时提供 segments 和 keyframes。")
        if not canonical and not has_segments and not has_keyframes:
            raise ValueError("plan 需要 preset、segments 或 keyframes 之一。")

        entries: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
        needs_seat = requested_seat
        if canonical:
            mode = "preset"
            spec = _PRESET_SPECS[canonical]
            needs_seat = needs_seat or bool(spec["needs_seat"])
            action_label = str(spec["label"])
            description = str(spec["description"])
            entries = _preset_entries(canonical, duration)
            segments_used: list[dict[str, Any]] = []
        elif has_segments:
            mode = "segments"
            segments_used = []
            elapsed = 0.0
            for index, segment in enumerate(segments):
                if not isinstance(segment, dict):
                    raise ValueError(f"plan.segments[{index}] 必须是对象。")
                extra = sorted(set(segment) - {"preset", "seconds"})
                if extra:
                    raise ValueError(f"plan.segments[{index}] 包含未知字段：{', '.join(extra)}。")
                if "preset" not in segment or "seconds" not in segment:
                    raise ValueError(f"plan.segments[{index}] 缺少 preset 或 seconds。")
                seg_preset = _canonical_preset(segment["preset"])
                if not seg_preset:
                    raise ValueError(f"plan.segments[{index}].preset 不能为空或 custom。")
                sec_value = segment["seconds"]
                if isinstance(sec_value, bool) or not isinstance(sec_value, (int, float)) or float(sec_value) <= 0:
                    raise ValueError(f"plan.segments[{index}].seconds 必须是正数。")
                seg_seconds = float(sec_value)
                if elapsed + seg_seconds > duration + 1e-6:
                    raise ValueError(
                        f"plan.segments 总时长（{elapsed + seg_seconds:g} 秒）超过请求时长 {duration:g} 秒。"
                    )
                spec = _PRESET_SPECS[seg_preset]
                needs_seat = needs_seat or bool(spec["needs_seat"])
                entries.extend(_preset_entries(seg_preset, seg_seconds, offset=elapsed))
                segments_used.append({"preset": seg_preset, "seconds": seg_seconds})
                elapsed += seg_seconds
            if elapsed < duration - 1e-6:
                rest_time = min(duration, elapsed + 0.5)
                entries.append((rest_time, {}, {}))
                if rest_time < duration - 1e-6:
                    entries.append((duration, {}, {}))
            action_label = "组合动作"
            description = "按顺序播放的预设动作片段：" + "、".join(
                f"{_PRESET_SPECS[item['preset']]['label']}({item['seconds']:g}s)" for item in segments_used
            )
        else:
            mode = "keyframes"
            needs_seat = requested_seat
            action_label = plan_label or "自定义动作"
            description = plan_description or "由动作库提供的姿势或姿势过渡。"
            segments_used = []
            raw_frames: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
            for index, frame in enumerate(keyframes):
                if not isinstance(frame, dict):
                    raise ValueError(f"plan.keyframes[{index}] 必须是对象。")
                extra = sorted(set(frame) - {"at_seconds", "rotations", "locations"})
                if extra:
                    raise ValueError(f"plan.keyframes[{index}] 包含未知字段：{', '.join(extra)}。")
                if "at_seconds" not in frame:
                    raise ValueError(f"plan.keyframes[{index}] 缺少 at_seconds。")
                at = frame["at_seconds"]
                if isinstance(at, bool) or not isinstance(at, (int, float)):
                    raise ValueError(f"plan.keyframes[{index}].at_seconds 必须是数字。")
                at_seconds = float(at)
                if at_seconds < -1e-6 or at_seconds > duration + 1e-6:
                    raise ValueError(
                        f"plan.keyframes[{index}].at_seconds 必须在 0–{duration:g} 秒内，收到 {at_seconds:g}。"
                    )
                rotations = _fill_rotations(frame.get("rotations"))
                locations = _fill_locations(frame.get("locations"))
                raw_frames.append((max(0.0, at_seconds), rotations, locations))
            if len(raw_frames) < 2:
                raise ValueError("plan.keyframes 至少需要两个关键帧。")
            times = sorted(round(item[0], 6) for item in raw_frames)
            for first, second in zip(times, times[1:]):
                if abs(first - second) < 1e-6:
                    raise ValueError(f"plan.keyframes 存在重复 at_seconds：{first:g}。")
            has_start = any(abs(item[0]) < 1e-6 for item in raw_frames)
            has_end = any(abs(item[0] - duration) < 1e-6 for item in raw_frames)
            if not has_start:
                raw_frames.append((0.0, _empty_rotations(), _empty_locations()))
            if not has_end:
                raw_frames.append((duration, _empty_rotations(), _empty_locations()))
            entries = raw_frames

        keyframe_list = _finalize(entries, fps, frame_count)
        summary = (
            f"{character_name}：{action_label}（{duration:g} 秒，{fps} fps，"
            f"{len(keyframe_list)} 个关键帧）"
        )
        rows = [
            {"name": "角色", "value": character_name or "未命名"},
            {"name": "动作模式", "value": mode},
            {"name": "动作", "value": action_label},
            {"name": "时长", "value": f"{duration:g} 秒"},
            {"name": "帧率", "value": str(fps)},
            {"name": "关键帧数", "value": str(len(keyframe_list))},
            {"name": "凳子", "value": "需要" if needs_seat else "不需要"},
            {"name": "动作原文", "value": action_text or "—"},
        ]
        card = {
            "kind": "text",
            "label": "动作关键帧计划",
            "summary": summary,
            "rows": rows,
        }
        derived = {
            "mode": mode,
            "preset": canonical or "",
            "action_label": action_label,
            "description": description,
            "action_text": action_text,
            "character_name": character_name,
            "duration_seconds": duration,
            "fps": fps,
            "frame_count": frame_count,
            "keyframes": keyframe_list,
            "needs_seat": needs_seat,
            "segments": segments_used,
        }
        return StepRunOutput(card=card, derived=derived)
