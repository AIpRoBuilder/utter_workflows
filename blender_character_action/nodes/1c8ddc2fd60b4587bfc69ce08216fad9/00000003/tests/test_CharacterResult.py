from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "CharacterResult.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("CharacterResult.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("CharacterResult_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _files(tmp_path: Path, dry_run: bool = False) -> dict[str, str]:
    names = {
        "reference": "reference.mp4",
        "reference_poster": "reference_poster.png",
        "blend": "scene.blend",
        "initial": "initial.jpg",
        "ai": "ai.mp4",
        "ai_poster": "ai_poster.png",
    }
    result = {}
    for key, filename in names.items():
        path = tmp_path / filename
        path.write_bytes(b"\xff\xd8\xff" + b"0" * 64 if key == "initial" else (b"BLENDER" if key == "blend" else b"media"))
        result[key] = "" if (dry_run and key == "blend") else str(path)
    return result


def _deps(tmp_path: Path, found: bool = False, dry_run: bool = False):
    files = _files(tmp_path, dry_run=dry_run)
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "name": "小岚", "action": "挥手", "duration_seconds": 4.0, "fps": 24,
            "width": 720, "height": 720, "frame_count": 96,
        }),
        "CharacterLookup": StepRunOutput(card={}, derived={
            "found": found, "character_source": "library" if found else "generated",
            "name": "小岚", "requested_name": "小岚", "library_id": "char_abc1234567",
            "library_root": "/tmp/characters", "matched_by": "name" if found else "",
            "appearance": {"height_m": 1.7, "hair_style": "short"},
            "initial_image_path": files["initial"],
            "initial_image_relpath": "char_abc1234567/initial.jpg",
            "initial_image_source": "library" if found else "supplied",
            "initial_image_archive_required": not found,
            "blend_path": files["blend"] if found else "",
        }),
        "ActionPlan": StepRunOutput(card={}, derived={
            "mode": "preset", "preset": "wave", "action_label": "挥手",
            "action_text": "挥手", "duration_seconds": 4.0, "fps": 24,
            "frame_count": 96, "keyframes": [], "needs_seat": False,
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": files["reference"], "video_relpath": "runs/r/media/BlenderAnimator/character_action.mp4",
            "video_width": 720, "video_height": 720, "video_duration": 4.0,
            "preview_path": files["reference_poster"], "preview_relpath": "runs/r/media/BlenderAnimator/character_action_poster.png",
            "blend_path": files["blend"], "blend_relpath": "runs/r/media/BlenderAnimator/character_scene.blend",
            "duration_seconds": 4.0, "fps": 24, "frame_count": 96,
            "width": 720, "height": 720, "dry_run": dry_run,
        }),
        "AIVideo": StepRunOutput(card={}, derived={
            "ai_video_path": files["ai"], "ai_video_relpath": "runs/r/media/AIVideo/ai_character_action.mp4",
            "ai_video_width": 720, "ai_video_height": 720, "ai_video_duration": 4.0,
            "ai_video_poster_path": files["ai_poster"], "ai_video_poster_relpath": "runs/r/media/AIVideo/ai_character_action_poster.png",
            "ai_video_provider": "WaveSpeedAI", "ai_video_model": "bytedance/seedance-2.5/reference-to-video",
            "ai_video_dry_run": dry_run,
        }),
    }


def test_identity():
    node = NODE.CharacterResult
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest", "CharacterLookup", "ActionPlan", "BlenderAnimator", "AIVideo"]
    assert node.INPUT_REQUIRED is False


def test_new_character_emits_archive_with_initial_image(tmp_path):
    out = NODE.CharacterResult().process_input("", _deps(tmp_path), {})
    d = out.derived
    assert d["reused"] is False
    assert d["archive_required"] is True
    assert d["dry_run"] is False
    assert d["video_path"].endswith("ai.mp4")
    assert d["reference_video_path"].endswith("reference.mp4")
    assert d["initial_image_path"].endswith("initial.jpg")
    assert out.card["kind"] == "video"
    assert out.card["media"] == "runs/r/media/AIVideo/ai_character_action.mp4"
    assert out.card["reference_video"] == "runs/r/media/BlenderAnimator/character_action.mp4"
    archive = d["archive"]
    assert archive["initial_image_path"] == "char_abc1234567/initial.jpg"
    assert archive["source_initial_image_path"].endswith("initial.jpg")
    assert archive["blend_path"] == "char_abc1234567/char_abc1234567.blend"
    assert archive["library_entry"]["initial_image_path"] == "char_abc1234567/initial.jpg"
    assert archive["library_entry"]["name"] == "小岚"


def test_reused_character_has_no_archive_record(tmp_path):
    out = NODE.CharacterResult().process_input("", _deps(tmp_path, found=True), {})
    d = out.derived
    assert d["reused"] is True
    assert d["archive_required"] is False
    assert d["archive"] is None
    assert d["character_source"] == "library"
    assert d["initial_image_source"] == "library"
    assert "AI 图生视频已生成" in out.card["summary"]


def test_missing_ai_video_fails(tmp_path):
    deps = _deps(tmp_path)
    deps["AIVideo"].derived["ai_video_path"] = str(tmp_path / "missing.mp4")
    with pytest.raises(ValueError, match="AI MP4"):
        NODE.CharacterResult().process_input("", deps, {})


def test_missing_initial_image_fails(tmp_path):
    deps = _deps(tmp_path)
    deps["CharacterLookup"].derived["initial_image_path"] = str(tmp_path / "missing.jpg")
    with pytest.raises(ValueError, match="初始图"):
        NODE.CharacterResult().process_input("", deps, {})


def test_missing_blend_fails_for_real_run(tmp_path):
    deps = _deps(tmp_path)
    deps["BlenderAnimator"].derived["blend_path"] = str(tmp_path / "missing.blend")
    with pytest.raises(ValueError, match=".blend"):
        NODE.CharacterResult().process_input("", deps, {})


def test_dry_run_allows_missing_blend_but_requires_ai_video(tmp_path):
    deps = _deps(tmp_path, dry_run=True)
    out = NODE.CharacterResult().process_input("", deps, {})
    assert out.derived["dry_run"] is True
    assert out.derived["blend_path"] == ""
    deps["AIVideo"].derived["ai_video_path"] = str(tmp_path / "missing.mp4")
    with pytest.raises(ValueError, match="AI MP4"):
        NODE.CharacterResult().process_input("", deps, {})
