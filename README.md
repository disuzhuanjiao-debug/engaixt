# EngAixt

> **仓库已迁移**：<https://github.com/disuzhuanjiao-debug/engaixt>
> 原仓库 `kbq1790595929-code/engaixt` 仅作存档，不再更新；原 star / issue 无法迁移，反馈请在本仓库提。
> 下载：[官网](https://engaixt.com/) · [最新 Release](https://github.com/disuzhuanjiao-debug/engaixt/releases/latest) · 当前 v1.1.22（Windows x64）

EngAixt 是面向 Windows 本地离线单机游戏的 AI 翻译工具：识别引擎、提取文本、交给在线或本地模型翻译，再通过静态补丁、运行时 Hook 或显示层把译文送回游戏，并尽量保留控制符、占位符与原有格式。

**第一次用？** 看 [KiriKiri 图文教程](docs/tutorial-krkr.md)，其他引擎流程基本相同。

## 支持的引擎

| 引擎 | 主要方式 |
| --- | --- |
| RPG Maker（XP/VX/VX Ace/MV/MZ） | 静态提取与回写 |
| Unity | 运行时注入，部分静态处理 |
| Ren'Py | 静态提取与回写 |
| BGI / Ethornell | 静态提取与回写 |
| KiriKiri | 运行时 Hook，实验性 XP3 回写 |
| Wolf RPG | 静态提取与回写 |
| Godot | 静态处理，部分运行时 |
| GameMaker | 运行时翻译 |
| Unreal Engine | 静态文本资源处理 |
| TyranoScript | 静态提取与回写 |

不同版本与资源格式覆盖有差异；遇到兼容性问题请先生成诊断报告，再附日志反馈。

## 使用方式

Windows 10/11 x64 从 [Releases](https://github.com/disuzhuanjiao-debug/engaixt/releases) 或官网下载，解压运行 `EngAixt.exe`。源码运行需 Python 3.12：

```powershell
python -m pip install -r requirements.txt
python app.py
```

在线翻译需自备模型 API Key；也可安装本地模型组件离线翻译。请求直连你选择的模型服务。

## 项目范围

仅用于本机已安装的离线单机游戏，不用于联网游戏、反作弊、账号或授权绕过、DRM、受保护资源解密，也不分发游戏原始资源。仓库不含游戏资源、提取文本、翻译库、模型权重或游戏密钥。

## 许可证

GPLv3，见 [LICENSE](LICENSE)；第三方许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 官网与维护

- 下载页 <https://engaixt.com/>，更新清单 <https://engaixt.com/updates/latest.json>
- 官网为 Cloudflare Pages 静态站，部署：`npx wrangler pages deploy . --project-name=engaixt --branch=main`
- 发版：`tools/release/release.ps1 -Version x.y.z -Deploy`

## Linux 原生预览（实验性，不替代 Windows 版）

Linux x86-64 / Python 3.12，源码运行，需要可用的 X11/Wayland 桌面、Tk 和 Qt 系统运行库。
建议在独立 Python 虚拟环境中安装：

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-linux.txt
python app.py
```

目前仅开放可读、未打包的 Ren'Py `.rpy` 静态脚本（允许与源码对应的 `.rpyc`），
支持选择目录、提取、使用已有在线模型翻译和从 JSON 回填。此预览不自动启动游戏；
可通过游戏库打开确定的 Linux 原生入口或手动启动翻译后的游戏。未验证的引擎、实时 Hook、
Windows EXE、Windows 工具安装/升级以及本地 GGUF 组件的一键安装暂不开放。
不需要启动原游戏即可验证可读脚本的静态提取/回填：

```bash
python main.py /path/to/renpy-game --extract-only --no-launch
python main.py /path/to/renpy-game --from-json /path/to/translation_checkpoint.json --no-launch
```

此路线不承诺已通过完整游戏运行验证；使用合法持有的游戏副本进行实测。Windows 发布与测试策略不变。
