#!/usr/bin/env python3
"""
Builds `site/catalog.tsv`, `site/catalog.json`, `site/maps/*.c3map`, and `site/index.html`
from validated `maps/*.meta.json` + `maps/*.c3map` pairs.
"""

from __future__ import annotations

import html
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from validate_map import (  # noqa: E402
    is_valid_id,
    sanitize_text,
    validate_c3map_bytes,
)

REPO_ROOT = SCRIPT_DIR.parent
MAPS_DIR = REPO_ROOT / "maps"
SITE_DIR = REPO_ROOT / "site"
SITE_MAPS_DIR = SITE_DIR / "maps"

ALLOWED_DIFFICULTIES = {"Easy", "Normal", "Hard", "Expert"}
CHAPTER_THEMES = {
    1: "Ch. 1 - Forsaken City",
    2: "Ch. 2 - Old Site",
    3: "Ch. 3 - Celestial Resort",
    4: "Ch. 4 - Golden Ridge",
    5: "Ch. 5 - Mirror Temple",
    6: "Ch. 6 - Reflection",
    7: "Ch. 7 - The Summit",
    8: "Ch. 8 - Core",
}


def normalize_difficulty(raw: Any) -> str:
    val = sanitize_text(str(raw or "Normal"), 16)
    for d in ALLOWED_DIFFICULTIES:
        if val.lower() == d.lower():
            return d
    return "Normal"


def clamp_theme(raw: Any, fallback: int = 1) -> int:
    try:
        num = int(raw)
    except (TypeError, ValueError):
        num = fallback
    if num < 1 or num > 8:
        return fallback if 1 <= fallback <= 8 else 1
    return num


