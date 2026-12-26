"""Synthetic, unprotected KAG/XP3 regression cases."""
from pathlib import Path
from threading import Lock

from core.kirikiri_repack_verifier import (
    _find_archive_payload, _translated_present, verify_kirikiri_repack_outputs,
)
from engines.base import TextItem
from engines.kirikiri.engine import KiriKiriEngine
from engines.kirikiri.spans import _extract_kirikiri_text_spans
from engines.kirikiri.xp3 import _write_xp3_patch


def _extract(path, root):
    engine = KiriKiriEngine()
    engine._script_meta = {}
    engine._meta_lock = Lock()
    return engine, engine._extract_script_file(path, root, from_xp3=False)


def test_indent_button_does_not_change_storage(tmp_path):
    path = tmp_path / "scenario.ks"
    source = '  @glink storage="次の章.ks" text="次の章"\n'
    path.write_text(source, encoding="utf-8")
    engine, items = _extract(path, tmp_path)
    assert len(items) == 1
    items[0].translated = "下一章"
    assert engine._patch_script_file(path, items)
    assert path.read_text(encoding="utf-8") == '  @glink storage="次の章.ks" text="下一章"\n'


def test_stale_locator_does_not_search_other_line(tmp_path):
    path = tmp_path / "scenario.ks"
    path.write_text("こんにちは。\nさようなら。\n", encoding="utf-8")
    engine, items = _extract(path, tmp_path)
    items[0].translated = "你好。"
    modified = "別の行。\nこんにちは。\n"
    path.write_text(modified, encoding="utf-8")
    assert not engine._patch_script_file(path, [items[0]])
    assert path.read_text(encoding="utf-8") == modified


def test_font_tags_visible_dialogue_preserves_syntax(tmp_path):
    path = tmp_path / "story" / "intro.ks"
    path.parent.mkdir()
    source = "[font size=28]日本語の台詞です。[resetfont]\n"
    path.write_text(source, encoding="utf-8")
    engine, items = _extract(path, tmp_path)
    assert [i.original for i in items] == ["日本語の台詞です。"]
    assert engine.filter_repack_items(items) == items
    items[0].translated = "这是台词。"
    assert engine._patch_script_file(path, items)
    assert path.read_text(encoding="utf-8") == "[font size=28]这是台词。[resetfont]\n"
    assert _extract_kirikiri_text_spans('[unknown storage="次の章.ks"]', script_suffix=".ks") == []


def test_verification_rejects_lossy_encoding_and_alias():
    item = TextItem(file="story/intro.ks", translated="这!")
    assert not _translated_present(b"!", item, {})
    assert _find_archive_payload("story/intro.ks", [
        (Path("a.xp3"), {"unrelated/intro.ks": b"alias"}),
        (Path("b.xp3"), {"story/intro.ks": b"exact"}),
    ]) == b"exact"
    assert _find_archive_payload("story/intro.ks", [
        (Path("a.xp3"), {"unrelated/intro.ks": b"alias"}),
    ]) is None
    assert _find_archive_payload("story/intro.ks", [
        (Path("a.xp3"), {"story/intro.ks": b"a"}),
        (Path("b.xp3"), {"story/intro.ks": b"b"}),
    ]) is None


def test_readback_checks_every_location_in_same_file(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    src = tmp_path / "source"
    src.mkdir()
    path = src / "scenario.ks"
    path.write_text("最初の台詞。\n次の台詞。\n", encoding="utf-8")
    engine, items = _extract(path, src)
    for item in items:
        item.translated = "相同译文。"
    assert engine._patch_script_file(path, items)
    _write_xp3_patch(game / "patch.xp3", src, [path])
    result = verify_kirikiri_repack_outputs(game, items, {})
    assert result["complete"]
    assert result["verified_items"] == 2
    path.write_text("相同译文。\n次の台詞。\n", encoding="utf-8")
    _write_xp3_patch(game / "patch.xp3", src, [path])
    result = verify_kirikiri_repack_outputs(game, items, {})
    assert result["hits"] == 1
    assert result["verified_items"] == 1
    assert not result["complete"]
    assert result["missing_items"][0]["line"] == 2


def test_attribute_scanner_ignores_strings_inside_storage():
    line = """@glink storage="folder text='次の章'.ks" text="本当の選択肢" """
    spans = _extract_kirikiri_text_spans(line, script_suffix=".ks")
    assert [span.text for span in spans] == ["本当の選択肢"]
