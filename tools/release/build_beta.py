"""Build the authorized Windows preview without touching the stable update feed."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.1.23-beta.1"
BASE_TAG = "v1.1.22"
BASE_SHA256 = "c9b2b39f1358fbfb584022c399abd83ce68eb85e5504f184537671fc5fa260b5"
NAME = f"EngAixt-{VERSION}-Windows-x64"
PACKAGE = ROOT / "release_artifacts"
# Never restore old application sources, frida probes, config, or user data.
ASSET_PREFIXES = (
    "_internal/_internal/tools/kirikiri/garbro/",
    "_internal/_internal/tools/kirikiri/kirikiri_tools/",
)
ASSET_FILES = {
    "_internal/_internal/tools/kirikiri/msg_tool/msg_tool.exe",
    "_internal/assets/XUnity.AutoTranslator-mono-5.6.1.zip",
    "_internal/MSVCR100.dll",
}
REQUIRED = {
    "_internal/tools/kirikiri/garbro/GARbro.Console.exe": "ec3be4eb009564c991067387a1936eaa9d4956434ed13e41c4e09a71238cd1a5",
    "_internal/tools/kirikiri/kirikiri_tools/Xp3Pack.exe": "c6f4a6f4d74cd293777cd321cefdeae88ff4dd344c4f2a0bcbc88840aa717cb6",
    "_internal/tools/kirikiri/kirikiri_tools/version.dll": "52745037818beb55ef3c3006342658080b652f81fc652020780904ed2cf358d2",
    "_internal/tools/kirikiri/msg_tool/msg_tool.exe": "62fe396780468200cb50f287fe213e697a903f0a85a91153fa3692598ae8ab5d",
    "assets/XUnity.AutoTranslator-mono-5.6.1.zip": "fefaf3e80107ffb9ccef720f2f8c97a904227ff7cf03d0ad15c3f52eb7e91c11",
    "_internal/MSVCR100.dll": "ae3cb6c6afba9a4aa5c85f66023c35338ca579b30326dd02918f9d55259503d5",
}
PRIVATE_PREVIEW_IMAGES = ("bgi.png", "unreal.png")


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def restore_assets(base: Path, root: Path = ROOT) -> list[str]:
    if digest(base) != BASE_SHA256:
        raise ValueError("Previous stable ZIP SHA-256 mismatch")
    restored = []
    with zipfile.ZipFile(base) as archive:
        for member in archive.infolist():
            name = member.filename.replace("\\", "/")
            if member.is_dir() or not name.startswith("EngAixt/"):
                continue
            name = name.removeprefix("EngAixt/")
            if not (name in ASSET_FILES or name.startswith(ASSET_PREFIXES)):
                continue
            rel = PurePosixPath(name)
            if ".." in rel.parts or rel.is_absolute() or ":" in name:
                raise ValueError(f"Unexpected archive path: {name}")
            if name.lower().endswith(".pdb"):
                continue
            if name.startswith("_internal/_internal/"):
                dest = root / name.removeprefix("_internal/")
            elif name.startswith("_internal/assets/"):
                dest = root / name.removeprefix("_internal/")
            else:
                dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, dest.open("wb") as target:
                shutil.copyfileobj(source, target)
            restored.append(str(dest.relative_to(root)))
    for relative, expected in REQUIRED.items():
        if digest(root / relative) != expected:
            raise ValueError(f"Required dependency hash mismatch: {relative}")
    # Mono adapter requests this exact name in bundled data at runtime.
    data = root / "build_data"
    data.mkdir(exist_ok=True)
    shutil.copy2(root / "assets/XUnity.AutoTranslator-mono-5.6.1.zip",
                 data / "XUnity.AutoTranslator-mono.zip")
    print(f"Restored {len(restored)} permitted dependency files from SHA-256-pinned {BASE_TAG}.")
    return restored


def write_version_info():
    (ROOT / "version_info.txt").write_text(f"""VSVersionInfo(
 ffi=FixedFileInfo(filevers=(1,1,23,1), prodvers=(1,1,23,1), mask=0x3f,
 flags=0x2, OS=0x40004, fileType=0x1, subtype=0x0, date=(0,0)),
 kids=[StringFileInfo([StringTable('080404B0', [
 StringStruct('CompanyName','EngAixt'),StringStruct('FileDescription','EngAixt'),
 StringStruct('FileVersion','{VERSION}'), StringStruct('InternalName','EngAixt'),
 StringStruct('OriginalFilename','EngAixt.exe'),StringStruct('ProductName','EngAixt'),
 StringStruct('ProductVersion','{VERSION}')])]),
 VarFileInfo([VarStruct('Translation',[2052,1200])])])
