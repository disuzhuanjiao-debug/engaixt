"""Packaged Windows CLI writes Chinese help into redirected pipes."""
import os
from pathlib import Path
import subprocess
import sys


def test_cli_help_redirected_from_legacy_encoding():
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
    result = subprocess.run([sys.executable, str(root / "main.py"), "--help"],
                            cwd=root, env=env, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    output = result.stdout.decode("utf-8")
    assert "游戏翻译工具" in output
    assert "--extract-only" in output
