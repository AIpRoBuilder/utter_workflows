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


def _files(tmp_path: Path, rel="video.mp4", png="preview.png", blend="scene.blend", dry_run=False):
    files = {}
    for name, data in (("video.mp4", b"mp4"), ("preview.png", b"png"), ("scene.blend", b"BLENDER")):
        p = tmp_path / name
        p.write_bytes(data)
    files["video"] = str(tmp_path / rel)
    files["preview"] = str(tmp_path / png)
    files["blend"] = "" if dry_run else str(tmp_path / blend)
    return files


def _deps(tmp_path: Path, found=False, dry_run=False):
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
            "blend_path": files["blend"] if found else "",
        }),
        "ActionPlan": StepRunOutput(card={}, derived={
            "mode": "preset", "preset": "wave", "action_label": "挥手",
            "action_text": "挥手", "duration_seconds": 4.0, "fps": 24,
            "frame_count": 96, "keyframes": [], "needs_seat": False,
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": files["video"], "video_relpath": "runs/r/media/video.mp4",
            "video_width": 720, "video_height": 720, "video_duration": 4.0,
            "preview_path": files["preview"], "preview_relpath": "runs/r/media/preview.png",
            "blend_path": files["blend"], "blend_relpath": "runs/r/media/scene.blend",
            "duration_seconds": 4.0, "fps": 24, "frame_count": 96,
            "width": 720, "height": 720, "dry_run": dry_run,
        }),
    }


def test_identity():
    node = NODE.CharacterResult
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest", "CharacterLookup", "ActionPlan", "BlenderAnimator"]
    assert node.INPUT_REQUIRED is False


def test_new_character_emits_archive_record(tmp_path):
    out = NODE.CharacterResult().process_input("", _deps(tmp_path), {})
    d = out.derived
    assert d["reused"] is False
    assert d["archive_required"] is True
    assert d["dry_run"] is False
    archive = d["archive"]
    assert archive["library_id"] == "char_abc1234567"
    assert archive["blend_path"] == "char_abc1234567/char_abc1234567.blend"
    assert archive["preview_path"] == "char_abc1234567/preview.png"
    assert archive["source_preview_path"].endswith("preview.png")
    assert archive["library_entry"]["name"] == "小岚"
    assert out.card["kind"] == "video"
    assert out.card["media"] == "runs/r/media/video.mp4"
    assert d["blend_path"].endswith("scene.blend")


def test_reused_character_has_no_archive_record(tmp_path):
    out = NODE.CharacterResult().process_input("", _deps(tmp_path, found=True), {})
    d = out.derived
    assert d["reused"] is True
    assert d["archive_required"] is False
    assert d["archive"] is None
    assert d["character_source"] == "library"
    assert "复用本地角色" in out.card["summary"]


def test_missing_video_fails(tmp_path):
    deps = _deps(tmp_path)
    deps["BlenderAnimator"].derived["video_path"] = str(tmp_path / "missing.mp4")
    with pytest.raises(ValueError, match="MP4"):
        NODE.CharacterResult().process_input("", deps, {})


def test_missing_blend_fails_for_real_run(tmp_path):
    deps = _deps(tmp_path)
    deps["BlenderAnimator"].derived["blend_path"] = str(tmp_path / "missing.blend")
    with pytest.raises(ValueError, match=".blend"):
        NODE.CharacterResult().process_input("", deps, {})


def test_dry_run_allows_missing_blend_but_still_requires_video(tmp_path):
    deps = _deps(tmp_path, dry_run=True)
    out = NODE.CharacterResult().process_input("", deps, {})
    assert out.derived["dry_run"] is True
    assert out.derived["blend_path"] == ""
    deps["BlenderAnimator"].derived["video_path"] = str(tmp_path / "missing.mp4")
    with pytest.raises(ValueError, match="MP4"):
        NODE.CharacterResult().process_input("", deps, {})
