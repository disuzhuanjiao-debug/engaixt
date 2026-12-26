"""Verification for KiriKiri static patch outputs.

The verifier deliberately reads the generated XP3 payloads instead of
assuming that a successful repack command means that the game can load the
translated scripts.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from engines.kirikiri.codec import (
    _decode_kirikiri_sjis_tunnel_text,
    _kirikiri_placeholder_token,
)
from engines.kirikiri.xp3 import _is_generated_kirikiri_patch_archive, _read_xp3_entry_bytes, _read_xp3_index
from utils.kirikiri_psb import extract_kirikiri_scn_texts


def verify_kirikiri_repack_outputs(
    game_path: Path,
    translated: list,
    result: dict[str, Any],
    *,
    runtime_resource_overlay: bool = False,
) -> dict[str, Any]:
    game_dir = game_path if game_path.is_dir() else game_path.parent
    meta_dir = game_dir / "_translation_meta"
    files = _group_items(translated)
    static_diag = _read_json(meta_dir / "kirikiri_static_xp3_rebuild.json")
    resource_report = _read_json(meta_dir / "kirikiri_resource_index.json")
    resource_conflicts = [
        rel for rel, decision in (resource_report.get("resources") or {}).items()
        if isinstance(decision, dict) and decision.get("status") == "conflict"
    ]
    resource_unknown_archives = [
        name for name, status in (resource_report.get("archives") or {}).items()
        if status != "ordinary_index"
    ]
    placeholder_map = _read_placeholder_map(meta_dir / "kirikiri_placeholder_map.tsv")
    tunnel_table = _read_tunnel_table(game_dir, meta_dir)

    archive_candidates = _archive_candidates(game_dir, meta_dir, static_diag)
    if resource_report:
        root_patch = game_dir / "patch.xp3"
        if root_patch.exists() and not _is_generated_kirikiri_patch_archive(root_patch):
            archive_candidates = [p for p in archive_candidates if p != root_patch]
    loose_patch = meta_dir / "kirikiri_patch"
    manifest = meta_dir / "kirikiri_patch_manifest.txt"
    archive_reports: list[dict[str, Any]] = []
    loaded_archives: list[tuple[Path, dict[str, bytes]]] = []

    for archive in archive_candidates:
        report: dict[str, Any] = {
            "path": _relative_or_name(archive, game_dir),
            "exists": archive.is_file(),
            "readable": False,
            "entries": 0,
            "error": "",
        }
        if archive.is_file():
            try:
                index = _read_xp3_index(archive)
                payloads: dict[str, bytes] = {}
                for entry in index.entries:
                    name = _normalize(entry.name)
                    data = _read_xp3_entry_bytes(archive, entry)
                    if name in payloads and payloads[name] != data:
                        raise ValueError("conflicting exact XP3 entry: " + name)
                    payloads[name] = data
                report.update({"readable": True, "entries": len(index.entries)})
                loaded_archives.append((archive, payloads))
            except Exception as exc:
                report["error"] = str(exc)
        archive_reports.append(report)

    hits = 0
    checked = 0
    verified_items = 0
    missing_items = []
    matched_files: list[str] = []
    missing_files: list[str] = []
    for rel, items in files.items():
        archive_copies = [payloads[rel] for _, payloads in loaded_archives if rel in payloads]
        payload = _find_archive_payload(rel, loaded_archives)
        loose = _find_loose_payload(loose_patch, rel)
        if not archive_copies:
            payload = loose
        elif loose is not None and loose != payload:
            payload = None
        ordinary = [(getattr(item, "meta", {}) or {}).get("kirikiri_resource") for item in items]
        if ordinary and all(isinstance(source, dict) and source.get("output") == "loose"
                            and source.get("path") == rel for source in ordinary):
            actual = _find_loose_payload(game_dir, rel)
            if archive_copies and any(copy != actual for copy in archive_copies):
                payload = None
            else:
                payload = actual
        if payload is None:
            missing_files.append(rel)
        else:
            checked += 1
            matched_files.append(rel)
            if any(_translated_present(payload, item, placeholder_map, tunnel_table) for item in items):
                hits += 1
        for item in items:
            if payload is not None and _verify_item_location(payload, item):
                verified_items += 1
            else:
                missing_items.append({"file": rel, "key": str(getattr(item, "key", "")),
                                      "line": getattr(item, "line", 0)})

    rebuilt_files = _rebuilt_files(static_diag)
    expected_count = len(files)
    archive_readable = any(report["readable"] for report in archive_reports)
    invalid_archives = [
        str(report["path"])
        for report in archive_reports
        if report["exists"] and not report["readable"]
    ]
    patch_exists = any(report["exists"] for report in archive_reports) or loose_patch.is_dir()
    result.update({
        "checked": bool(checked or archive_readable or loose_patch.is_dir()),
        "hits": hits,
        "files_checked": checked,
        "patch_exists": patch_exists,
        "invalid_archives": invalid_archives,
        "expected_files": expected_count,
        "expected_items": sum(len(group) for group in files.values()),
        "verified_items": verified_items,
        "missing_items": missing_items[:200],
        "complete": not missing_items and not invalid_archives and bool(files),
        # Complete means only the eligible translated locations were verified.
        # Coverage can independently be incomplete due to ambiguous resources.
        "resource_coverage_complete": bool(resource_report) and not resource_conflicts and not resource_unknown_archives,
        "resource_conflicts": resource_conflicts,
        "resource_unknown_archives": resource_unknown_archives,
        "matched_files": matched_files[:200],
        "missing_files": missing_files[:200],
        "archive_reports": archive_reports,
        "rebuilt_archives": list(static_diag.get("rebuilt_archives") or []),
        "rebuilt_files": rebuilt_files[:200],
        "manifest": str(manifest) if manifest.exists() else "",
        "patch_dir": str(loose_patch) if loose_patch.is_dir() else "",
        "patch_xp3": _first_existing_archive(archive_candidates, game_dir),
        "note": (
            "KiriKiri runtime overlay resource verification"
            if runtime_resource_overlay
            else "KiriKiri static archive/loose patch verification"
        ),
    })

    if rebuilt_files:
        result["source_archive_rewrite_verified"] = _verify_rebuilt_sources(
            game_dir, static_diag, files, placeholder_map, tunnel_table
        )
    else:
        result["source_archive_rewrite_verified"] = None

    return result


def _group_items(items: list) -> dict[str, list]:
    grouped: dict[str, list] = {}
    for item in items:
        rel = _normalize(str(getattr(item, "file", "") or ""))
        if rel:
            grouped.setdefault(rel, []).append(item)
    return grouped


def _archive_candidates(game_dir: Path, meta_dir: Path, static_diag: dict[str, Any]) -> list[Path]:
    candidates: list[Path] = []
    for path in (game_dir / "patch.xp3", meta_dir / "kirikiri_patch.xp3"):
        if path not in candidates:
            candidates.append(path)
    for value in static_diag.get("rebuilt_archives") or []:
        rel = _normalize(str(value))
        if not rel or rel.startswith("../") or "/../" in rel:
            continue
        path = game_dir / rel
        if path not in candidates:
            candidates.append(path)
    return candidates


def _find_archive_payload(rel: str, archives: list[tuple[Path, dict[str, bytes]]]) -> bytes | None:
    matches = [payloads[rel] for _path, payloads in archives if rel in payloads]
    # Exact resource identity only; conflicting bytes are not evidence of
    # which archive the engine actually loads.
    if matches and all(payload == matches[0] for payload in matches):
        return matches[0]
    return None


def _find_loose_payload(patch_dir: Path, rel: str) -> bytes | None:
    exact = patch_dir / rel
    if not exact.resolve().is_relative_to(patch_dir.resolve()) or not exact.is_file():
        return None
    try:
        return exact.read_bytes()
    except OSError:
        return None


def _verify_item_location(payload: bytes, item: Any) -> bool:
    """Check the post-write location, not a substring elsewhere in the file."""
    meta = getattr(item, "meta", {}) or {}
    if meta.get("format") == "kirikiri_psb_scn":
        # Only readable PSB output, using the existing structured parser.
        try:
            return any(ref.index == int(meta["psb_index"]) and ref.path == meta["psb_path"]
                       and ref.text == getattr(item, "translated", None)
                       for ref in extract_kirikiri_scn_texts(payload))
        except Exception:
            return False
    witness = meta.get("kirikiri_written_span")
    if not isinstance(witness, dict):
        # No native span proof: retain legacy presence diagnostics, but don't
        # certify a complete static patch from them.
        return False
    if witness.get("translation") != getattr(item, "translated", None):
        return False
    # Plain text only. Strict decoding avoids dropped characters and ambiguous
    # code page substitution. BOM also identifies UTF-16 byte order.
    encodings = ("utf-16",) if payload.startswith((b"\xff\xfe", b"\xfe\xff")) else (
        "utf-8-sig", "cp932", "shift_jis", "utf-16le", "utf-16be"
    )
    for encoding in encodings:
        try:
            lines = payload.decode(encoding, errors="strict").replace("\r\n", "\n").replace("\r", "\n").split("\n")
            number, start, end = (int(witness[k]) for k in ("line", "start", "end"))
            if not (1 <= number <= len(lines)):
                continue
            line = lines[number - 1]
            if not (0 <= start < end <= len(line)):
                continue
            if (line[start:end] == witness.get("text")
                    and hashlib.sha256(line.encode("utf-8")).hexdigest() == witness.get("line_sha256")):
                return True
        except (UnicodeError, TypeError, ValueError, KeyError):
            continue
    return False


def _translated_present(
    payload: bytes,
    item: Any,
    placeholder_map: dict[str, str],
    tunnel_table: bytes = b"",
) -> bool:
    translated = str(getattr(item, "translated", "") or "")
    if not translated:
        return False
    variants = []
    for encoding in ("utf-8", "utf-16le", "utf-16", "cp932"):
        try:
            variants.append(translated.encode(encoding, errors="strict"))
        except (LookupError, UnicodeError):
            continue
    if any(value and value in payload for value in variants):
        return True

    for encoding in ("utf-8", "utf-16le", "utf-16", "cp932"):
        try:
            decoded = payload.decode(encoding, errors="strict")
        except (LookupError, UnicodeError):
            continue
        if translated in decoded:
            return True
        if tunnel_table:
            try:
                if translated in _decode_kirikiri_sjis_tunnel_text(decoded, tunnel_table):
                    return True
            except (TypeError, ValueError):
                pass

    token = _kirikiri_placeholder_token(item)
    return bool(token and token.encode("ascii") in payload and placeholder_map.get(token) == translated)


def _verify_rebuilt_sources(
    game_dir: Path,
    static_diag: dict[str, Any],
    files: dict[str, list],
    placeholder_map: dict[str, str],
    tunnel_table: bytes,
) -> dict[str, Any]:
    archive_map = static_diag.get("rebuilt_files_by_archive") or {}
    checked = 0
    hits = 0
    missing: list[str] = []
    reports: list[dict[str, Any]] = []
    for archive_name, rebuilt in archive_map.items():
        archive = game_dir / _normalize(str(archive_name))
        report = {"path": _relative_or_name(archive, game_dir), "readable": False, "entries": 0}
        try:
            index = _read_xp3_index(archive)
            payloads = {
                _normalize(entry.name): _read_xp3_entry_bytes(archive, entry)
                for entry in index.entries
            }
            report.update({"readable": True, "entries": len(payloads)})
            for rel in rebuilt or []:
                rel = _normalize(str(rel))
                items = files.get(rel, [])
                if not items:
                    continue
                payload = payloads.get(rel)
                if payload is None:
                    missing.append(rel)
                    continue
                checked += 1
                if any(_translated_present(payload, item, placeholder_map, tunnel_table) for item in items):
                    hits += 1
        except Exception as exc:
            report["error"] = str(exc)
        reports.append(report)
    return {
        "checked": bool(reports),
        "files_checked": checked,
        "hits": hits,
        "missing_files": missing[:200],
        "archives": reports,
    }


def _rebuilt_files(static_diag: dict[str, Any]) -> list[str]:
    values = static_diag.get("rebuilt_files") or []
    return sorted({_normalize(str(value)) for value in values if str(value).strip()})


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _read_placeholder_map(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="ascii").splitlines():
            if not line or line.startswith("#") or "\t" not in line:
                continue
            token, encoded = line.split("\t", 1)
            values[token.strip()] = encoded.strip()
    except (OSError, UnicodeError):
        return {}
    return values


def _read_tunnel_table(game_dir: Path, meta_dir: Path) -> bytes:
    for path in (meta_dir / "kirikiri_sjis_ext.bin", game_dir / "kirikiri_sjis_ext.bin"):
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if data and len(data) % 2 == 0:
            return data
    return b""


def _first_existing_archive(candidates: list[Path], game_dir: Path) -> str:
    for candidate in candidates:
        if candidate.is_file():
            return _relative_or_name(candidate, game_dir)
    return ""


def _relative_or_name(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        return path.name


def _normalize(value: str) -> str:
    return str(value or "").replace("\\", "/").lstrip("/")
