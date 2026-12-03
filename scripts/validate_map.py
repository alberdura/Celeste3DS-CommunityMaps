#!/usr/bin/env python3
"""
Strict validator for Celeste 3DS `.c3map` v4 binaries and `.zip` submissions.
Synchronized with `engine/source/celeste/MapLoader.h`, `MapLoader.cpp`, and
`engine/source/compiler/MapCompiler.cpp`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

MAX_MAP_BYTES = 524288  # 512 KB
MAX_ROOMS = 128
MAX_CELLS_PER_ROOM = 65536
EXPECTED_MAGIC = b"C3MP"
EXPECTED_VERSION = 4
MAX_ENTITY_TYPE = 109  # EntityType::FinishTrigger = 109

C3MAP_HEADER_STRUCT = struct.Struct("<4sHHHHI")  # 16 bytes
C3ROOM_HEADER_STRUCT = struct.Struct("<16s4h4H6I2H")  # 60 bytes
C3ENTITY_STRUCT = struct.Struct("<BBH6h")  # 16 bytes

FORBIDDEN_EXTS = {
    ".exe", ".bin", ".data", ".meta", ".bank", ".png", ".cpp", ".c",
    ".h", ".hpp", ".dll", ".so", ".sh", ".py", ".js", ".ts", ".bat",
}

ID_REGEX = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


def is_valid_id(val: str) -> bool:
    if not val or ".." in val or "/" in val or "\\" in val:
        return False
    return bool(ID_REGEX.match(val))


def sanitize_id(raw: str, fallback: str = "community-map") -> str:
    norm = unicodedata.normalize("NFD", raw or "")
    ascii_str = norm.encode("ascii", "ignore").decode("ascii").lower()
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", ascii_str)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("_-")
    if len(cleaned) > 48:
        cleaned = cleaned[:48].rstrip("_-")
    if not cleaned or not re.match(r"^[a-z0-9]", cleaned):
        cleaned = fallback
    cleaned = cleaned[:48].rstrip("_-")
    return cleaned if is_valid_id(cleaned) else fallback


def sanitize_text(val: str, max_len: int = 80) -> str:
    if not val:
        return ""
    # Strip control characters including \r, \n, \t so TSV never breaks
    no_ctrl = "".join(" " if ord(ch) < 32 or ord(ch) == 127 else ch for ch in str(val))
    collapsed = re.sub(r"\s+", " ", no_ctrl).strip()
    if len(collapsed) > max_len:
        collapsed = collapsed[:max_len].rstrip()
    return collapsed


def validate_c3map_bytes(data: bytes) -> dict[str, Any]:
    errors: list[str] = []
    size_bytes = len(data)

    if size_bytes < C3MAP_HEADER_STRUCT.size:
        return {
            "valid": False,
            "errors": [f"File too small ({size_bytes} bytes < 16 bytes header)."],
            "roomCount": 0,
            "startRoomIndex": 0,
            "totalSpawns": 0,
            "sizeBytes": size_bytes,
            "embeddedTheme": 0,
        }

    if size_bytes > MAX_MAP_BYTES:
        errors.append(f"File size {size_bytes} bytes exceeds 512 KB ({MAX_MAP_BYTES} bytes) limit.")

    magic, version, room_count, start_room_idx, flags, total_data_size = C3MAP_HEADER_STRUCT.unpack_from(data, 0)
    embedded_theme = flags & 0x0F

    if magic != EXPECTED_MAGIC:
        errors.append(f"Invalid magic {magic!r}; expected {EXPECTED_MAGIC!r}.")
    if version != EXPECTED_VERSION:
        errors.append(f"Unsupported .c3map version {version}; expected {EXPECTED_VERSION}.")
    if room_count < 1 or room_count > MAX_ROOMS:
        errors.append(f"Invalid roomCount {room_count}; expected 1..{MAX_ROOMS}.")
    if 16 + total_data_size != size_bytes:
        errors.append(
            f"Size mismatch: header declares 16 + {total_data_size} = {16 + total_data_size} bytes, "
            f"actual size is {size_bytes} bytes."
        )
    if room_count > 0 and start_room_idx >= room_count:
        errors.append(f"startRoomIndex {start_room_idx} out of range (roomCount={room_count}).")

    table_end = 16 + room_count * C3ROOM_HEADER_STRUCT.size
    if table_end > size_bytes:
        errors.append(f"Room header table ({table_end} bytes) exceeds file size ({size_bytes} bytes).")
        return {
            "valid": False,
            "errors": errors,
            "roomCount": room_count,
            "startRoomIndex": start_room_idx,
            "totalSpawns": 0,
            "sizeBytes": size_bytes,
            "embeddedTheme": embedded_theme,
        }

    total_spawns = 0
    if not errors:
        for i in range(room_count):
            off = 16 + i * C3ROOM_HEADER_STRUCT.size
            (
                raw_name,
                rx, ry, rw, rh,
                cols, rows,
                spawn_count, entity_count,
                tiles_off, vis_off, spawns_off, ent_off, bg_vis_off, decals_off,
                decal_count, _reserved,
            ) = C3ROOM_HEADER_STRUCT.unpack_from(data, off)

            r_label = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="replace") or f"#{i}"

            if rw <= 0 or rh <= 0:
                errors.append(f"Room '{r_label}' has invalid bounds ({rw}x{rh}).")
            if cols == 0 or rows == 0:
                errors.append(f"Room '{r_label}' has invalid grid dimensions ({cols}x{rows}).")
            cell_count = cols * rows
            if cell_count > MAX_CELLS_PER_ROOM:
                errors.append(f"Room '{r_label}' exceeds max cells ({cell_count} > {MAX_CELLS_PER_ROOM}).")

            vis_bytes = cell_count * 2
            spawn_bytes = spawn_count * 4
            entity_bytes = entity_count * 16

            if tiles_off > size_bytes or cell_count > size_bytes - tiles_off:
                errors.append(f"Room '{r_label}' tilesOffset out of bounds.")
            if (vis_off & 3) != 0 or vis_off > size_bytes or vis_bytes > size_bytes - vis_off:
                errors.append(f"Room '{r_label}' visualTilesOffset misaligned or out of bounds.")
            if (spawns_off & 3) != 0 or spawns_off > size_bytes or spawn_bytes > size_bytes - spawns_off:
                errors.append(f"Room '{r_label}' spawnsOffset misaligned or out of bounds.")
            if (ent_off & 3) != 0 or ent_off > size_bytes or entity_bytes > size_bytes - ent_off:
                errors.append(f"Room '{r_label}' entitiesOffset misaligned or out of bounds.")

            if bg_vis_off != 0:
                if (bg_vis_off & 3) != 0 or bg_vis_off > size_bytes or vis_bytes > size_bytes - bg_vis_off:
                    errors.append(f"Room '{r_label}' bgVisualTilesOffset misaligned or out of bounds.")

            if decal_count > 0:
                decal_bytes = decal_count * 12
                if decals_off == 0 or (decals_off & 3) != 0 or decals_off > size_bytes or decal_bytes > size_bytes - decals_off:
                    errors.append(f"Room '{r_label}' decalsOffset misaligned or out of bounds.")

            if ent_off <= size_bytes and entity_bytes <= size_bytes - ent_off:
                for e_idx in range(entity_count):
                    e_type = data[ent_off + e_idx * 16]
                    if e_type > MAX_ENTITY_TYPE:
                        errors.append(f"Room '{r_label}' entity #{e_idx} has invalid EntityType {e_type}.")
                        break

            total_spawns += spawn_count

        if total_spawns < 1:
            errors.append("Map must contain at least 1 player spawn point.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "roomCount": room_count,
        "startRoomIndex": start_room_idx,
        "totalSpawns": total_spawns,
        "sizeBytes": size_bytes,
        "embeddedTheme": embedded_theme,
    }


def load_c3map_from_input(input_path: Path) -> tuple[bytes | None, list[str]]:
    if not input_path.is_file():
        return None, [f"File not found: {input_path}"]

    suffix = input_path.suffix.lower()
    if suffix == ".c3map":
        sz = input_path.stat().st_size
        if sz > MAX_MAP_BYTES:
            return None, [f"File size {sz} bytes exceeds 512 KB ({MAX_MAP_BYTES} bytes) limit."]
        return input_path.read_bytes(), []

    if suffix == ".zip":
        if input_path.stat().st_size > MAX_MAP_BYTES * 2:
            return None, ["ZIP archive exceeds maximum allowed size (1 MB)."]
        try:
            with zipfile.ZipFile(input_path, "r") as zf:
                c3_entries: list[zipfile.ZipInfo] = []
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    name_norm = info.filename.replace("\\", "/")
                    if name_norm.startswith("__MACOSX/"):
                        continue
                    if name_norm.startswith("/") or ".." in Path(name_norm).parts:
                        return None, [f"Forbidden path traversal inside ZIP: {info.filename}"]
                    ext = Path(name_norm).suffix.lower()
                    if ext in FORBIDDEN_EXTS:
                        return None, [f"Forbidden file extension inside ZIP: {info.filename}"]
                    if ext == ".c3map":
                        c3_entries.append(info)
                    else:
                        return None, [f"Unexpected file inside ZIP (only a single .c3map is allowed): {info.filename}"]

                if len(c3_entries) != 1:
                    return None, [f"ZIP must contain exactly 1 .c3map file (found {len(c3_entries)})."]

                entry = c3_entries[0]
                if entry.file_size > MAX_MAP_BYTES:
                    return None, [f"Uncompressed .c3map size {entry.file_size} exceeds 512 KB limit."]
                with zf.open(entry, "r") as f:
                    data = f.read(MAX_MAP_BYTES + 1)
                if len(data) > MAX_MAP_BYTES:
                    return None, ["Uncompressed .c3map exceeds 512 KB limit."]
                return data, []
        except zipfile.BadZipFile:
            return None, ["Corrupt or invalid ZIP archive."]

    return None, [f"Unsupported file extension '{suffix}'. Expected .c3map or .zip."]


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a Celeste 3DS .c3map (or .zip containing one).")
    parser.add_argument("input", type=Path, help="Path to .c3map or .zip file")
    parser.add_argument("--extract-to", type=Path, default=None, help="Write validated .c3map bytes to destination")
    parser.add_argument("--json", action="store_true", help="Output result as JSON")
    args = parser.parse_args()

    data, load_errors = load_c3map_from_input(args.input)
    if load_errors or data is None:
        result = {
            "valid": False,
            "errors": load_errors,
            "roomCount": 0,
            "startRoomIndex": 0,
            "totalSpawns": 0,
            "sizeBytes": 0,
            "embeddedTheme": 0,
        }
    else:
        result = validate_c3map_bytes(data)

    if result["valid"] and args.extract_to is not None:
        args.extract_to.parent.mkdir(parents=True, exist_ok=True)
        args.extract_to.write_bytes(data)  # type: ignore[arg-type]

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result["valid"]:
            print(
                f"VALID: {args.input} "
                f"(rooms={result['roomCount']}, spawns={result['totalSpawns']}, "
                f"size={result['sizeBytes']}B, theme={result['embeddedTheme']})"
            )
        else:
            print(f"INVALID: {args.input}", file=sys.stderr)
            for err in result["errors"]:
                print(f"  - {err}", file=sys.stderr)

    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
