#!/usr/bin/env python3
"""Download and localize one exercise source at a time; currently Czech regions only."""
import http.client
import json
import os
import re
import socket
import time
import unicodedata
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "exercises" / "Cesko" / "regions.json"
GEODATA = ROOT / "geodata"
PAGE_SIZE = 100
USER_AGENT = "SlepaMapa-geodata-builder/1.1"

def norm(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

def request_json(url, params):
    full_url = url + "?" + urlencode(params)
    req = Request(full_url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json, application/json"})
    for attempt in range(6):
        try:
            with urlopen(req, timeout=120) as response:
                raw = response.read()
            data = json.loads(raw.decode("utf-8"))
            if data.get("error"):
                raise RuntimeError(f"ArcGIS error: {data['error']}")
            return data
        except (HTTPError, URLError, TimeoutError, socket.timeout, ConnectionError,
                http.client.IncompleteRead, http.client.RemoteDisconnected,
                json.JSONDecodeError, OSError) as exc:
            if attempt == 5:
                raise RuntimeError(f"Download failed after 6 attempts: {exc}") from exc
            delay = min(2 ** attempt, 20)
            print(f"  Retry {attempt + 1}/5 in {delay}s: {type(exc).__name__}: {exc}", flush=True)
            time.sleep(delay)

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
