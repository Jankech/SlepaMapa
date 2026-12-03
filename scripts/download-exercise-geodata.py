#!/usr/bin/env python3
"""Download every remote ArcGIS exercise source into local GeoJSON before publishing."""
import json
import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ROOT / "exercises"
GEODATA = ROOT / "geodata"
PAGE_SIZE = 1000
USER_AGENT = "SlepaMapa-geodata-builder/1.0 (GitHub Actions)"

def norm(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

def request_json(url, params):
    full_url = url + "?" + urlencode(params)
    req = Request(full_url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json, application/json"})
    for attempt in range(5):
        try:
            with urlopen(req, timeout=90) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("error"):
                raise RuntimeError(f"ArcGIS error: {data['error']}")
            return data
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            if attempt == 4:
                raise RuntimeError(f"Download failed: {full_url}: {exc}") from exc
            time.sleep(2 ** attempt)

def download(source):
    if source.get("format") == "geojson" and str(source.get("url", "")).startswith("/geodata/"):
        return None
    remote = source.get("sourceUrl") or source.get("url")
    if not remote or not remote.startswith("http"):
        raise RuntimeError(f"Unsupported geodata URL: {remote}")
    features, offset, previous = [], 0, None
    while True:
        params = dict(source.get("params") or {})
        params.update({"f": "geojson", "outSR": "4326", "returnGeometry": "true",
                       "resultRecordCount": PAGE_SIZE, "resultOffset": offset})
        if source.get("idField"):
            params["orderByFields"] = source["idField"] + " ASC"
        page = request_json(remote, params)
        batch = page.get("features") or []
        if not batch:
            break
        first = batch[0].get("properties", {}).get(source.get("idField"))
        if offset and first is not None and first == previous:
            raise RuntimeError(f"Server ignored pagination: {remote}")
        previous = first
        features.extend(f for f in batch if f.get("geometry"))
        offset += len(batch)
        if len(batch) < PAGE_SIZE and not page.get("exceededTransferLimit"):
            break
    if not features:
        raise RuntimeError(f"Source returned no geometries: {remote}")
    return {"type": "FeatureCollection", "features": features}

def matches(feature, source, item):
    props = feature.get("properties") or {}
    names = [props.get(source.get("nameField")), props.get("NAZEV_ASCII")]
    wanted = {norm(x) for x in [item.get("name"), *(item.get("aliases") or [])] if x}
    if source.get("codeField") and item.get("code"):
        if str(props.get(source["codeField"], "")).strip() == str(item["code"]).strip():
            return True
    return any(norm(x) in wanted for x in names if x)

def main():
    GEODATA.mkdir(exist_ok=True)
    converted = 0
    for config_path in sorted(EXERCISES.glob("*/*.json")):
        if config_path.name in {"index.json", "TEMPLATE.json"} or config_path.name.startswith("_"):
            continue
        config = json.loads(config_path.read_text(encoding="utf-8"))
        sources = config.get("dataSources") or ([config["dataSource"]] if config.get("dataSource") else [])
        if not sources:
            continue
        changed = False
        for index, source in enumerate(sources):
            if source.get("format") == "geojson" and str(source.get("url", "")).startswith("/geodata/"):
                continue
            remote = source.get("sourceUrl") or source.get("url")
            if not remote or not remote.startswith("http"):
                continue
            data = download(source)
            if data is None:
                continue
            matched = {item["name"] for item in config.get("items", [])
                       if any(matches(feature, source, item) for feature in data["features"])}
            fallback = {item["name"] for item in config.get("items", []) if item.get("fallbackGeometry")}
            uncovered = [item["name"] for item in config.get("items", [])
                         if item["name"] not in matched and item["name"] not in fallback]
            if not matched:
                raise RuntimeError(f"No exercise items matched {config_path}: {remote}")
            filename = f"{config_path.parent.name.lower()}-{config_path.stem.lower()}-{index + 1}.geojson"
            target = GEODATA / filename
            target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
            source["sourceUrl"] = remote
            source["url"] = "/geodata/" + filename
            source["format"] = "geojson"
            changed = True
            converted += 1
            print(f"{config_path}: {len(data['features'])} geometries; matched {len(matched)}/{len(config.get('items', []))}")
            if uncovered:
                print("  WARNING: no downloaded geometry or fallback for: " + ", ".join(uncovered))
        if changed:
            if "dataSource" in config and not config.get("dataSources"):
                config["dataSource"] = sources[0]
            else:
                config["dataSources"] = sources
            config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Downloaded {converted} remote source(s).")
    
if __name__ == "__main__":
    main()
