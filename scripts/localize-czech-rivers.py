#!/usr/bin/env python3
"""Download Czech rivers and water bodies into local GeoJSON files."""
import json
import os
from pathlib import Path

from geodata_common import norm, request_json

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "exercises" / "Cesko" / "rivers.json"
GEODATA = ROOT / "geodata"
PAGE_SIZE = 100
RETRIES = 6
USER_AGENT = "SlepaMapa-geodata-builder/1.1"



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
