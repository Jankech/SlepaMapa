#!/usr/bin/env python3
"""Build the public exercise catalog from exercises/<category>/*.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ROOT / "exercises"
ORDER = ["Cesko", "Evropa", "Afrika", "Asie", "Amerika", "Svet"]
LABELS = {
    "Cesko": "Česko",
    "Evropa": "Evropa",
    "Afrika": "Afrika",
    "Asie": "Asie",
    "Amerika": "Amerika",
    "Svet": "Svět",
}

items = []
for path in sorted(EXERCISES.glob("*/*.json")):
    if path.name.startswith("_"):
        continue
    config = json.loads(path.read_text(encoding="utf-8"))
    category = path.parent.name
    rel = path.relative_to(EXERCISES).as_posix()
    slug = path.stem
    title = config.get("title") or config.get("appTitle") or slug.replace("-", " ").title()
    items.append({
        "title": title,
        "file": rel,
        "route": "#/" + category + "/" + slug,
        "slug": slug,
        "category": category,
        "description": config.get("description", ""),
        "region": config.get("region", LABELS.get(category, category)),
        "itemCount": config.get("itemCount", len(config.get("items", []))),
    })

rank = {name: index for index, name in enumerate(ORDER)}
items.sort(key=lambda item: (rank.get(item["category"], 999), item["title"].casefold()))
category_ids = list(dict.fromkeys(item["category"] for item in items))
catalog = {
    "version": 1,
    "categories": [{"id": name, "title": LABELS.get(name, name)} for name in category_ids],
    "exercises": items,
}
(EXERCISES / "index.json").write_text(
    json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(f"Built catalog: {len(items)} exercises in {len(category_ids)} categories")
