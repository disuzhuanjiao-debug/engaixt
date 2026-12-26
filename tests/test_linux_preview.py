from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
from core import desktop_platform as desktop


def test_dialog_paths_keep_platform_native(monkeypatch):
    monkeypatch.setattr(desktop.sys, "platform", "linux")
    assert desktop.dialog_path("/home/user/游戏 A") == "/home/user/游戏 A"
    monkeypatch.setattr(desktop.sys, "platform", "win32")
    assert desktop.dialog_path("C:/游戏 A") == "C:\\游戏 A"


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="native Linux entry")
def test_native_entry_rejects_windows_and_ambiguous_files(tmp_path):
    launcher = tmp_path / "Game.sh"
    launcher.write_text("#!/bin/sh\nexit 0\n")
    launcher.chmod(0o755)
    windows = tmp_path / "Game.exe"
    windows.write_bytes(b"MZ")
    windows.chmod(0o755)
    assert desktop.find_linux_game_entry(windows) is None
    assert desktop.find_linux_game_entry(tmp_path) == launcher
    other = tmp_path / "other.sh"
    other.write_text("#!/bin/sh\nexit 0\n")
    other.chmod(0o755)
    assert desktop.find_linux_game_entry(tmp_path) is None
    assert desktop.find_linux_game_entry(launcher) == launcher


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="native Linux CLI")
def test_linux_cli_renpy_checkpoint_roundtrip(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    game = tmp_path / "日本語 Game"
    (game / "renpy").mkdir(parents=True)
    (game / "game").mkdir()
    script = game / "game" / "script.rpy"
    source = 'label start:\n    "こんにちは、世界！"\n    return\n'
    script.write_text(source, encoding="utf-8")
    # A previously compiled script alongside its source is allowed, and no
    # decompiler should be needed merely to extract the readable text.
    (script.with_suffix(".rpyc")).write_bytes(b"unneeded compiled script fixture")
    env = {**os.environ, "HOME": str(home), "PYTHONUTF8": "1"}

    def run(*args):
        return subprocess.run([sys.executable, str(ROOT / "main.py"), str(game), *args],
                              cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)

    extracted = run("--extract-only", "--no-launch")
    assert extracted.returncode == 0, extracted.stdout + extracted.stderr
    assert script.read_text(encoding="utf-8") == source
    checkpoint, = (home / "Downloads" / ".game_translator" / "workspaces").glob("job_*/translation_checkpoint.json")
    data = json.loads(checkpoint.read_text(encoding="utf-8"))
    assert data["items"][0]["original"] == "こんにちは、世界！"
    data["items"][0]["translated"] = "你好，世界！"
    data["translated_count"] = 1
    checkpoint.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    patched = run("--from-json", str(checkpoint), "--no-launch")
    assert patched.returncode == 0, patched.stdout + patched.stderr
    assert script.read_text(encoding="utf-8") == 'label start:\n    "你好，世界！"\n    return\n'
    assert run("--injector", "frida").returncode == 2
    restored = subprocess.run([sys.executable, "-c",
        "from core.manifest import uninstall_game_translation; from pathlib import Path; import sys; uninstall_game_translation(Path(sys.argv[1]))",
        str(game)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert restored.returncode == 0, restored.stdout + restored.stderr
    assert script.read_text(encoding="utf-8") == source


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux UI boundary")
def test_linux_blocks_windows_update_and_hooks(monkeypatch):
    from app import Api
    api = Api()
    monkeypatch.setattr(api._tasks, "submit", lambda *_a, **_kw: pytest.fail("Windows task started"))
    assert api.run_realtime("/no-game") is False
    assert api.update_app() is False
    assert api.install_tools() is False
    assert api.start_background_tool_update_check() is False
    assert api.get_app_update_info()["can_apply_update"] is False


def test_renpy_repack_uses_current_workspace_not_historical_source(tmp_path):
    from engines.base import TextItem
    from engines.renpy import RenPyEngine
    original = tmp_path / "previous" / "original"
    current = tmp_path / "current" / "original"
    original.mkdir(parents=True)
    current.mkdir(parents=True)
    source = '    "こんにちは！"\n'
    for folder in (original, current):
        (folder / "script.rpy").write_text(source, encoding="utf-8")
    item = TextItem(file="script.rpy", key="line_0", original="こんにちは！",
                    translated="你好！", line=1, meta={"source_dir": str(original)})
    RenPyEngine().repack([item], current.parent)
    assert (original / "script.rpy").read_text(encoding="utf-8") == source
    assert (current / "script.rpy").read_text(encoding="utf-8") == '    "你好！"\n'
    item.file = "../../previous/original/script.rpy"
    with pytest.raises(ValueError):
        RenPyEngine().repack([item], current.parent)
