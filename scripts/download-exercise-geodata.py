#!/usr/bin/env python3
"""Download and localize one exercise source at a time; currently Czech regions only."""
import json
import os
from pathlib import Path

from geodata_common import norm, request_json

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "exercises" / "Cesko" / "regions.json"
GEODATA = ROOT / "geodata"
PAGE_SIZE = 100
USER_AGENT = "SlepaMapa-geodata-builder/1.1"



def main():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    source = config["dataSource"]
    if (os.environ.get("FORCE_GEODATA_REFRESH") != "1"
            and source.get("format") == "geojson"
            and str(source.get("url", "")).startswith("/geodata/")
            and (GEODATA / Path(source["url"]).name).is_file()):
        print("Czech regions are already local; set FORCE_GEODATA_REFRESH=1 to download again.")
        return
    remote = source.get("sourceUrl") or source["url"]
    print(f"Downloading Czech regions from {remote}", flush=True)
    features, offset = [], 0
    while True:
        params = dict(source.get("params") or {})
        params.update({
            "f": "geojson", "outSR": "4326", "returnGeometry": "true",
            "resultRecordCount": PAGE_SIZE, "resultOffset": offset,
            "orderByFields": source["idField"] + " ASC"
        })
        page = request_json(remote, params)
        batch = page.get("features") or []
        if not batch:
            break
        features.extend(feature for feature in batch if feature.get("geometry"))
        offset += len(batch)
        print(f"  Received {offset} records", flush=True)
        if len(batch) < PAGE_SIZE and not page.get("exceededTransferLimit"):
            break
    if not features:
        raise RuntimeError("ArcGIS returned no geometries.")
    matched = set()
    for feature in features:
        props = feature.get("properties") or {}
        code = str(props.get(source.get("codeField"), "")).strip()
        name = norm(props.get(source.get("nameField")))
        for item in config["items"]:
            if code == str(item.get("code", "")).strip() or name == norm(item["name"]):
                matched.add(item["name"])
    missing = [item["name"] for item in config["items"] if item["name"] not in matched]
    if missing:
        raise RuntimeError("Missing geometry for: " + ", ".join(missing))
    GEODATA.mkdir(exist_ok=True)
    filename = "cesko-regions-1.geojson"
    target = GEODATA / filename
    temporary = target.with_suffix(".geojson.tmp")
    temporary.write_text(json.dumps({"type": "FeatureCollection", "features": features},
                                    ensure_ascii=False, separators=(",", ":")) + "\n",
                         encoding="utf-8")
    temporary.replace(target)
    source["sourceUrl"] = remote
    source["url"] = "/geodata/" + filename
    source["format"] = "geojson"
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUCCESS: saved {len(features)} geometries; all {len(matched)} Czech regions matched.")

if __name__ == "__main__":
    main()
