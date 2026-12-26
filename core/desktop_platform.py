"""Small OS boundary for native desktop and Linux preview entry points."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def dialog_path(value: str) -> str:
    """Tk returns forward slashes on Windows too; POSIX paths must remain intact."""
    return value.replace("/", "\\") if value and sys.platform == "win32" else (value or "")


def open_desktop_path(value: str | Path) -> None:
    path = Path(value).resolve()
    if sys.platform == "win32":
        os.startfile(str(path))
    elif is_linux():
        opener = shutil.which("xdg-open")
        if not opener:
            raise RuntimeError("Linux 桌面缺少 xdg-open，请手动打开目录")
        subprocess.Popen([opener, str(path)], start_new_session=True)
    else:
        raise RuntimeError("当前平台不支持打开目录")


def _is_native_entry(path: Path) -> bool:
    if not path.is_file() or path.suffix.lower() in {".exe", ".bat", ".cmd", ".dll"}:
        return False
    if not os.access(path, os.X_OK):
        return False
    try:
        with path.open("rb") as stream:
            header = stream.read(4)
        return header == b"\x7fELF" or header.startswith(b"#!")
    except OSError:
        return False


def find_linux_game_entry(value: str | Path) -> Path | None:
    """Prefer explicit executable or unambiguous top-level native launcher."""
    path = Path(value)
    if path.is_file():
        return path.resolve() if _is_native_entry(path) else None
    if not path.is_dir():
        return None
    candidates = sorted(p for p in path.iterdir() if _is_native_entry(p))
    preferred = [p for p in candidates if p.stem.casefold() == path.name.casefold()]
    if len(preferred) == 1:
        return preferred[0].resolve()
    if len(candidates) == 1:
        return candidates[0].resolve()
    return None


def linux_static_route_error(value: str | Path, injector: str | None = None) -> str:
    """Conservative user-facing boundary: only proven plain Ren'Py scripts in v0."""
    if not is_linux():
        return ""
    if injector and injector.lower() not in {"auto", "none"}:
        return "Linux 预览版尚不支持运行时注入，请使用静态翻译。"
    from core.detector import detect_engine
    from core.path_resolver import resolve_game_path

    path = Path(resolve_game_path(value))
    if not path.exists():
        return "游戏文件或目录不存在。"
    root = path if path.is_dir() else path.parent
    if path.is_file() and not _is_native_entry(path):
        return "Linux 预览版请选择已解压的游戏目录或 Linux 原生启动程序。"
    engine = detect_engine(root)
    if getattr(engine, "name", "") != "renpy":
        return "Linux 预览版目前仅验证 Ren'Py 静态脚本；其他引擎请使用 Windows 版。"
    game_dir = root / "game" if (root / "game").is_dir() else root
    if not any(game_dir.glob("*.rpy")) or any(game_dir.glob("*.rpa")) or any(not p.with_suffix(".rpy").is_file() for p in game_dir.glob("*.rpyc")):
        return "Linux 预览版仅支持未打包的 Ren'Py .rpy 脚本（暂不支持 .rpa 或缺少源码的 .rpyc）。"
    return ""
