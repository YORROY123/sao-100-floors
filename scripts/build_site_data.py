#!/usr/bin/env python3
"""
Parses floors/INDEX.md AND scans every floors/floor-XXX/ directory directly so
any merged floor automatically illuminates on the 100-Floor Observatory even if
the contributor forgot to update floors/INDEX.md.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
FLOORS_DIR = ROOT / "floors"
DEMOS_DIR = ROOT / "docs" / "demos"
INDEX_FILE = FLOORS_DIR / "INDEX.md"
OUT_FILE = ROOT / "docs" / "floors-data.json"
PROTOTYPE_2D_FLOORS = {11}

ROW_RE = re.compile(
    r"^\|\s*(\d{3})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*([\d.]+)\s*km\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$"
)
FLOOR_DIR_RE = re.compile(r"^floor-(\d{3})$")


def classify_status(raw: str) -> str:
    low = raw.lower()
    if "🟢" in raw or "complete" in low or "已完工" in raw or "攻略級完工" in raw:
        return "complete"
    if "🟣" in raw or "beta3d" in low or "3d 實機" in low:
        return "beta3d"
    if "🤝" in raw or "開放認領" in raw:
        return "open"
    if "🔵" in raw or "review" in low or "審核" in raw or "审核" in raw or "規格完備" in raw:
        return "review"
    if "🟡" in raw or "draft" in low or "建設" in raw or "示範" in raw or "claimed" in low:
        return "draft"
    return "open"


def extract_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    if not match:
        return {}
    data: dict[str, str] = {}
    for line in match.group(1).splitlines():
        s = line.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, v = s.split(":", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def parse_index() -> dict[int, dict]:
    floors: dict[int, dict] = {}
    for line in INDEX_FILE.read_text(encoding="utf-8").splitlines():
        m = ROW_RE.match(line.strip())
        if not m:
            continue
        num = int(m.group(1))
        name = m.group(2).strip()
        kind_raw = m.group(3).strip()
        diameter = float(m.group(4))
        status_raw = m.group(5).strip()
        keeper = m.group(6).strip()
        dir_raw = m.group(7).strip()

        dir_match = re.search(r"\(\./(floor-\d{3})/\)", dir_raw)
        folder = dir_match.group(1) if dir_match else None

        floors[num] = {
            "floor": num,
            "name": name,
            "name_zh": name,
            "name_en": "",
            "canon_anchor": ("⭐" in kind_raw or "原著" in kind_raw),
            "diameter_km": diameter,
            "status": classify_status(status_raw),
            "status_label": status_raw,
            "open_co_creation": ("🤝" in status_raw or "開放認領" in keeper),
            "keeper": "" if keeper in ("—", "-") else keeper,
            "folder": folder,
            "biome": "",
            "recommended_level": "",
            "has_demo": False,
            "demo_kind": None,
            "demo_subpages": [],
            "modules": {
                "map": False,
                "boss": False,
                "env": False,
                "audio": False,
            },
        }
    return floors


def enrich_from_floor_dirs(floors: dict[int, dict]) -> None:
    if FLOORS_DIR.exists():
        for entry in sorted(FLOORS_DIR.iterdir()):
            if not entry.is_dir():
                continue
            m = FLOOR_DIR_RE.match(entry.name)
            if not m:
                continue
            num = int(m.group(1))
            if num not in floors:
                continue

            rec = floors[num]
            rec["folder"] = entry.name

            readme = entry / "README.md"
            has_boss = (entry / "boss.md").exists()
            has_env = (entry / "environment.yaml").exists()
            has_audio = (entry / "audio.md").exists()

            rec["modules"] = {
                "map": readme.exists(),
                "boss": has_boss,
                "env": has_env,
                "audio": has_audio,
            }

            if readme.exists():
                fm = extract_frontmatter(readme.read_text(encoding="utf-8"))
                if fm.get("name_zh"):
                    rec["name_zh"] = fm["name_zh"]
                if fm.get("name_en"):
                    rec["name_en"] = fm["name_en"]
                if fm.get("biome"):
                    rec["biome"] = fm["biome"]
                if fm.get("recommended_level"):
                    rec["recommended_level"] = fm["recommended_level"]
                if fm.get("floor_keeper") and not rec["keeper"]:
                    rec["keeper"] = fm["floor_keeper"]
                fm_status = classify_status(fm.get("status", "draft"))
                # Any existing floor directory is at least illuminated as draft,
                # UNLESS explicitly marked 🤝 開放認領共創 so builders can claim it cleanly.
                if rec["status"] == "open" and "🤝" not in rec["status_label"]:
                    rec["status"] = "draft" if fm_status == "open" else fm_status
                    rec["status_label"] = {
                        "complete": "🟢 已完工",
                        "review": "🔵 審核中",
                        "draft": "🟡 建設中",
                    }.get(rec["status"], "🟡 建設中")

    # Scan docs/demos/floor-XXX/ so playable demos always illuminate and expose metadata.
    if DEMOS_DIR.is_dir():
        for demo_dir in sorted(DEMOS_DIR.iterdir()):
            if not demo_dir.is_dir():
                continue
            m = FLOOR_DIR_RE.match(demo_dir.name)
            if not m:
                continue
            num = int(m.group(1))
            if num not in floors or not (demo_dir / "index.html").is_file():
                continue

            rec = floors[num]
            kind = "2d" if num in PROTOTYPE_2D_FLOORS else "3d"
            rec["has_demo"] = True
            rec["demo_kind"] = kind

            subpages: list[str] = []
            for extra in (
                "boss.html",
                "3d.html",
                "board.html",
                "showcase.html",
                "blockout.html",
                "labyrinth.html",
                "classic.html",
                "map.html",
                "gallery/index.html",
                "mobile/index.html",
                "world/index.html",
            ):
                if (demo_dir / extra).is_file():
                    subpages.append(extra.replace("index.html", ""))
            rec["demo_subpages"] = subpages

            # Even if a floor is open for co-creation (🤝), an active playable demo must stay lit.
            if rec["status"] == "open":
                rec["status"] = "beta3d" if kind == "3d" else "review"
                rec["status_label"] = (
                    "🟣 3D 實機演進中（開放共創）" if kind == "3d" else "🔵 互動原型（開放共創）"
                )


def package_menu() -> None:
    """從正式選單產生可獨立取用的素材包，避免另存一套圖示或腳本。"""
    folder = ROOT / "docs/shared/aincrad-ui"
    script = (folder / "menu.js").read_text(encoding="utf-8")
    demo = (folder / "index.html").read_text(encoding="utf-8")
    paths = script.partition("const paths = {")[2].partition("};")[0]
    icons = dict(re.findall(r"\b(\w+):\s*'([Mm][0-9a-zA-Z., +\-]+)'", paths))
    if not icons or len(icons) != paths.count(":"):
        raise ValueError("Unable to export all shared menu SVG paths")
    # 內嵌模組後可透過 file:// 開啟，不需本地伺服器。
    offline, count = re.subn(
        r"import\s*\{[^}]+\}\s*from\s*['\"]\./menu\.js[^'\"]*['\"];",
        lambda _: script, demo,
    )
    if count != 1:
        raise ValueError("Expected one menu.js import in the shared UI preview")
    with ZipFile(folder / "aincrad-ui.zip", "w", compression=ZIP_DEFLATED) as bundle:
        for name in ("menu.js", "menu.css", "index.html", "README.md"):
            bundle.write(folder / name, name)
        bundle.write(ROOT / "LICENSE-CODE", "LICENSE-CODE")
        bundle.writestr("preview.html", offline)
        for name, path in sorted(icons.items()):
            bundle.writestr(
                f"icons/{name}.svg",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
                'width="24" height="24" fill="none" stroke="#42576b" '
                'stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'
                f'<path d="{path}"/></svg>\n',
            )
    print(f"Packaged shared menu with {len(icons)} SVG icons")


def main() -> int:
    floors = parse_index()
    enrich_from_floor_dirs(floors)
    ordered = [floors[k] for k in sorted(floors.keys())]
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(ordered, ensure_ascii=False, indent=2), encoding="utf-8")
    package_menu()
    lit = sum(1 for f in ordered if f["status"] != "open")
    print(f"Wrote {len(ordered)} floors ({lit} illuminated) to {OUT_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
