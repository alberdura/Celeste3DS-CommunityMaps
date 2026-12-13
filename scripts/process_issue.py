#!/usr/bin/env python3
"""
Processes a GitHub Issue (`map-submission`) into a validated `maps/<id>.c3map`
and `maps/<id>.meta.json` pair for automatic Pull Request creation.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from validate_map import (  # noqa: E402
    MAX_MAP_BYTES,
    load_c3map_from_input,
    sanitize_id,
    sanitize_text,
    validate_c3map_bytes,
)

REPO_ROOT = SCRIPT_DIR.parent
MAPS_DIR = REPO_ROOT / "maps"

MAX_DOWNLOAD_BYTES = MAX_MAP_BYTES * 2  # Allow up to 1 MB for .zip wrapper
ALLOWED_DIFFICULTIES = {"Easy", "Normal", "Hard", "Expert"}


def parse_issue_sections(body: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []
    for line in (body or "").splitlines():
        m = re.match(r"^###\s+(.+?)\s*$", line)
        if m:
            if current_key is not None:
                sections[current_key] = "\n".join(buf).strip()
            current_key = m.group(1).strip().lower()
            buf = []
        else:
            if current_key is not None:
                buf.append(line)
    if current_key is not None:
        sections[current_key] = "\n".join(buf).strip()
    return sections


def find_section(sections: dict[str, str], *keywords: str) -> str:
    for k, v in sections.items():
        for kw in keywords:
            if kw in k:
                return "" if v == "_No response_" else v
    return ""


def _is_map_attachment(url: str, label: str = "") -> bool:
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.lower()
    host = (parsed.hostname or "").lower()
    lbl = (label or "").strip().lower()
    if path.endswith((".zip", ".c3map")) or lbl.endswith((".zip", ".c3map")):
        return True
    if "/user-attachments/files/" in path:
        return True
    if host == "github.com" and re.search(r"/[^/]+/[^/]+/files/\d+/", path):
        return True
    return False


def extract_attachment_url(text: str) -> tuple[str | None, str]:
    if not text:
        return None, ""
    # 1. Markdown links: [filename](url)
    for m in re.finditer(r"\[([^\]]*)\]\((https?://[^\s)]+)\)", text):
        label, url = m.group(1).strip(), m.group(2).strip()
        if _is_map_attachment(url, label):
            return url, label or Path(urllib.parse.unquote(urllib.parse.urlparse(url).path)).name
    # 2. HTML anchor links: <a href="url">label</a>
    for m in re.finditer(r'<a[^>]+href=["\'](https?://[^"\'>\s]+)["\'][^>]*>([^<]*)</a>', text, re.IGNORECASE):
        url, label = m.group(1).strip(), m.group(2).strip()
        if _is_map_attachment(url, label):
            return url, label or Path(urllib.parse.unquote(urllib.parse.urlparse(url).path)).name
    # 3. Bare URLs (strip trailing sentence punctuation)
    for m in re.finditer(r"(https?://[^\s<>)\]]+)", text):
        url = m.group(1).strip().rstrip(".,;:!?\"'")
        if _is_map_attachment(url):
            return url, Path(urllib.parse.unquote(urllib.parse.urlparse(url).path)).name
    return None, ""


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Strip Authorization header when redirecting off GitHub domains (e.g., to S3)."""

    def redirect_request(self, req: urllib.request.Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> urllib.request.Request | None:
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is None:
            return None
        host = (urllib.parse.urlparse(newurl).hostname or "").lower()
        if not (host == "github.com" or host.endswith(".github.com") or host == "api.github.com"):
            new_req.remove_header("Authorization")
        return new_req


def _fetch_url_bytes(url: str, headers: dict[str, str]) -> tuple[bytes, str]:
    opener = urllib.request.build_opener(SafeRedirectHandler())
    req = urllib.request.Request(url, headers=headers)
    with opener.open(req, timeout=25) as resp:
        raw = resp.read(MAX_DOWNLOAD_BYTES + 1)
        if len(raw) > MAX_DOWNLOAD_BYTES:
            raise ValueError("Downloaded attachment exceeds 1 MB limit.")
        cd = resp.headers.get("Content-Disposition", "")
    return raw, cd


def download_attachment(url: str, label: str, tmp_dir: Path, github_token: str | None) -> Path:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"Only HTTPS attachment URLs are allowed (got '{parsed.scheme}').")

    base_headers = {"User-Agent": "Celeste3DS-CommunityMaps-Bot/1.0"}
    headers = dict(base_headers)
    host = (parsed.hostname or "").lower()
    used_auth = False
    if github_token and (host == "github.com" or host.endswith(".github.com") or host == "api.github.com"):
        headers["Authorization"] = f"Bearer {github_token}"
        used_auth = True

    try:
        raw, cd = _fetch_url_bytes(url, headers)
    except urllib.error.HTTPError as exc:
        if used_auth and exc.code in (401, 403, 404):
            # Public user-attachments URLs can reject Actions bearer tokens; retry unauthenticated
            raw, cd = _fetch_url_bytes(url, base_headers)
        else:
            raise

    ext = ".c3map"
    for candidate in (label, Path(parsed.path).name, cd):
        low = (candidate or "").lower()
        if ".zip" in low:
            ext = ".zip"
            break
        if ".c3map" in low:
            ext = ".c3map"
            break
    if raw[:4] == b"PK\x03\x04":
        ext = ".zip"
    elif raw[:4] == b"C3MP":
        ext = ".c3map"

    out_path = tmp_dir / f"upload{ext}"
    out_path.write_bytes(raw)
    return out_path


