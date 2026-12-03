#!/usr/bin/env python3
"""Download and localize all 77 Czech district polygons."""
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

ROOT=Path(__file__).resolve().parents[1]
CONFIG_PATH=ROOT/"exercises"/"Cesko"/"okresy.json"
GEODATA=ROOT/"geodata"
PAGE_SIZE=50
RETRIES=6
USER_AGENT="SlepaMapa-geodata-builder/1.1"

def norm(value):
    value=unicodedata.normalize("NFKD",str(value or ""))
    value="".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+"," ",value.lower()).strip()

def request_json(url,params):
    full_url=url+"?"+urlencode(params)
    req=Request(full_url,headers={"User-Agent":USER_AGENT,"Accept":"application/geo+json, application/json"})
    for attempt in range(RETRIES):
        try:
            with urlopen(req,timeout=120) as response:
                raw=response.read()
            data=json.loads(raw.decode("utf-8"))
            if data.get("error"):
                raise RuntimeError("ArcGIS error: "+json.dumps(data["error"],ensure_ascii=False))
            return data
        except (HTTPError,URLError,TimeoutError,socket.timeout,ConnectionError,
                http.client.IncompleteRead,http.client.RemoteDisconnected,
                json.JSONDecodeError,OSError) as exc:
            if attempt==RETRIES-1:
                raise RuntimeError(f"Download failed after {RETRIES} attempts: {full_url}: {exc}") from exc
            delay=min(2**attempt,20)
            print(f"  Retry {attempt+1}/{RETRIES-1} in {delay}s: {type(exc).__name__}: {exc}",flush=True)
            time.sleep(delay)

def main():
    config=json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    source=config["dataSource"]
    local_file=GEODATA/"cesko-okresy-1.geojson"
    if (os.environ.get("FORCE_GEODATA_REFRESH") != "1"
            and source.get("format")=="geojson"
            and str(source.get("url","")).startswith("/geodata/")
            and local_file.is_file()):
        print("Czech districts are already local; set FORCE_GEODATA_REFRESH=1 to download again.")
        return
    remote=source.get("sourceUrl") or source["url"]
    print(f"Downloading 77 Czech district polygons: {remote}",flush=True)
    features=[]
    offset=0
    while True:
        params=dict(source.get("params") or {})
        params.update({"f":"geojson","outSR":"4326","returnGeometry":"true",
                       "resultRecordCount":PAGE_SIZE,"resultOffset":offset,
                       "orderByFields":source["idField"]+" ASC"})
        page=request_json(remote,params)
        batch=page.get("features") or []
        if not batch:
            break
        features.extend(f for f in batch if f.get("geometry"))
        offset+=len(batch)
        print(f"  Received {offset} records",flush=True)
        if len(batch)<PAGE_SIZE and not page.get("exceededTransferLimit"):
            break
    if not features:
        raise RuntimeError("District service returned no geometries.")
    by_name={}
    for feature in features:
        props=feature.get("properties") or {}
        name=norm(props.get(source["nameField"]))
        if name:
            by_name.setdefault(name,[]).append(feature)
    output=[]
    matched=set()
    for item in config["items"]:
        candidates=by_name.get(norm(item["name"]),[])
        if not candidates:
            continue
        for feature in candidates:
            props=feature.get("properties") or {}
            output.append({"type":"Feature","properties":{
                "name":item["name"],"item_id":props.get(source["idField"]) or feature.get("id"),
                "item_type":"region"
            },"geometry":feature["geometry"]})
        matched.add(item["name"])
    # The source service exposes only 76 LAU1 districts: Prague is represented
    # separately as the CZ010 region. Reuse the already-local official region
    # geometry for the Prague district instead of silently omitting it.
    if "Praha" not in matched:
        regions_path=GEODATA/"cesko-regions-1.geojson"
        if not regions_path.exists():
            raise RuntimeError("Praha is absent from the district service and local region geometry is unavailable.")
        regions=json.loads(regions_path.read_text(encoding="utf-8"))
        prague=next((feature for feature in regions.get("features",[])
                     if (feature.get("properties") or {}).get("KOD_NUTS3")=="CZ010"
                     and feature.get("geometry")),None)
        if not prague:
            raise RuntimeError("Could not find CZ010 Prague geometry in local regions GeoJSON.")
        output.append({"type":"Feature","properties":{
            "name":"Praha","item_id":"CZ010","item_type":"region"
        },"geometry":prague["geometry"]})
        matched.add("Praha")
        print("  Added Praha from official CZ010 region geometry.",flush=True)
    missing=[item["name"] for item in config["items"] if item["name"] not in matched]
    if missing:
        raise RuntimeError("Missing district geometry for: "+", ".join(missing))
    if len(matched)!=77:
        raise RuntimeError(f"Expected 77 distinct districts, matched {len(matched)}.")
    GEODATA.mkdir(exist_ok=True)
    filename="cesko-okresy-1.geojson"
    target=GEODATA/filename
    temp=target.with_suffix(".geojson.tmp")
    temp.write_text(json.dumps({"type":"FeatureCollection","features":output},
                               ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    temp.replace(target)
    source["sourceUrl"]=remote
    source["url"]="/geodata/"+filename
    source["format"]="geojson"
    CONFIG_PATH.write_text(json.dumps(config,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"SUCCESS: saved {len(output)} district polygons; all 77 districts matched.")

if __name__=="__main__":
    main()
