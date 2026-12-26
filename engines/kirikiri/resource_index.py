"""Conservative source inventory for readable KAG scripts.

Iteration order is not engine load priority. Distinct payloads at the same
case-insensitive path, or a mixed loose/archive route, are not auto-selected.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def plain_encoding(data: bytes) -> str | None:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        candidates = ("utf-16",)
    elif data.startswith(b"\xef\xbb\xbf"):
        candidates = ("utf-8-sig",)
    else:
        candidates = ("utf-8", "cp932", "shift_jis")
    for encoding in candidates:
        try:
            text = data.decode(encoding, errors="strict")
        except UnicodeError:
            continue
        if text and not any(ord(c) < 32 and c not in "\r\n\t" for c in text):
            return encoding
    return None


def resource_encoding(data: bytes) -> str | None:
    """Identify existing readable script formats without changing source bytes.

    The engine already supports standard KiriKiri text wrappers. A wrapper
    that its existing codec accepts is a resource with an exact raw identity,
    not an unresolved archive entry. Unknown/invalid wrappers remain blocked.
    """
    from engines.kirikiri.codec import _is_kirikiri_scrambled_text, _descramble_kirikiri_text
    if _is_kirikiri_scrambled_text(data):
        decoded = _descramble_kirikiri_text(data)
        if decoded is None:
            return None
        text, mode = decoded
        if text and not any(ord(c) < 32 and c not in "\r\n\t" for c in text):
            return f"kirikiri-scramble-{mode}"
        return None
    return plain_encoding(data)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ResourceIndex:
    def __init__(self) -> None:
        self.groups: dict[str, list[dict]] = {}
        self.archives: dict[str, str] = {}
        self.archive_snapshot: dict[str, list[int]] = {}

    def add(self, rel: str, container: str, data: bytes | None, *, method: str) -> None:
        encoding = resource_encoding(data) if data is not None else None
        checksum = digest(data) if encoding else None
        source = {
            "id": digest(json.dumps([container, rel, checksum], ensure_ascii=False).encode("utf-8")),
            "path": rel, "container": container,
            "sha256": checksum, "encoding": encoding,
            "method": method, "output": "xp3_patch" if container else "loose",
        }
        group = self.groups.setdefault(rel.casefold(), [])
        group.append(source)

    def resolve_external(self, rel: str, container: str, data: bytes) -> bool:
        group = self.groups.get(rel.casefold(), [])
        unknown = [s for s in group if s["path"] == rel and s["container"] == container and not s["sha256"]]
        if len(unknown) != 1:
            return False
        group.remove(unknown[0])
        self.add(rel, container, data, method="external")
        return True

    def decision(self, rel: str) -> dict | None:
        sources = self.groups.get(rel.casefold())
        if not sources:
            return None
        paths = {s["path"] for s in sources}
        hashes = {s["sha256"] for s in sources}
        outputs = {s["output"] for s in sources}
        if len(paths) != 1 or len(hashes) != 1 or None in hashes or len(outputs) != 1:
            return {"status": "conflict", "reason": "path/content/route differs or unreadable; game priority unknown",
                    "priority": "unknown", "sources": sources}
        selected = sorted(sources, key=lambda s: (s["container"], s["id"]))[0]
        return {"status": "selected" if len(sources) == 1 else "equivalent",
                "reason": "single readable source" if len(sources) == 1 else "byte-identical sources, same output route",
                "priority": "not_inferred", "selected": selected, "sources": sources}

    def report(self) -> dict:
        return {"version": 1, "scope": "ordinary readable KAG .ks (including existing supported text wrappers)", "archives": self.archives, "archive_snapshot": self.archive_snapshot,
                "resources": {key: self.decision(key) for key in sorted(self.groups)}}


def read_report(path: Path) -> dict:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
        if result.get("version") == 1:
            return result
    except (OSError, ValueError, AttributeError):
        pass
    return {}


def archive_snapshot(root: Path) -> dict[str, list[int]]:
    from engines.kirikiri.xp3 import _is_generated_kirikiri_patch_archive
    result = {}
    for path in root.iterdir():
        if path.is_file() and path.suffix.lower() == ".xp3" and not _is_generated_kirikiri_patch_archive(path):
            stat = path.stat()
            result[path.name] = [stat.st_size, stat.st_mtime_ns]
    return result
