# Third-Party Notices

EngAixt is distributed under the **GNU General Public License v3.0**. See
[`LICENSE`](LICENSE). This file records the third-party projects used by the
public source tree and its runtime assets.

## Behavioral references

The KiriKiri runtime hooks are written against the engine's own calling
conventions. No third-party hook implementation is copied into this repository.

## Runtime components

- **BepInEx** — <https://github.com/BepInEx/BepInEx> — used by Unity runtime
  injection paths. Patched assemblies under `assets/bepinex_patches/` retain
  their upstream notices.
- **XUnity.AutoTranslator** — <https://github.com/bbepis/XUnity.AutoTranslator>
  — MIT. EngAixt's Unity fallback plugin is implemented independently.
- **UberWolf** — <https://github.com/Sinflower/UberWolf> — MIT. The public tree
  contains the runtime executable and license notice used by EngAixt; the
  complete upstream build checkout is maintained separately.

## Sidecars

The application can download or assemble external tools on demand. These tools
remain independent programs and are not linked into EngAixt:

- GARbro / GARbro Mod — MIT
- KirikiriTools — MIT
- VNTextPatch / VNTextProxy — MIT
- msg-tool — GPL-3.0
- RPGMakerDecrypter — MIT
- rpgm-archive-decrypter / rpgmad — WTFPL

Source URLs and the detailed KiriKiri notices are recorded under
`_internal/licenses/`.

## Fonts

- **Source Han Sans / 思源黑体** — SIL Open Font License 1.1. See
  `assets/SOURCE_HAN_SANS_LICENSE.txt`.
- **Noto Sans CJK** — SIL Open Font License 1.1. See
  `assets/xunity_fonts/NOTO_SANS_CJK_OFL.txt`.

## Engine identification marks (local UI preview)

The images in `web/engine-icons/` are used only to identify compatible engine
families, not as the EngAixt logo or as a claim of endorsement. They retain
upstream copyright and trademark rights independently of the EngAixt GPLv3
code. Review each applicable logo/trademark permission before distributing
this preview publicly; if permission is unavailable, omit that image and the
UI displays a text abbreviation automatically.

| File | Source / attribution |
| --- | --- |
| `renpy.png` | [Official Ren'Py site favicon](https://www.renpy.org/static/favicon.ico), converted to PNG; [Ren'Py license information](https://www.renpy.org/doc/html/license.html). |
| `godot.png` | [Godot official favicon](https://godotengine.org/assets/favicon.png), Godot logo copyright (c) 2017 Andrea Calabró, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); [brand guidelines](https://godotengine.org/press/). |
| `unity.png` | [Unity official favicon](https://unity.com/favicon.ico), converted to PNG; Unity mark remains Unity's. |
| `rpgmaker.png` | Default RPG Maker MV game icon (pixel hero on green terrain block). Matching 128×128 assets from [RMMV-Battle-System-JS](https://github.com/xuyanwen2012/RMMV-Battle-System-JS/blob/master/icon/icon.png) and [ResidentRoboticEvil](https://github.com/MechaDragonX/ResidentRoboticEvil/blob/main/icon/icon.png) validate the original default icon; underlying artwork belongs to the RPG Maker rights holders. |
| `gamemaker.png` | [GameMaker official touch icon](https://gamemaker.io/next/images/icons/apple-touch-icon.png), GameMaker brand owner. |
| `tyrano.png` | [TyranoScript official favicon](https://tyrano.jp/favicon.ico), converted to PNG. |
| `kirikiri.png` | Original blue 64×64 dual-fish frame from the [KiriKiri 2 upstream ICO](https://github.com/krkrz/krkr2/blob/master/kirikiri2/trunk/kirikiri2/src/core/environ/win32/krkr.ico), converted to PNG. Icon artwork: MIK ([upstream credits](https://krkrz.github.io/krkr2doc/kr2doc/contents/Copyrights.html)). |
| `wolf.png` | Original red 32×32 game application icon (PE group icon 100) extracted without running Game.exe from [SmokingWOLF official v3.740 mini release](https://github.com/smokingwolf/tool_wolf_rpg_editor/releases/tag/v3.740), converted to PNG. SmokingWOLF retains applicable rights. |
| `unreal.png` | [Epic Games official branding package](https://cdn2.unrealengine.com/BrandingMedia%2FLogos%2FUnreal_Engine_Logos-194aec037564e2e849650161de30d5a294a592ee.zip), white original lockup scaled to 256 px. For private review only, obtain/verify [Epic branding permission](https://www.unrealengine.com/branding-guidelines-and-trademark-usage) before public release. |
| `bgi.png` | AI-generated fan-art portrait of Mashiro Arisaka from Aokana, for private compatibility UI review only. Character rights remain with sprite and applicable rights holders. [Official character reference](https://sprite.net/characters/mashiro); verify permission before public distribution. Not an official BGI logo. |
| `bgi-monogram.png` | EngAixt-specific original AI-generated BGI compatibility mark, used automatically if the fan-art portrait is omitted from the build. |

## Not included

No game resources, extracted game text, translation databases, model weights,
per-game keys, API keys, or user runtime data are distributed with this
repository.
