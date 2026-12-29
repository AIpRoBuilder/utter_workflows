from __future__ import annotations

import re
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LABELS_BY_FIELD = {
    "name": ("人物名字", "角色名字", "角色名", "名字", "名称", "角色", "人物", "character_name", "character", "name"),
    "appearance": ("人物形象", "角色形象", "外观描述", "形象", "外貌", "外观", "appearance", "look", "design"),
    "action": ("动作要求", "动作", "表演", "行为", "animation", "motion", "action"),
    "duration": ("动画时长", "持续时间", "时长", "duration", "seconds"),
    "fps": ("帧率", "帧每秒", "framerate", "frame_rate", "fps"),
    "resolution": ("分辨率", "尺寸", "resolution", "size"),
}
_LABEL_TO_FIELD = {
    label.casefold(): field
    for field, labels in _LABELS_BY_FIELD.items()
    for label in labels
}
_LABEL_RE = re.compile(
    r"(?P<label>" + "|".join(re.escape(label) for label in sorted(_LABEL_TO_FIELD, key=len, reverse=True)) + r")\s*[:：]",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)")
_RESOLUTION_RE = re.compile(r"^\s*(\d+)\s*[xX×*]\s*(\d+)\s*$")
_REQUIRED_FIELDS = (
    ("name", "名字", "name"),
    ("appearance", "形象", "appearance"),
    ("action", "动作", "action"),
)
_DEFAULT_DURATION = 4.0
_DEFAULT_FPS = 24
_DEFAULT_SIZE = 720
_MIN_DURATION, _MAX_DURATION = 1.0, 10.0
_MIN_FPS, _MAX_FPS = 12, 30
_MIN_SIZE, _MAX_SIZE = 256, 1280


def _extract_fields(text: str) -> dict[str, str]:
    matches = list(_LABEL_RE.finditer(text))
    fields: dict[str, str] = {}
    for index, match in enumerate(matches):
        field = _LABEL_TO_FIELD[match.group("label").casefold()]
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        value = text[match.end():end].strip(" \t\r\n；;，,。")
        if value and field not in fields:
            fields[field] = value
    return fields


def _parse_duration(value: str) -> float:
    match = _NUMBER_RE.search(value)
    if not match:
        raise ValueError("时长必须是以秒为单位的数字，例如『时长：4』或『时长：4秒』。")
    seconds = float(match.group(1))
    if not _MIN_DURATION <= seconds <= _MAX_DURATION:
        raise ValueError(f"时长必须在 {_MIN_DURATION:g}–{_MAX_DURATION:g} 秒之间，收到 {seconds:g}。")
    return seconds


def _parse_fps(value: str) -> int:
    match = _NUMBER_RE.search(value)
    if not match:
        raise ValueError("帧率必须是 12–30 的整数，例如『帧率：24』。")
    fps = float(match.group(1))
    if not fps.is_integer() or not _MIN_FPS <= int(fps) <= _MAX_FPS:
        raise ValueError(f"帧率必须是 {_MIN_FPS}–{_MAX_FPS} 的整数，收到 {value!r}。")
    return int(fps)


def _parse_resolution(value: str, *, default: int = _DEFAULT_SIZE) -> tuple[int, int]:
    text = value.strip()
    if not text:
        return default, default
    match = _RESOLUTION_RE.match(text)
    if not match:
        raise ValueError("分辨率必须是 WIDTHxHEIGHT，例如『分辨率：720x720』。")
    width, height = int(match.group(1)), int(match.group(2))
    if not (_MIN_SIZE <= width <= _MAX_SIZE and _MIN_SIZE <= height <= _MAX_SIZE):
        raise ValueError(
            f"分辨率宽高必须在 {_MIN_SIZE}–{_MAX_SIZE} 之间，收到 {width}x{height}。"
        )
    if width % 2 or height % 2:
        raise ValueError(f"分辨率宽高必须是偶数（H.264 要求），收到 {width}x{height}。")
    return width, height


class CharacterRequest(WorkflowStepNode):
    STEP_ID = "CharacterRequest"
    TITLE = "解析角色与动作请求"
    PROMPT = (
        "请提供角色动作请求。格式示例：名字：小岚；形象：短黑发、蓝绿色夹克、戴眼镜；"
        "动作：挥手打招呼；时长：4秒；帧率：24；分辨率：720x720。"
    )
    DEPENDENCIES: list[str] = []
    INPUT_REQUIRED = True

    def __init__(self) -> None:
        super().__init__()
        self.setWaitFunc(self.wait_function)

    def wait_function(self) -> bool:
        param = self.get_workflow_param()
        with param.condition:
            if not param.can_run(self.STEP_ID, self.DEPENDENCIES):
                return True
            ready = self.STEP_ID in param.inputs
            param.set_state(self.STEP_ID, "running" if ready else "awaiting_input")
            return ready

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del dependency_results, session_state
        if not isinstance(user_input, str) or not user_input.strip():
            raise ValueError("CharacterRequest needs a non-empty labeled request string.")
        text = re.sub(r"\s+", " ", user_input).strip()
        fields = _extract_fields(text)
        missing = [
            f"{chinese}（{english}）"
            for key, chinese, english in _REQUIRED_FIELDS
            if not fields.get(key, "").strip()
        ]
        if missing:
            raise ValueError(
                "CharacterRequest 缺少必填字段：" + "、".join(missing)
                + "。请用『名字：……；形象：……；动作：……』的格式提供。"
            )
        name = re.sub(r"\s+", " ", fields["name"]).strip(" “”\"'‘’「」『』[]【】")
        appearance = re.sub(r"\s+", " ", fields["appearance"]).strip()
        action = re.sub(r"\s+", " ", fields["action"]).strip()
        if not name:
            raise ValueError("CharacterRequest 的『名字』不能为空。")
        if not appearance:
            raise ValueError("CharacterRequest 的『形象』不能为空。")
        if not action:
            raise ValueError("CharacterRequest 的『动作』不能为空。")
        duration = _parse_duration(fields["duration"]) if "duration" in fields else _DEFAULT_DURATION
        fps = _parse_fps(fields["fps"]) if "fps" in fields else _DEFAULT_FPS
        width, height = _parse_resolution(fields["resolution"]) if "resolution" in fields else (_DEFAULT_SIZE, _DEFAULT_SIZE)
        frame_count = max(1, round(duration * fps))

        summary = f"{name} · {action}（{duration:g} 秒，{fps} fps，{width}x{height}）"
        rows = [
            {"name": "名字", "value": name},
            {"name": "形象", "value": appearance},
            {"name": "动作", "value": action},
            {"name": "时长", "value": f"{duration:g} 秒"},
            {"name": "帧率", "value": str(fps)},
            {"name": "分辨率", "value": f"{width}x{height}"},
            {"name": "总帧数", "value": str(frame_count)},
        ]
        card = {
            "kind": "text",
            "label": "角色动作请求",
            "summary": summary,
            "rows": rows,
        }
        derived = {
            "request_text": text,
            "name": name,
            "appearance_text": appearance,
            "action": action,
            "duration_seconds": duration,
            "fps": fps,
            "width": width,
            "height": height,
            "resolution": f"{width}x{height}",
            "frame_count": frame_count,
        }
        return StepRunOutput(card=card, derived=derived)