def build_index_html(entries: list[dict[str, Any]], generated_at: str) -> str:
    cards_html = []
    for e in entries:
        theme_label = html.escape(CHAPTER_THEMES.get(e["theme"], "Ch. 1 - Forsaken City"))
        diff_badge = html.escape(e["difficulty"])
        size_kb = max(1, (e["sizeBytes"] + 1023) // 1024)
        desc_html = (
            f'<p class="desc">{html.escape(e["description"])}</p>'
            if e.get("description")
            else ""
        )
        cards_html.append(
            f"""      <article class="card" data-diff="{diff_badge.lower()}" data-theme="{e['theme']}">
        <div class="card-head">
          <h3>{html.escape(e['name'])}</h3>
          <span class="badge diff-{diff_badge.lower()}">{diff_badge}</span>
        </div>
        <div class="meta">by <strong>{html.escape(e['author'])}</strong> &middot; {theme_label}</div>
        {desc_html}
        <div class="stats">
          <span>{e['rooms']} room(s)</span>
          <span>{size_kb} KB</span>
          <span>{html.escape(e['updatedAt'][:10])}</span>
        </div>
        <div class="actions">
          <a class="btn" href="maps/{html.escape(e['file'])}" download>Download .c3map</a>
          <code>{html.escape(e['id'])}</code>
        </div>
      </article>"""
        )

    grid_content = (
        "\n".join(cards_html)
        if cards_html
        else '<p class="empty">No community maps published yet. Be the first to submit one from the Web Map Editor!</p>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Celeste 3DS — Community Maps Hub</title>
  <style>
    :root {{
      --bg: #0c1222;
      --card: #131d35;
      --border: #25385e;
      --text: #e8f1ff;
      --muted: #93add1;
      --accent: #5ee2ff;
      --green: #3ddc97;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: radial-gradient(circle at top, #18274a 0%, var(--bg) 60%);
      color: var(--text);
      min-height: 100vh;
    }}
    header {{
      max-width: 1020px;
      margin: 0 auto;
      padding: 2rem 1.25rem 1rem;
      border-bottom: 1px solid var(--border);
    }}
    h1 {{ margin: 0 0 0.4rem; font-size: 1.75rem; color: var(--accent); }}
    .sub {{ color: var(--muted); margin: 0 0 1rem; line-height: 1.5; }}
    .links {{ display: flex; flex-wrap: wrap; gap: 0.6rem; font-size: 0.85rem; }}
    .pill {{
      background: #1b2a4d;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 0.35rem 0.7rem;
      border-radius: 999px;
      text-decoration: none;
    }}
    .pill:hover {{ border-color: var(--accent); color: var(--accent); }}
    .pill-primary {{
      background: linear-gradient(135deg, #1b5c8c, #247bb8);
      border: 1px solid #5ee2ff;
      color: #ffffff;
      font-weight: 700;
    }}
    .pill-primary:hover {{ background: linear-gradient(135deg, #2374b0, #2c92d8); color: #ffffff; }}
    main {{
      max-width: 1020px;
      margin: 0 auto;
      padding: 1.5rem 1.25rem 3rem;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: 1rem;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.55rem;
    }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; }}
    .card h3 {{ margin: 0; font-size: 1.08rem; }}
    .badge {{
      font-size: 0.72rem;
      font-weight: 700;
      padding: 0.15rem 0.5rem;
      border-radius: 999px;
      text-transform: uppercase;
    }}
    .diff-easy {{ background: #144d38; color: #7ef7c2; }}
    .diff-normal {{ background: #183d66; color: #8ad8ff; }}
    .diff-hard {{ background: #5b3814; color: #ffc870; }}
    .diff-expert {{ background: #5a1834; color: #ff8fb8; }}
    .meta, .stats {{ font-size: 0.83rem; color: var(--muted); }}
    .stats {{ display: flex; gap: 0.8rem; flex-wrap: wrap; }}
    .desc {{ margin: 0.15rem 0; font-size: 0.86rem; color: #d5e4fa; line-height: 1.4; }}
    .actions {{ margin-top: auto; padding-top: 0.4rem; display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; }}
    .btn {{
      background: #1a4f7a;
      border: 1px solid #3c9cd9;
      color: #fff;
      text-decoration: none;
      padding: 0.38rem 0.75rem;
      border-radius: 7px;
      font-size: 0.82rem;
      font-weight: 600;
    }}
    .btn:hover {{ background: #236ca6; }}
    code {{ font-size: 0.75rem; color: var(--muted); }}
    .empty {{ color: var(--muted); font-style: italic; }}
    footer {{
      max-width: 1020px;
      margin: 0 auto;
      padding: 1rem 1.25rem 2rem;
      color: var(--muted);
      font-size: 0.8rem;
      border-top: 1px solid var(--border);
    }}
  </style>
</head>
<body>
  <header>
    <h1>Celeste 3DS — Community Maps</h1>
    <p class="sub">
      Custom <code>.c3map</code> levels built by players for Nintendo 3DS (Old &amp; New 3DS).
      Browse and download directly inside Celeste 3DS under <strong>Custom Maps &rarr; COMMUNITY</strong>,
      or publish yours from the Web Map Editor.
    </p>
    <div class="links">
      <a class="pill pill-primary" href="https://alberdura.github.io/Celeste3DS-MapEditor/" target="_blank" rel="noopener noreferrer">Open Map Editor / Abrir Editor ↗</a>
      <a class="pill" href="https://github.com/alberdura/Celeste3DS-CommunityMaps/issues/new?template=submit-map.yml">Submit a Map</a>
      <a class="pill" href="https://github.com/alberdura/Celeste3DS-releases" target="_blank" rel="noopener noreferrer">Celeste 3DS Releases</a>
      <a class="pill" href="catalog.tsv">catalog.tsv (3DS Index)</a>
      <a class="pill" href="catalog.json">catalog.json</a>
    </div>
  </header>
  <main>
    <div id="catalog-grid" class="grid">
{grid_content}
    </div>
  </main>
  <footer>
    Celeste 3DS Community Maps Hub by alberdura &middot; Generated {html.escape(generated_at)} &middot; Zero copyrighted game assets hosted.
  </footer>
</body>
</html>
"""


def main() -> int:
    if not MAPS_DIR.is_dir():
        print(f"Error: missing maps directory {MAPS_DIR}", file=sys.stderr)
        return 1

    entries: list[dict[str, Any]] = []
    errors: list[str] = []

    for meta_path in sorted(MAPS_DIR.glob("*.meta.json")):
        map_id = meta_path.name[: -len(".meta.json")]
        if not is_valid_id(map_id):
            errors.append(f"Invalid map id in filename: {meta_path.name}")
            continue

        c3map_path = MAPS_DIR / f"{map_id}.c3map"
        if not c3map_path.is_file():
            errors.append(f"Missing matching .c3map for {meta_path.name}")
            continue

        data = c3map_path.read_bytes()
        v = validate_c3map_bytes(data)
        if not v["valid"]:
            errors.append(f"{c3map_path.name}: {'; '.join(v['errors'])}")
            continue

        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {meta_path.name}: {exc}")
            continue

        name = sanitize_text(meta.get("name") or map_id, 47) or map_id
        author = sanitize_text(meta.get("author") or "Anonymous", 31) or "Anonymous"
        description = sanitize_text(meta.get("description") or "", 160)
        theme = clamp_theme(meta.get("theme"), fallback=v["embeddedTheme"] or 1)
        difficulty = normalize_difficulty(meta.get("difficulty"))
        updated_at = sanitize_text(
            meta.get("updatedAt") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            23,
        )

        entries.append(
            {
                "id": map_id,
                "name": name,
                "author": author,
                "file": f"{map_id}.c3map",
                "theme": theme,
                "rooms": int(v["roomCount"]),
                "difficulty": difficulty,
                "sizeBytes": int(v["sizeBytes"]),
                "updatedAt": updated_at,
                "description": description,
            }
        )

    if errors:
        print("Catalog build failed due to invalid maps:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    entries.sort(key=lambda e: (e["updatedAt"], e["id"]), reverse=True)

    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_MAPS_DIR.mkdir(parents=True, exist_ok=True)

    tsv_lines: list[str] = []
    for e in entries:
        shutil.copy2(MAPS_DIR / e["file"], SITE_MAPS_DIR / e["file"])
        cols = [
            e["id"],
            e["name"],
            e["author"],
            e["file"],
            str(e["theme"]),
            str(e["rooms"]),
            e["difficulty"],
            str(e["sizeBytes"]),
            e["updatedAt"],
        ]
        # Defensive check: no tabs or newlines inside TSV columns
        cols = [c.replace("\t", " ").replace("\r", " ").replace("\n", " ") for c in cols]
        tsv_lines.append("\t".join(cols))

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (SITE_DIR / "catalog.tsv").write_text(
        ("\n".join(tsv_lines) + "\n") if tsv_lines else "",
        encoding="utf-8",
    )
    (SITE_DIR / "catalog.json").write_text(
        json.dumps(
            {
                "version": 1,
                "generatedAt": generated_at,
                "count": len(entries),
                "maps": entries,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    (SITE_DIR / "index.html").write_text(
        build_index_html(entries, generated_at),
        encoding="utf-8",
    )

    print(f"Built catalog with {len(entries)} valid map(s) in {SITE_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
