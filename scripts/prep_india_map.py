import json
import pathlib

ASSETS = pathlib.Path(r"c:\Users\rahul\Videos\gta\haryana-kisan\assets")
gj = json.loads((ASSETS / "india_states.geojson").read_text(encoding="utf-8"))

def simplify_ring(ring, step=1):
    # Downsample very dense coastline rings safely while keeping sharp Haryana state outline!
    if len(ring) <= 180:
        return [[round(p[0], 3), round(p[1], 3)] for p in ring]
    out = [[round(ring[i][0], 3), round(ring[i][1], 3)] for i in range(0, len(ring), step)]
    if out[-1] != out[0]:
        out.append(out[0])
    return out

states = []
for feat in gj.get("features", []):
    props = feat.get("properties", {})
    name = (props.get("NAME_1") or props.get("ST_NM") or props.get("name") or "").strip()
    is_hr = name.lower() == "haryana"
    geom = feat.get("geometry", {})
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    rings_out = []
    for poly in polys:
        if not poly:
            continue
        outer = poly[0]
        step = 2 if is_hr else max(1, len(outer) // 90)
        if len(outer) >= 4:
            rings_out.append(simplify_ring(outer, step))
    if rings_out:
        states.append({"name": name, "is_haryana": is_hr, "rings": rings_out})

out = ASSETS / "india_haryana_lite.json"
out.write_text(json.dumps(states), encoding="utf-8")
hr = [s for s in states if s["is_haryana"]]
print(f"Saved {len(states)} states -> {out} ({out.stat().st_size // 1024} KB), Haryana found: {len(hr)}")
if hr:
    print("Haryana rings:", len(hr[0]["rings"]), "pts:", len(hr[0]["rings"][0]))
