from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def test_engine_icon_assets_and_family_aliases():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for engine family mapping")
    script = '''
const assert = require("node:assert/strict");
const icons = require(process.argv[1]);
const cases = {bgi:"bgi", Ethornell:"bgi", "Ren'Py":"renpy", rpgmaker:"rpgmaker",
  rpgmaker_rgss:"rpgmaker", xunity_realtime:"unity", unity_arch000_lua:"unity",
  godot_pck:"godot", godot_frida:"godot", "吉里吉里":"kirikiri", wolf:"wolf",
  tyrano:"tyrano", gamemaker:"gamemaker", unreal:"unreal", generic:"generic",
  "../../evil.png":"generic"};
for (const [input, expected] of Object.entries(cases)) assert.equal(icons.family(input), expected);
console.log(JSON.stringify(icons.logos));
'''
    proc = subprocess.run([node, "-e", script, str(WEB / "engine_icons.js")],
                          capture_output=True, text=True, check=True)
    logos = json.loads(proc.stdout)
    assert len(logos) == 10
    for image in logos.values():
        path = WEB / "engine-icons" / image
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_engine_icon_integration_stays_local_and_has_fallback():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    code = (WEB / "app.js").read_text(encoding="utf-8")
    icon_code = (WEB / "engine_icons.js").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert html.index('src="engine_icons.js"') < html.index('src="app.js"')
    assert 'id="eng-mark"' in html
    assert 'EngineIcons.create(info.name || info.label)' in code
    assert 'EngineIcons.create(games[i]?.engine)' in code
    assert 'EngineIcons.renderHelp()' in code
    assert 'image.addEventListener("error",' in icon_code
    assert 'image.src = "engine-icons/bgi-monogram.png"' in icon_code
    assert (WEB / "engine-icons/bgi-monogram.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert 'image.src = "engine-icons/" + logos[key]' in icon_code
    assert 'object-fit: contain' in css