""", encoding="utf-8")


def run(args, **kwargs):
    subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def smoke(stage: Path):
    exe = stage / "EngAixt.exe"
    result = subprocess.run([str(exe), "--help"], cwd=stage, capture_output=True, timeout=90)
    if result.returncode or b"--extract-only" not in result.stdout:
        raise RuntimeError(f"Packaged CLI help failed: {result.stdout!r} {result.stderr!r}")
    with tempfile.TemporaryDirectory(prefix="engaixt-beta-smoke-") as tmp:
        work = Path(tmp)
        home = work / "home"
        home.mkdir()
        game = work / "Game"
        (game / "renpy").mkdir(parents=True)
        (game / "game").mkdir()
        source = 'label start:\n    "こんにちは、世界！"\n    return\n'
        script = game / "game" / "script.rpy"
        script.write_text(source, encoding="utf-8")
        env = {**os.environ, "USERPROFILE": str(home), "HOME": str(home),
               "LOCALAPPDATA": str(home / "AppData/Local"), "APPDATA": str(home / "AppData/Roaming"),
               "PYTHONUTF8": "1"}
        args = [str(exe), str(game), "--extract-only", "--no-launch"]
        result = subprocess.run(args, cwd=stage, env=env, capture_output=True, timeout=120)
        if result.returncode:
            raise RuntimeError(f"Packaged synthetic extraction failed: {result.stdout!r} {result.stderr!r}")
        checkpoints = list(home.glob("Downloads/.game_translator/workspaces/job_*/translation_checkpoint.json"))
        if len(checkpoints) != 1:
            raise RuntimeError(f"Checkpoint not created: {result.stdout!r} {result.stderr!r}")
        checkpoint = json.loads(checkpoints[0].read_text(encoding="utf-8"))
        if not any(item["original"] == "こんにちは、世界！" for item in checkpoint["items"]):
            raise RuntimeError("Packaged extraction did not return synthetic dialogue")
        if script.read_text(encoding="utf-8") != source:
            raise RuntimeError("Extraction unexpectedly changed the synthetic original")
    print("Packaged --help and Ren'Py synthetic extraction passed.")


def build(base: Path):
    if os.name != "nt":
        raise RuntimeError("Windows build requires a Windows CI runner")
    restored = restore_assets(base)
    write_version_info()
    run([sys.executable, "tools/release/verify_branding.py", "--source-root", str(ROOT)])
    run([sys.executable, "-m", "PyInstaller", "game-translator.spec", "--noconfirm", "--clean"])
    dist = ROOT / "dist/game-translator"
    payload = dist / "_internal"
    shutil.copy2(ROOT / "_internal/MSVCR100.dll", payload / "MSVCR100.dll")
    # Preserve the approved UI, but don't ship the two images explicitly
    # marked private-review-only in THIRD_PARTY_NOTICES.md.
    for image in PRIVATE_PREVIEW_IMAGES:
        (payload / "web/engine-icons" / image).unlink(missing_ok=True)
    run([sys.executable, "tools/release/verify_branding.py", "--source-root", str(ROOT), "--dist", str(dist)])
    for item in restored:
        relative = Path(item)
        if str(relative).replace("\\", "/") == "_internal/MSVCR100.dll":
            dest = payload / "MSVCR100.dll"
        else:
            dest = payload / relative
        if not dest.is_file() or digest(dest) != digest(ROOT / relative):
            raise ValueError(f"Missing/corrupt restored dependency: {relative}")
    for directory in ("web", "assets", "frida", "engines/assets"):
        for original in (ROOT / directory).rglob("*"):
            if (not original.is_file() or "__pycache__" in original.parts or original.suffix == ".pyc"
                or original.name in PRIVATE_PREVIEW_IMAGES):
                continue
            dest = payload / original.relative_to(ROOT)
            if not dest.is_file() or digest(dest) != digest(original):
                raise ValueError(f"Packaged source asset mismatch: {original.relative_to(ROOT)}")
    if digest(payload / "data/XUnity.AutoTranslator-mono.zip") != REQUIRED["assets/XUnity.AutoTranslator-mono-5.6.1.zip"]:
        raise ValueError("Bundled Mono payload mismatch")
    stage = PACKAGE / "stage/EngAixt"
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(dist, stage)
    (stage / "game-translator.exe").rename(stage / "EngAixt.exe")
    marker = json.dumps({"schema": 1, "app": "EngAixt", "version": VERSION}, ensure_ascii=False)
    for directory in (stage, stage / "_internal"):
        (directory / "app_version.json").write_text(marker, encoding="utf-8")
    for license_name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / license_name, stage / license_name)
    smoke(stage)
    # Check the EXE actually advertises the beta version, not just filename.
    run(["pwsh", "-NoProfile", "-Command",
         f"if ((Get-Item -LiteralPath '{stage / 'EngAixt.exe'}').VersionInfo.ProductVersion -ne '{VERSION}') {{ throw 'Incorrect PE version resource' }}"])
    zip_path = PACKAGE / f"{NAME}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(stage.rglob("*")):
            if file.is_file():
                rel = file.relative_to(stage.parent).as_posix()
                if "__pycache__" in file.parts or file.suffix in {".pyc", ".log"}:
                    if file.suffix in {".pyc", ".log"}:
                        raise ValueError(f"Local runtime data in build: {rel}")
                    continue
                archive.write(file, rel)
    with zipfile.ZipFile(zip_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC verification failed")
        if "EngAixt/EngAixt.exe" not in archive.namelist():
            raise ValueError("Missing application executable")
        stored = json.loads(archive.read("EngAixt/app_version.json"))
        if stored["version"] != VERSION:
            raise ValueError("Unexpected version marker")
    sha = digest(zip_path)
    (PACKAGE / f"{NAME}.zip.sha256").write_text(f"{sha}  {NAME}.zip\n", encoding="utf-8")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    manifest = {"app": "EngAixt", "version": VERSION, "channel": "beta", "filename": zip_path.name,
                "size": zip_path.stat().st_size, "sha256": sha, "source_commit": commit,
                "base_release": BASE_TAG, "base_sha256": BASE_SHA256}
    (PACKAGE / f"{NAME}.zip.manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Verified beta package: {zip_path.name}, {zip_path.stat().st_size} bytes, {sha}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stable_zip", type=Path)
    parser.add_argument("--verify-assets-only", action="store_true")
    ns = parser.parse_args()
    if ns.verify_assets_only:
        with tempfile.TemporaryDirectory(prefix="engaixt-assets-audit-") as tmp:
            restore_assets(ns.stable_zip.resolve(), Path(tmp))
    else:
        build(ns.stable_zip.resolve())
