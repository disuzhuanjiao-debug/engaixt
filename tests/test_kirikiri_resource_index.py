"""Ordinary XP3 source identity, no protected data or external binaries."""
import json
from pathlib import Path

import pytest

from engines.kirikiri.engine import KiriKiriEngine
from engines.kirikiri.resource_index import ResourceIndex
from engines.kirikiri.xp3 import _read_xp3_index, _select_script_xp3_files, _write_xp3_patch
from core.kirikiri_repack_verifier import verify_kirikiri_repack_outputs


def _game(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    (game / "krkr.exe").write_bytes(b"MZ")
    return game


def _archive(tmp_path, game, name, files):
    source = tmp_path / (name + ".source")
    source.mkdir()
    paths = []
    for rel, text in files.items():
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        paths.append(path)
    archive = game / name
    _write_xp3_patch(archive, source, paths)
    return archive


def _unpack(tmp_path, game):
    engine = KiriKiriEngine()
    workspace = tmp_path / "workspace"
    items = engine.unpack(game, workspace)
    report = json.loads((workspace / "kirikiri_meta" / "kirikiri_resource_index.json").read_text())
    return engine, workspace, items, report


def test_base_and_media_named_archives_are_inspected(tmp_path):
    game = _game(tmp_path)
    data = _archive(tmp_path, game, "data.xp3", {"scenario/a.ks": "最初の台詞。"})
    base = _archive(tmp_path, game, "base.xp3", {"scenario/b.ks": "次の台詞。"})
    se = _archive(tmp_path, game, "se.xp3", {"scenario/c.ks": "最後の台詞。"})
    assert set(_select_script_xp3_files([data, base, se])) == {data, base, se}
    engine, workspace, items, report = _unpack(tmp_path, game)
    assert {i.original for i in items} == {"最初の台詞。", "次の台詞。", "最後の台詞。"}
    assert {i.meta["kirikiri_resource"]["container"] for i in items} == {"data.xp3", "base.xp3", "se.xp3"}
    assert len(report["resources"]) == 3


def test_same_path_different_contents_blocked_and_distinct_paths_preserved(tmp_path):
    game = _game(tmp_path)
    _archive(tmp_path, game, "data.xp3", {
        "scenario/shared.ks": "最初の台詞。", "scenario/main/intro.ks": "主な台詞。",
    })
    _archive(tmp_path, game, "base.xp3", {
        "scenario/shared.ks": "別の台詞。", "scenario/route/intro.ks": "別ルート。",
    })
    engine, workspace, items, report = _unpack(tmp_path, game)
    decision = report["resources"]["scenario/shared.ks"]
    assert decision["status"] == "conflict"
    assert decision["priority"] == "unknown"
    assert {s["container"] for s in decision["sources"]} == {"data.xp3", "base.xp3"}
    assert not (workspace / "original/scenario/shared.ks").exists()
    assert {i.file for i in items} == {"scenario/main/intro.ks", "scenario/route/intro.ks"}
    for item in items:
        item.translated = "汉语对白。"
    engine.repack(items, workspace)
    names = {entry.name for entry in _read_xp3_index(game / "patch.xp3").entries}
    assert names == {"scenario/main/intro.ks", "scenario/route/intro.ks"}
    result = verify_kirikiri_repack_outputs(game, items, {})
    assert result["complete"]
    assert result["resource_conflicts"] == ["scenario/shared.ks"]
    assert not result["resource_coverage_complete"]


def test_byte_identical_sources_are_explicitly_equivalent(tmp_path):
    game = _game(tmp_path)
    for name in ("data.xp3", "base.xp3"):
        _archive(tmp_path, game, name, {"scenario/shared.ks": "同じ台詞。"})
    _, _, items, report = _unpack(tmp_path, game)
    decision = report["resources"]["scenario/shared.ks"]
    assert decision["status"] == "equivalent"
    assert decision["priority"] == "not_inferred"
    assert len(decision["sources"]) == 2 and len(items) == 1


def test_case_variant_and_loose_archive_collision_are_ambiguous(tmp_path):
    game = _game(tmp_path)
    _archive(tmp_path, game, "data.xp3", {"scenario/Shared.ks": "最初の台詞。"})
    _archive(tmp_path, game, "base.xp3", {"scenario/shared.ks": "最初の台詞。"})
    (game / "scenario").mkdir()
    (game / "scenario/Shared.ks").write_text("最初の台詞。", encoding="utf-8")
    _, _, items, report = _unpack(tmp_path, game)
    assert not items
    assert report["resources"]["scenario/shared.ks"]["status"] == "conflict"
    assert len(report["resources"]["scenario/shared.ks"]["sources"]) == 3
    assert (game / "scenario/Shared.ks").exists()


def test_original_patch_is_inventoried_and_never_overwritten(tmp_path):
    game = _game(tmp_path)
    patch = _archive(tmp_path, game, "patch.xp3", {"scenario/intro.ks": "原ゲームの台詞。"})
    before = patch.read_bytes()
    engine, workspace, items, report = _unpack(tmp_path, game)
    assert report["resources"]["scenario/intro.ks"]["selected"]["container"] == "patch.xp3"
    items[0].translated = "原游戏台词。"
    with pytest.raises(RuntimeError, match="patch.xp3"):
        engine.repack(items, workspace)
    assert patch.read_bytes() == before


def test_plain_external_fallback_visits_all_candidates(tmp_path, monkeypatch):
    engine = KiriKiriEngine()
    engine._resource_index = ResourceIndex()
    original = tmp_path / "original"
    original.mkdir()
    archives = [tmp_path / "data.xp3", tmp_path / "base.xp3"]
    for archive in archives:
        engine._resource_index.add(f"scenario/{archive.stem}.ks", archive.name, None, method="indexed_unreadable")
    calls = []
    def fake_external(stage, candidates):
        archive, = candidates
        calls.append(archive.name)
        path = stage / f"scenario/{archive.stem}.ks"
        path.parent.mkdir(parents=True)
        path.write_text("台詞です。", encoding="utf-8")
        return True
    monkeypatch.setattr(engine, "_try_extract_xp3", fake_external)
    assert engine._try_extract_plain_archives_external(original, archives)
    assert calls == ["data.xp3", "base.xp3"]
    assert len(list(original.rglob("*.ks"))) == 2


def test_checkpoint_rejects_changed_source_archive(tmp_path):
    game = _game(tmp_path)
    archive = _archive(tmp_path, game, "data.xp3", {"scenario/intro.ks": "最初の台詞。"})
    engine, workspace, items, _ = _unpack(tmp_path, game)
    items[0].translated = "第一句。"
    archive.write_bytes(archive.read_bytes() + b"changed")
    with pytest.raises(RuntimeError, match="XP3"):
        engine.repack(items, workspace)
    assert not (game / "patch.xp3").exists()


def test_plain_loose_resource_uses_exact_game_path_for_readback(tmp_path):
    game = _game(tmp_path)
    path = game / "scenario.ks"
    path.write_text("最初の台詞。", encoding="utf-8")
    engine, workspace, items, _ = _unpack(tmp_path, game)
    item, = items
    assert not item.meta["from_xp3"]
    assert item.meta["kirikiri_resource"]["output"] == "loose"
    item.translated = "第一句台词。"
    engine.repack(items, workspace)
    path.write_bytes((workspace / "original/scenario.ks").read_bytes())
    assert verify_kirikiri_repack_outputs(game, items, {})["complete"]


def test_runtime_cleanup_preserves_unowned_original_patch(tmp_path):
    from types import SimpleNamespace
    from core.pipeline_runtime_stage import disable_kirikiri_static_patch_artifacts_for_runtime
    game = _game(tmp_path)
    patch = _archive(tmp_path, game, "patch.xp3", {"scenario/intro.ks": "元の台詞。"})
    before = patch.read_bytes()
    disable_kirikiri_static_patch_artifacts_for_runtime(
        SimpleNamespace(diagnostics=None), game, KiriKiriEngine()
    )
    assert patch.read_bytes() == before
    assert not patch.with_name("patch.xp3.disabled_runtime_overlay").exists()


def test_existing_readable_text_wrapper_retains_raw_identity_and_blocks_conflicts(tmp_path):
    from engines.kirikiri.codec import _scramble_kirikiri_text
    from engines.kirikiri.resource_index import digest

    game = _game(tmp_path)
    rel = "scenario/intro.ks"
    raw = _scramble_kirikiri_text("最初の台詞。\n", 1)
    src = tmp_path / "wrapped"
    file = src / rel
    file.parent.mkdir(parents=True)
    file.write_bytes(raw)
    _write_xp3_patch(game / "data.xp3", src, [file])

    _, workspace, items, report = _unpack(tmp_path, game)
    item, = items
    selected = report["resources"][rel]["selected"]
    assert selected["sha256"] == digest(raw)
    assert selected["encoding"] == "kirikiri-scramble-1"
    assert (workspace / "original" / rel).read_bytes() == raw
    assert item.meta["kirikiri_resource"] == selected

    # A different raw representation with the same visible text is not
    # byte-equivalent and must not silently win by archive iteration order.
    _archive(tmp_path, game, "base.xp3", {rel: "最初の台詞。\n"})
    _, _, items, report = _unpack(tmp_path, game)
    assert not items
    assert report["resources"][rel]["status"] == "conflict"