def parse_theme(raw: str, fallback: int) -> int:
    m = re.search(r"([1-8])", raw or "")
    if m:
        return int(m.group(1))
    return fallback if 1 <= fallback <= 8 else 1


def parse_difficulty(raw: str) -> str:
    clean = sanitize_text(raw, 16)
    for d in ALLOWED_DIFFICULTIES:
        if d.lower() in clean.lower():
            return d
    return "Normal"


def main() -> int:
    parser = argparse.ArgumentParser(description="Process a map submission issue.")
    parser.add_argument("--issue-number", type=int, required=True)
    parser.add_argument("--issue-body-file", type=Path, required=True)
    parser.add_argument("--result-json", type=Path, required=True)
    args = parser.parse_args()

    body = args.issue_body_file.read_text(encoding="utf-8")
    sections = parse_issue_sections(body)

    map_name = sanitize_text(find_section(sections, "map name", "nombre"), 47)
    author = sanitize_text(find_section(sections, "author", "autor"), 31)
    theme_raw = find_section(sections, "theme", "tema")
    diff_raw = find_section(sections, "difficulty", "dificultad")
    desc = sanitize_text(find_section(sections, "description", "descripci"), 160)
    file_sec = find_section(sections, "map file", "map package", "paquete", "archivo", ".zip")

    def fail(msg: str) -> int:
        args.result_json.write_text(json.dumps({"ok": False, "error": msg}, indent=2), encoding="utf-8")
        print(f"Submission rejected: {msg}", file=sys.stderr)
        return 1

    if not map_name:
        return fail("Missing required field: Map Name.")
    if not author:
        return fail("Missing required field: Author.")

    url, label = extract_attachment_url(file_sec)
    if not url:
        url, label = extract_attachment_url(body)
    if not url:
        return fail("No .zip attachment URL found in the 'Map Package (.zip)' / 'Map File' field. Please drag and drop your .zip file generated by the Web Map Editor into the issue box.")

    token = os.environ.get("GITHUB_TOKEN", "").strip() or None
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        try:
            dl_path = download_attachment(url, label, tmp_dir, token)
        except Exception as exc:
            return fail(f"Failed to download attachment: {exc}")

        data, load_errs = load_c3map_from_input(dl_path)
        if load_errs or data is None:
            return fail("; ".join(load_errs))

        v = validate_c3map_bytes(data)
        if not v["valid"]:
            return fail("; ".join(v["errors"]))

    base_id = sanitize_id(map_name, fallback=f"map-{args.issue_number}")
    map_id = base_id
    if (MAPS_DIR / f"{map_id}.c3map").exists() or (MAPS_DIR / f"{map_id}.meta.json").exists():
        suffix = f"-{args.issue_number}"
        map_id = f"{base_id[: 48 - len(suffix)].rstrip('_-')}{suffix}"

    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    c3_dst = MAPS_DIR / f"{map_id}.c3map"
    meta_dst = MAPS_DIR / f"{map_id}.meta.json"

    theme = parse_theme(theme_raw, fallback=int(v["embeddedTheme"] or 1))
    difficulty = parse_difficulty(diff_raw)
    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    meta = {
        "id": map_id,
        "name": map_name,
        "author": author,
        "theme": theme,
        "rooms": int(v["roomCount"]),
        "difficulty": difficulty,
        "sizeBytes": int(v["sizeBytes"]),
        "description": desc,
        "updatedAt": updated_at,
        "issueNumber": args.issue_number,
    }

    c3_dst.write_bytes(data)
    meta_dst.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    result = {
        "ok": True,
        "id": map_id,
        "name": map_name,
        "author": author,
        "theme": theme,
        "rooms": int(v["roomCount"]),
        "difficulty": difficulty,
        "sizeBytes": int(v["sizeBytes"]),
        "branch": f"submission/{map_id}",
        "c3mapPath": f"maps/{map_id}.c3map",
        "metaPath": f"maps/{map_id}.meta.json",
    }
    args.result_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Processed valid map '{map_id}' ({v['sizeBytes']} bytes, {v['roomCount']} rooms).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
