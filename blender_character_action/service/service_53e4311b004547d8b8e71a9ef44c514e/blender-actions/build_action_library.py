"""Build the white-model action library from the safe standard pose catalog.

The pose gallery is a 2D reference library, not a 3D motion-capture source. The
3D controls below are hand-authored approximations on the shared CTRL_* rig,
using the gallery pose names/categories as semantic anchors. No gallery images
are downloaded or redistributed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
ROTATION_CONTROLS = (
    "CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head",
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
LOCATION_CONTROLS = ("CTRL_root", "CTRL_pelvis")


def r(d: dict[str, Any], name: str, value: list[float]) -> None:
    d.setdefault("rotations", {})[name] = [float(x) for x in value]


def loc(d: dict[str, Any], name: str, value: list[float]) -> None:
    d.setdefault("locations", {})[name] = [float(x) for x in value]


def base_pose(kind: str) -> dict[str, Any]:
    d: dict[str, Any] = {"rotations": {}, "locations": {}}
    if kind == "stand":
        return d
    if kind == "sit":
        loc(d, "CTRL_root", [0, 0, -0.78])
        for side in ("R", "L"):
            r(d, f"CTRL_thigh_{side}", [-82, 0, 0])
            r(d, f"CTRL_shin_{side}", [8, 0, 0])
            r(d, f"CTRL_foot_{side}", [-55, 0, 0])
        return d
    if kind == "girl_sit":
        loc(d, "CTRL_root", [0, 0, -0.78])
        for side, sign in (("R", -1), ("L", 1)):
            r(d, f"CTRL_thigh_{side}", [-76, sign * 38, 0])
            r(d, f"CTRL_shin_{side}", [94, 0, 0])
        r(d, "CTRL_spine", [2, 0, 0])
        return d
    if kind == "kneel":
        loc(d, "CTRL_root", [0, 0, -0.48])
        for side in ("R", "L"):
            r(d, f"CTRL_shin_{side}", [88, 0, 0])
        return d
    if kind == "squat":
        loc(d, "CTRL_root", [0, 0, -0.38])
        r(d, "CTRL_spine", [16, 0, 0])
        r(d, "CTRL_head", [6, 0, 0])
        for side, sign in (("R", -1), ("L", 1)):
            r(d, f"CTRL_thigh_{side}", [-84, sign * 12, 0])
            r(d, f"CTRL_shin_{side}", [116, 0, 0])
            r(d, f"CTRL_foot_{side}", [-15, 0, 0])
        return d
    if kind == "lean":
        loc(d, "CTRL_root", [0, 0, -0.10])
        r(d, "CTRL_spine", [52, 0, 0])
        r(d, "CTRL_head", [8, 0, 0])
        for side in ("R", "L"):
            r(d, f"CTRL_thigh_{side}", [-20, 0, 0])
            r(d, f"CTRL_shin_{side}", [34, 0, 0])
        return d
    if kind == "supine":
        loc(d, "CTRL_root", [0, 0, 0.18])
        r(d, "CTRL_root", [-90, 0, 0])
        return d
    if kind == "prone":
        loc(d, "CTRL_root", [0, 0, 0.18])
        r(d, "CTRL_root", [90, 0, 0])
        return d
    if kind == "side_lying":
        loc(d, "CTRL_root", [0, 0, 0.20])
        r(d, "CTRL_root", [-90, 68, 0])
        return d
    if kind == "arch":
        r(d, "CTRL_spine", [-24, 0, 0])
        r(d, "CTRL_head", [-10, 0, 0])
        return d
    return d


def infer_base(name: str, category: str) -> str:
    if "仰卧" in name:
        return "supine"
    if "俯卧" in name:
        return "prone"
    if "侧卧" in name:
        return "side_lying"
    if "女孩坐" in name or category == "侧坐・女孩坐":
        return "girl_sit"
    if "跪" in name:
        return "kneel"
    if "蹲" in name or category == "蹲姿":
        return "squat"
    if "前倾" in name or category == "前倾":
        return "lean"
    if category == "趴卧":
        return "supine"
    if "坐" in name:
        return "sit"
    if "站" in name or category == "站姿":
        return "stand"
    if category == "后仰・挺背":
        return "arch"
    if category == "扭身":
        return "stand"
    if category == "坐姿":
        return "sit"
    if category == "跪立":
        return "kneel"
    if category == "蹲姿":
        return "squat"
    return "stand"


def set_arm(d: dict[str, Any], side: str, style: str) -> None:
    sign = 1 if side == "R" else -1
    ua = f"CTRL_upper_arm_{side}"
    fa = f"CTRL_forearm_{side}"
    if style == "head":
        r(d, ua, [-6, 105 * sign, 0]); r(d, fa, [-115, 0, 0])
    elif style == "up":
        r(d, ua, [-5, 116 * sign, 0]); r(d, fa, [0, 0, 0])
    elif style == "v":
        r(d, ua, [-10, 128 * sign, 0]); r(d, fa, [0, 25 * sign, 0])
    elif style == "out":
        r(d, ua, [0, 88 * sign, 0]); r(d, fa, [0, 0, 0])
    elif style == "back":
        r(d, ua, [32, 32 * sign, 0]); r(d, fa, [0, 0, 0])
    elif style == "back_support":
        r(d, ua, [58, 18 * sign, 0]); r(d, fa, [-8, 0, 0])
    elif style == "front_support":
        r(d, ua, [-62, 14 * sign, 0]); r(d, fa, [-15, 0, 0])
    elif style == "hip":
        r(d, ua, [4, 30 * sign, 0]); r(d, fa, [-92, 32 * sign, 0])
    elif style == "knee":
        r(d, ua, [-34, 12 * sign, 0]); r(d, fa, [-30, 0, 0])
    elif style == "thigh":
        r(d, ua, [-24, 10 * sign, 0]); r(d, fa, [-36, 0, 0])
    elif style == "reach":
        r(d, ua, [-48, 5 * sign, 0]); r(d, fa, [-34, 0, 0])
    elif style == "face":
        r(d, ua, [0, 28 * sign, 0]); r(d, fa, [-138, 0, 0])
    elif style == "neck":
        r(d, ua, [0, 68 * sign, 0]); r(d, fa, [-118, 0, 0])
    # "down" is the rest pose.


def apply_arms(d: dict[str, Any], name: str) -> None:
    style = "down"
    if "托腮" in name or "扶脸颊" in name:
        style = "face"
    elif "抱头" in name or "后脑" in name:
        style = "head"
    elif "撩发" in name or "抚发" in name or "发丝" in name:
        style = "head"
    elif "抚颈" in name or "后颈" in name:
        style = "neck"
    elif "扶腰" in name:
        style = "hip"
    elif "扶膝" in name:
        style = "knee"
    elif "扶腿" in name or "扶大腿" in name:
        style = "thigh"
    elif "脚踝" in name:
        style = "reach"
    elif "后撑" in name:
        style = "back_support"
    elif "前撑" in name:
        style = "front_support"
    elif "支撑" in name:
        style = "back_support"
    elif "触地" in name:
        style = "reach"
    elif "上举" in name or "上伸" in name or "过头" in name:
        style = "up"
    elif "V字" in name or "v字" in name:
        style = "v"
    elif "后展" in name:
        style = "back"
    elif "展臂" in name:
        style = "out"
    elif "自然下垂" in name:
        style = "down"

    if style == "down":
        return
    # One-hand, one-arm, single-arm variants use the right arm.
    if ("一手" in name or "单手" in name or "单臂" in name) and not ("一手" in name and "一手" in name.replace(name, "", 0)):
        # Special paired-hand phrases below override this.
        pass
    if "一手撩发" in name and "一手扶腰" in name:
        set_arm(d, "R", "head"); set_arm(d, "L", "hip"); return
    if "手抚颈" in name and "手扶腿" in name:
        set_arm(d, "R", "neck"); set_arm(d, "L", "thigh"); return
    if "单手" in name or "单臂" in name or "一手" in name or "手扶" in name or "手抚" in name or "手握" in name:
        # Single-hand phrases: use the right arm. Both-hands phrases start with 双手/双臂/双肘/抱头.
        if "双手" in name or "双臂" in name or "双肘" in name or "两边" in name:
            set_arm(d, "R", style); set_arm(d, "L", style)
        else:
            set_arm(d, "R", style)
    else:
        set_arm(d, "R", style); set_arm(d, "L", style)


def apply_body(d: dict[str, Any], name: str, category: str) -> None:
    # Natural back/arch, leaning and twisting cues.
    if "后仰" in name or "挺背" in name or "挺胸" in name:
        r(d, "CTRL_spine", [-20, 0, 0])
        r(d, "CTRL_head", [-8, 0, 0])
    if "上体后仰" in name or "胸口上挺" in name:
        r(d, "CTRL_spine", [-22, 0, 0])
    if "侧倾" in name:
        r(d, "CTRL_spine", [0, 18, 0])
        r(d, "CTRL_head", [0, 8, 0])
    if "摆胯" in name:
        r(d, "CTRL_pelvis", [0, 0, 22])
    if "扭身" in name or "扭转" in name:
        r(d, "CTRL_spine", [0, 0, 36])
        r(d, "CTRL_head", [0, 0, 18])
    if "回望" in name or "回头" in name or "回眸" in name:
        r(d, "CTRL_head", [0, 0, 42])
        r(d, "CTRL_spine", [2, 0, 18])
    if "仰望" in name:
        r(d, "CTRL_head", [-26, 0, 0])
    if "踮脚" in name:
        loc_vals = d.setdefault("locations", {}).setdefault("CTRL_root", [0, 0, 0])
        loc_vals[2] += 0.045
        for side in ("R", "L"):
            r(d, f"CTRL_foot_{side}", [32, 0, 0])

    # Leg patterns.
    if "单膝立起" in name:
        base = d.get("_base")
        if base in {"sit", "girl_sit"}:
            r(d, "CTRL_thigh_R", [-78, 0, 0]); r(d, "CTRL_shin_R", [76, 0, 0]); r(d, "CTRL_foot_R", [-35, 0, 0])
        elif base in {"supine", "side_lying"}:
            r(d, "CTRL_thigh_R", [-55, 0, 0]); r(d, "CTRL_shin_R", [80, 0, 0])
    if "单膝跪" in name:
        r(d, "CTRL_thigh_R", [-72, 0, 0]); r(d, "CTRL_shin_R", [76, 0, 0]); r(d, "CTRL_foot_R", [-20, 0, 0])
    if "分腿" in name:
        for side, sign in (("R", -1), ("L", 1)):
            r(d, f"CTRL_thigh_{side}", [0, sign * 12, 0])
    if "单腿后抬" in name:
        r(d, "CTRL_thigh_R", [34, 0, 0]); r(d, "CTRL_shin_R", [44, 0, 0])
    if "双腿悬空后倚" in name:
        for side in ("R", "L"):
            r(d, f"CTRL_thigh_{side}", [-96, 0, 0]); r(d, f"CTRL_shin_{side}", [32, 0, 0])
    if "三角坐" in name or "双膝左倾" in name:
        for side, sign in (("R", -1), ("L", 1)):
            r(d, f"CTRL_thigh_{side}", [-74, sign * 26, 0]); r(d, f"CTRL_shin_{side}", [30, 0, 0])
    if "双腿斜向前伸" in name or "双腿斜向右侧" in name:
        for side in ("R", "L"):
            r(d, f"CTRL_thigh_{side}", [-84, 0, 0]); r(d, f"CTRL_shin_{side}", [0, 0, 0]); r(d, f"CTRL_foot_{side}", [-65, 0, 0])
    if "双腿竖直向上" in name:
        for side in ("R", "L"):
            r(d, f"CTRL_thigh_{side}", [-88, 0, 0]); r(d, f"CTRL_shin_{side}", [0, 0, 0])
    if "抬腿" in name and "单腿" not in name:
        r(d, "CTRL_thigh_R", [-30, 0, 0]); r(d, "CTRL_shin_R", [30, 0, 0])
    if category == "前倾" and "前倾" not in name:
        r(d, "CTRL_spine", [50, 0, 0])
    if category == "后仰・挺背" and "后仰" not in name:
        r(d, "CTRL_spine", [-18, 0, 0])
    if category == "扭身" and "扭身" not in name:
        r(d, "CTRL_spine", [0, 0, 32])


def build_pose(record: dict[str, Any]) -> dict[str, Any]:
    name, category = record["name"], record["category"]
    kind = infer_base(name, category)
    d = base_pose(kind)
    d["_base"] = kind
    apply_arms(d, name)
    apply_body(d, name, category)
    d.pop("_base", None)
    return d


def simplify_controls(d: dict[str, Any]) -> dict[str, Any]:
    rots = {k: [round(float(x), 4) for x in v] for k, v in d.get("rotations", {}).items()}
    locs = {k: [round(float(x), 4) for x in v] for k, v in d.get("locations", {}).items()}
    return {"rotations": rots, "locations": locs}


def main() -> None:
    catalog = json.loads((ROOT / "pose-catalog.json").read_text(encoding="utf-8"))
    daily = json.loads((ROOT / "daily-actions.json").read_text(encoding="utf-8"))
    # Pose categories/aliases intentionally take the words that would otherwise
    # collide with ActionPlan's generic sit/idle aliases.
    daily_filtered = []
    for action in daily["actions"]:
        aliases = [a for a in action["aliases"] if a not in {"站立", "坐姿"}]
        if action["id"] == "sit" and "坐姿" not in aliases:
            pass
        daily_filtered.append({**action, "aliases": aliases})
    # A few natural language synonyms for daily actions.
    extra_aliases = {
        "wave": ["打招呼", "say hi", "hello"],
        "walk": ["散步", "走"],
        "run": ["跑"],
        "jump": ["跳起来"],
        "turn": ["转个身"],
        "sit": ["坐", "坐着", "落座"],
        "point": ["指着"],
        "nod": ["点点头"],
        "shake_head": ["摇摇头"],
    }
    for action in daily_filtered:
        for alias in extra_aliases.get(action["id"], []):
            if alias not in action["aliases"]:
                action["aliases"].append(alias)

    poses = []
    for rec in catalog["poses"]:
        controls = simplify_controls(build_pose(rec))
        poses.append({**rec, "controls": controls})

    category_defaults = {
        "站姿": "P015", "坐姿": "P002", "跪立": "P031", "侧坐・女孩坐": "P041",
        "趴卧": "P049", "蹲姿": "P061", "前倾": "P067", "后仰・挺背": "P073",
        "扭身": "P077",
    }
    category_aliases = {
        "站姿": ["站姿", "站", "站立", "standing"],
        "坐姿": ["坐姿", "坐", "坐着", "sitting"],
        "跪立": ["跪立", "跪", "kneeling"],
        "侧坐・女孩坐": ["侧坐", "女孩坐", "侧坐・女孩坐", "girl sitting"],
        "趴卧": ["趴卧", "趴", "卧", "躺", "lying"],
        "蹲姿": ["蹲姿", "蹲", "squatting"],
        "前倾": ["前倾", "弯腰", "lean"],
        "后仰・挺背": ["后仰", "挺背", "arched"],
        "扭身": ["扭身", "扭转", "twisted"],
    }
    transition_aliases = {
        "站起": ["P002", "P015"], "起身": ["P002", "P015"], "站起来": ["P002", "P015"], "起立": ["P002", "P015"],
        "躺下": ["P015", "P049"], "躺下来": ["P015", "P049"],
        "跪下": ["P015", "P031"], "跪下来": ["P015", "P031"],
        "蹲下": ["P015", "P061"], "蹲下来": ["P015", "P061"],
    }
    library = {
        "schema_version": 1,
        "name": "blender-white-model-action-library",
        "description": "Safe standard full-body pose library + daily actions + pose-to-pose transitions for the unified white model.",
        "source": {
            "repo": "https://github.com/anhao/ai-pose-gallery-zh",
            "gallery": "https://ai-pose-gallery.pages.dev/",
            "note": "Pose names/categories are semantic references from the third-party gallery; gallery images and original data are not redistributed here. 3D controls are hand-authored approximations on our CTRL_* white-model rig.",
        },
        "pose_count": len(poses),
        "daily_action_count": len(daily_filtered),
        "transition_count": len(poses) * (len(poses) - 1),
        "poses": poses,
        "daily_actions": daily_filtered,
        "category_defaults": category_defaults,
        "category_aliases": category_aliases,
        "transition_aliases": transition_aliases,
    }
    out = ROOT / "action-library.json"
    out.write_text(json.dumps(library, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("WROTE", out, "poses", len(poses), "daily", len(daily_filtered), "transitions", library["transition_count"])


if __name__ == "__main__":
    main()
