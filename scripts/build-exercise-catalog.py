#!/usr/bin/env python3
"""Build catalog, crawlable exercise pages, sitemap and robots for GitHub Pages.\n\nEvery exercise JSON becomes a physical /region/slug/index.html file.\n"""
import json
import re
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ROOT / "exercises"
BASE = "https://slepa-mapa.cz"
ORDER = ["Cesko", "Evropa", "Afrika", "Asie", "Amerika", "Svet"]
LABELS = {"Cesko":"Česko","Evropa":"Evropa","Afrika":"Afrika","Asie":"Asie","Amerika":"Amerika","Svet":"Svět"}
GENITIVE = {"Česko":"Česka","Česká republika":"České republiky","Evropa":"Evropy","Afrika":"Afriky","Asie":"Asie","Amerika":"Ameriky","Svět":"světa"}

def slugify(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")

def text(value):
    return escape(str(value or ""), quote=True)

def build():
    items = []
    for path in sorted(EXERCISES.glob("*/*.json")):
        if path.name.startswith("_") or path.name == "index.json":
            continue
        config = json.loads(path.read_text(encoding="utf-8"))
        category = path.parent.name
        rel = path.relative_to(EXERCISES).as_posix()
        category_slug = slugify(category)
        slug = slugify(config.get("slug") or path.stem)
        if not slug:
            raise ValueError(f"Cannot create URL slug for {path}")
        region = config.get("region") or LABELS.get(category, category)
        title = config.get("title") or config.get("appTitle") or path.stem.replace("-", " ").title()
        app_title = config.get("appTitle") or title
        region_genitive = GENITIVE.get(region, region)
        seo_h1 = config.get("seoTitle") or f"{title} {region_genitive} – slepá mapa"
        seo_title = config.get("seoTitle") or f"{title} {region_genitive} – slepá mapa online | Slepá mapa"
        description = config.get("seoDescription") or config.get("description") or f"Procvičte si {title.lower()} – {region.lower()} na interaktivní slepé mapě. Zdarma a bez registrace."
        if config.get("recommendedGrade"):
            description = description.rstrip(".") + f" Doporučeno: {config['recommendedGrade']}."
        url_path = f"/{category_slug}/{slug}/"
        items.append({
            "title": title, "appTitle": app_title, "file": rel,
            "slug": slug, "category": category, "categorySlug": category_slug,
            "route": "#/" + category + "/" + path.stem, "url": url_path,
            "canonical": BASE + url_path, "description": config.get("description", description),
            "seoTitle": seo_title, "seoH1": seo_h1, "seoDescription": description,
            "recommendedGrade": config.get("recommendedGrade"),
            "region": region, "itemCount": config.get("itemCount", len(config.get("items", []))),
        })

    rank = {name:i for i,name in enumerate(ORDER)}
    items.sort(key=lambda x:(rank.get(x["category"],999),x["title"].casefold()))
    if len({item["url"] for item in items}) != len(items):
        raise ValueError("Duplicate exercise URL slug detected")
    category_ids = list(dict.fromkeys(item["category"] for item in items))
    catalog = {"version":2,"categories":[{"id":n,"title":LABELS.get(n,n)} for n in category_ids],"exercises":items}
    (EXERCISES/"index.json").write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

    homepage = ROOT/"index.html"
    template = homepage.read_text(encoding="utf-8")
    # Keep a server-rendered, crawlable set of ordinary links in the initial HTML.
    cards = []
    for item in items:
        cards.append(
            f'<a class="exercise-card" href="{text(item["url"])}">'
            f'<strong>{text(item["title"])}</strong><span>{text(item["description"])}</span>'
            f'<small>{text(item["itemCount"])} položek · Otevřít cvičení →</small></a>'
        )
    static_catalog = []
    for category in catalog["categories"]:
        group = [x for x in items if x["category"] == category["id"]]
        if not group: continue
        group_cards = []
        for item in group:
            group_cards.append(
                f"<a class='exercise-card' href='{text(item['url'])}'>"
                f"<strong>{text(item['title'])}</strong><span>{text(item['description'])}</span>"
                f"<small>{text(item['itemCount'])} položek · Otevřít cvičení →</small></a>"
            )
        static_catalog.append(
            f"<section class='catalog-category'><h2 class='catalog-heading'>{text(category['title'])} "
            f"<small>{len(group)} cvičení</small></h2><div class='catalog-grid'>{''.join(group_cards)}</div></section>"
        )
    template = re.sub(r'<div id="exerciseCatalog"[^>]*></div>', '<div id="exerciseCatalog" aria-live="polite">'+"".join(static_catalog)+'</div>', template)
    template = re.sub(r'<title>.*?</title>', '<title>Slepá mapa online – zeměpisná cvičení zdarma | Slepá mapa</title>', template, count=1, flags=re.S)
    template = re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="Procvičujte zeměpis na interaktivních slepých mapách. Státy, hlavní města, kontinenty, řeky, pohoří a další. Zdarma a bez registrace.">', template, count=1)
    template = re.sub(r'<link rel="canonical"[^>]*>', '<link rel="canonical" href="https://slepa-mapa.cz/">', template, count=1)
    template = re.sub(r'<meta name="robots"[^>]*>', '<meta name="robots" content="index,follow">', template, count=1)
    template = re.sub(r'<header><h1>.*?</h1>', '<header><h1>Slepá mapa online</h1>', template, count=1, flags=re.S)
    homepage.write_text(template,encoding="utf-8")

    # Every exercise gets a real directory index.html (GitHub Pages HTTP 200).
    for item in items:
        page = template
        page = re.sub(r'<title>.*?</title>', f'<title>{text(item["seoTitle"])}</title>', page, count=1, flags=re.S)
        page = re.sub(r'<meta name="description"[^>]*>', f'<meta name="description" content="{text(item["seoDescription"])}">', page, count=1)
        page = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="{text(item["canonical"])}">', page, count=1)
        page = re.sub(r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{text(item["seoTitle"])}">', page, count=1)
        page = re.sub(r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{text(item["seoDescription"])}">', page, count=1)
        page = re.sub(r'<meta property="og:url"[^>]*>', f'<meta property="og:url" content="{text(item["canonical"])}">', page, count=1)
        page = re.sub(r'<header><h1>.*?</h1>', f'<header><h1>{text(item["seoH1"])}</h1>', page, count=1, flags=re.S)
        intro = f'<section class="seo-intro"><p>{text(item["seoDescription"])}</p>'
        if item.get("recommendedGrade"):
            intro += f'<p>Doporučeno: {text(item["recommendedGrade"])}</p>'
        related = [x for x in items if x["category"] == item["category"] and x["file"] != item["file"]][:4]
        if related:
            intro += '<nav aria-label="Další cvičení v této oblasti"><p>Další cvičení:</p><ul>'
            intro += "".join(f'<li><a href="{text(x["url"])}">{text(x["title"])}</a></li>' for x in related)
            intro += '</ul></nav>'
        intro += '<p><a href="/">← Všechna cvičení</a></p></section>'
        page = page.replace('<main id="appMain"', intro+'\n<main id="appMain"',1)
        config = f'<script>window.SLEPAMAPA_EXERCISE_FILE={json.dumps(item["file"],ensure_ascii=False)};</script>\n'
        page = page.replace('<script src="/assets/app.js" defer></script>',config+'<script src="/assets/app.js" defer></script>',1)
        page = page.replace('<section id="setupPanel" class="landing">','<section id="setupPanel" class="landing">',1)
        target = ROOT/item["url"].strip("/")/"index.html"
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(page,encoding="utf-8")

    urls = [BASE+"/"] + [item["canonical"] for item in items]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap += "".join(f"  <url><loc>{text(url)}</loc></url>\n" for url in urls)
    sitemap += "</urlset>\n"
    (ROOT/"sitemap.xml").write_text(sitemap,encoding="utf-8")
    (ROOT/"robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: https://slepa-mapa.cz/sitemap.xml\n",encoding="utf-8")
    (ROOT/"404.html").write_text('''<!doctype html><html lang="cs"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Stránka nenalezena | Slepá mapa</title><meta name="robots" content="noindex,follow"><link rel="stylesheet" href="/assets/styles.css"></head><body><header><h1>Slepá mapa</h1></header><main class="setup"><aside><section class="landing"><div class="hero-copy"><h2>Stránka nebyla nalezena</h2><p>Požadované cvičení nebo stránka neexistuje.</p><p><a href="/" style="color:white">← Zpět na všechna cvičení</a></p></div></section></aside></main></body></html>''',encoding="utf-8")
    print(f"Built {len(items)} exercise pages, sitemap ({len(urls)} URLs), robots.txt and 404.html")

if __name__ == "__main__":
    build()
