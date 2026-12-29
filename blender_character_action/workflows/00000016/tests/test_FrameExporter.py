from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput

WORKFLOW_ROOT_KEY = "__utter_workflow_root__"
REQUEST_ID_KEY = "__utter_request_id__"


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "FrameExporter.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("FrameExporter.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("FrameExporter_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _run(monkeypatch, tmp_path, duration=4.0, fps=24):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    video = tmp_path / "white_action.mp4"
    video.write_bytes(b"fake mp4 for dry-run")
    frame_count = max(1, round(duration * fps))
    deps = {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "frame_count": frame_count, "fps": fps, "duration_seconds": duration,
            "width": 720, "height": 720,
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": str(video), "video_relpath": "runs/r/media/BlenderAnimator/character_action.mp4",
        }),
    }
    state = {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "shots-test"}
    return NODE.FrameExporter().process_input("", deps, state)


def test_identity():
    meta = NODE.FrameExporter().step_meta()
    assert meta["id"] == "FrameExporter"
    assert meta["dependencies"] == ["CharacterRequest", "BlenderAnimator"]
    assert NODE.FrameExporter.INPUT_REQUIRED is False
    assert "2 秒" in NODE.FrameExporter.TITLE


def test_four_second_video_yields_two_timed_screenshots(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path, 4.0)
    d = out.derived
    assert d["screenshot_interval_seconds"] == 2.0
    assert d["screenshot_count"] == 2
    assert d["screenshot_times"] == [0.0, 2.0]
    assert len(d["screenshot_files"]) == 2
    assert [item["at_seconds"] for item in d["screenshot_files"]] == [0.0, 2.0]
    assert [Path(p).name for p in d["screenshot_paths"]] == ["screenshot_0001.png", "screenshot_0002.png"]
    assert d["screenshots_dir"].endswith("screenshot_frames")
    assert d["video_frame_count"] == 96
    assert out.card["kind"] == "image"
    assert out.card["label"] == "每 2 秒截图已导出"


def test_different_durations_round_up(monkeypatch, tmp_path):
    assert _run(monkeypatch, tmp_path, 2.0).derived["screenshot_times"] == [0.0]
    assert _run(monkeypatch, tmp_path, 4.1).derived["screenshot_times"] == [0.0, 2.0, 4.0]


def test_missing_video_fails(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    deps = {
        "CharacterRequest": StepRunOutput(card={}, derived={"duration_seconds": 4.0, "fps": 24, "frame_count": 96}),
        "BlenderAnimator": StepRunOutput(card={}, derived={"video_path": ""}),
    }
    with pytest.raises(ValueError, match="video_path"):
        NODE.FrameExporter().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "shots-test"})
