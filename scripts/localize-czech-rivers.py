#!/usr/bin/env python3
"""Download Czech rivers and water bodies into local GeoJSON files."""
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
CONFIG_PATH = ROOT / "exercises" / "Cesko" / "rivers.json"
GEODATA = ROOT / "geodata"
PAGE_SIZE = 100
RETRIES = 6
USER_AGENT = "SlepaMapa-geodata-builder/1.1"

def norm(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

def request_json(url, params):
    full_url = url + "?" + urlencode(params)
    req = Request(full_url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json, application/json"})
    for attempt in range(RETRIES):
        try:
            with urlopen(req, timeout=120) as response:
                raw = response.read()
            data = json.loads(raw.decode("utf-8"))
            if data.get("error"):
                raise RuntimeError("ArcGIS error: " + json.dumps(data["error"], ensure_ascii=False))
            return data
        except (HTTPError, URLError, TimeoutError, socket.timeout, ConnectionError,
                http.client.IncompleteRead, http.client.RemoteDisconnected,
                json.JSONDecodeError, OSError) as exc:
            if attempt == RETRIES - 1:
                raise RuntimeError(f"Download failed after {RETRIES} attempts: {full_url}: {exc}") from exc
            delay = min(2 ** attempt, 20)
            print(f"  Retry {attempt + 1}/{RETRIES - 1} in {delay}s: {type(exc).__name__}: {exc}", flush=True)
            time.sleep(delay)

def download(source, label):
    remote = source.get("sourceUrl") or source["url"]
    print(f"Downloading {label}: {remote}", flush=True)
    features, offset = [], 0
    while True:
        params = dict(source.get("params") or {})
        params.update({"f":"geojson","outSR":"4326","returnGeometry":"true",
                       "resultRecordCount":PAGE_SIZE,"resultOffset":offset,
                       "orderByFields":source["idField"] + " ASC"})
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
        raise RuntimeError(f"{label} returned no geometry.")
    return {"type":"FeatureCollection","features":features}

def coordinates(value, points):
    if not isinstance(value, list):
        return
    if len(value) >= 2 and isinstance(value[0], (int,float)) and isinstance(value[1], (int,float)):
        points.append((value[0], value[1]))
    else:
        for child in value:
            coordinates(child, points)

def intersects_bounds(feature, bounds):
    if not bounds:
        return True
    points=[]
    coordinates((feature.get("geometry") or {}).get("coordinates"), points)
    if not points:
        return False
    west,south,east,north=bounds
    return not (max(p[0] for p in points)<west or min(p[0] for p in points)>east or
                max(p[1] for p in points)<south or min(p[1] for p in points)>north)

def matched_item(feature, source, items):
    props=feature.get("properties") or {}
    raw_names=[props.get(source.get("nameField")),props.get("NAZEV_ASCII")]
    names={norm(name) for name in raw_names if name}
    code=str(props.get(source.get("codeField"),"")).strip() if source.get("codeField") else ""
    for item in items:
        aliases={norm(name) for name in [item.get("name"),*(item.get("aliases") or [])] if name}
        if code and item.get("code") and code==str(item["code"]).strip():
            return item
        if names.intersection(aliases) and intersects_bounds(feature,item.get("matchBounds")):
            return item
    return None

def main():
    config=json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    sources=config.get("dataSources") or []
    local_files=["cesko-rivers-1.geojson","cesko-rivers-2.geojson"]
    if (os.environ.get("FORCE_GEODATA_REFRESH") != "1" and len(sources)==2
            and all(str(source.get("url", "")).startswith("/geodata/") for source in sources)
            and all((GEODATA/name).is_file() for name in local_files)):
        print("Czech rivers and water bodies are already local; set FORCE_GEODATA_REFRESH=1 to download again.")
        return
    if len(sources)!=2:
        raise RuntimeError(f"Expected two ordered sources, found {len(sources)}.")
    output=[]
    covered=set()
    for index,source in enumerate(sources):
        data=download(source,"river lines" if index==0 else "water bodies")
        converted=[]
        for feature in data["features"]:
            item=matched_item(feature,source,config["items"])
            if not item:
                continue
            props=feature.get("properties") or {}
            converted.append({
                "type":"Feature",
                "properties":{
                    "name":item["name"],
                    "item_id":props.get(source.get("idField")) or feature.get("id") or props.get("OBJECTID"),
                    "item_type":"river" if index==0 else "waterbody"
                },
                "geometry":feature["geometry"]
            })
            covered.add(item["name"])
        if not converted:
            raise RuntimeError(f"No exercise items matched source {index+1}.")
        output.append({"type":"FeatureCollection","features":converted})
        print(f"  Matched {len({f['properties']['name'] for f in converted})} exercise names; {len(converted)} geometries retained.")
    missing=[item["name"] for item in config["items"] if item["name"] not in covered]
    if missing:
        raise RuntimeError("No matching geometry for: "+", ".join(missing))
    GEODATA.mkdir(exist_ok=True)
    for filename,data in zip(local_files,output):
        target=GEODATA/filename
        temp=target.with_suffix(".geojson.tmp")
        temp.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        temp.replace(target)
    for source,filename in zip(sources,local_files):
        remote=source.get("sourceUrl") or source["url"]
        source["sourceUrl"]=remote
        source["url"]="/geodata/"+filename
        source["format"]="geojson"
    config["dataSources"]=sources
    config.pop("dataSource",None)
    CONFIG_PATH.write_text(json.dumps(config,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"SUCCESS: all {len(config['items'])} exercise items covered by {len(output)} local GeoJSON files.")

if __name__=="__main__":
    main()
