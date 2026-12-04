"""Build places.json: where every finder result is on the world map (guide coordinates 0..4096).

Outdoor places sit on their map marker; interiors on the door you walk through outside.
Rerun after a game patch:  python build_places.py   (then build.ps1)
"""
import json, math, re, struct, zipfile, zlib
from pathlib import Path

from esm import *

HERE = Path(__file__).parent
RESORT = "The Whitespring Resort"

e = Esm()
s = strings()


def meta(pos, size, flags):
    edid = full = ""
    for tag, val in e.subs(pos, size, flags):
        if tag == b"EDID":
            edid = z(val)
        elif tag == b"FULL" and len(val) == 4:
            full = s.get(u32(val), "")
    return edid, full


cells, markers, doors, vendors_at = {}, [], {}, {}
for top in (b"CELL", b"WRLD"):
    worlds = {}
    start, length = e.top[top]
    for kind, pos, size, flags, fid, stack in e.walk(start + 24, start + length):
        if kind == b"WRLD":
            worlds[fid] = meta(pos, size, flags)[0]
            continue
        if kind == b"CELL":
            edid, full = meta(pos, size, flags)
            cells[fid] = full or edid
            continue
        if kind not in (b"REFR", b"ACHR"):
            continue
        raw = e.m[pos + 24:pos + 24 + size]
        if flags & 0x40000:
            raw = zlib.decompress(raw[4:])
        marker, door = b"XMRK" in raw, b"XTEL" in raw
        if kind == b"REFR" and not marker and not door:
            continue
        xyz = tel = base = None
        full = ""
        for tag, val in e.subs(pos, size, flags):
            if tag == b"DATA" and len(val) >= 12:
                xyz = struct.unpack_from("<3f", val)
            elif tag == b"XTEL":
                tel = u32(val)
            elif tag == b"NAME":
                base = u32(val)
            elif tag == b"FULL" and len(val) == 4:
                full = s.get(u32(val), "")
        if xyz is None:
            continue
        cell = next((u32(l) for g, l in reversed(stack) if g in (6, 8, 9)), None)
        world = worlds.get(next((u32(l) for g, l in stack if g == 1), None))
        if marker and full and world == "APPALACHIA":
            markers.append((full, xyz))
        if tel:
            doors[fid] = (cell, world, xyz, tel)
        if kind == b"ACHR":
            vendors_at.setdefault(base, (cell, world, xyz))

# ---------- world coordinates -> guide map coordinates ----------
guide = json.loads((HERE / "guide-expansion-data.json").read_text(encoding="utf-8-sig"))
pairs = [(xyz, (l["X"], l["Y"])) for name, xyz in markers for l in guide["Landmarks"] if l["Name"] == name]


def fit(world_axis, map_axis):
    xs = [p[0][world_axis] for p in pairs]
    ys = [p[1][map_axis] for p in pairs]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return slope, my - slope * mx


ax, bx = fit(0, 0)
ay, by = fit(1, 1)


def point(xyz, near=None):
    name = near or min(markers, key=lambda m: math.dist(m[1][:2], xyz[:2]))[0]
    return {"X": round(ax * xyz[0] + bx), "Y": round(ay * xyz[1] + by), "Near": name}


def entrances(target):
    """Outside doors that lead to this interior, also through other interiors: (doors passed, position)."""
    seen, queue, hits = {target}, [(target, 1)], []
    while queue:
        cell, depth = queue.pop(0)
        for source, world, xyz, tel in doors.values():
            other = doors.get(tel)
            if not other or other[1] is not None or other[0] != cell:
                continue
            if world == "APPALACHIA":
                hits.append((depth, xyz))
            elif world is None and source not in seen:
                seen.add(source)
                queue.append((source, depth + 1))
    return hits


places = {}
for name, xyz in markers:
    places.setdefault(name, point(xyz, name))
for cell, name in cells.items():
    hits = entrances(cell) if name else []
    if not hits:
        continue
    # several ways in: take the one at the marker with the same name, else the most direct one
    own = [xyz for marker, xyz in markers if marker == name]
    best = min(hits, key=lambda h: (math.dist(h[1][:2], own[0][:2]) if own else h[0]))[1]
    places.setdefault("Binnen: " + name, point(best))

# vendors, under the same wording the finder shows
resort = places[RESORT]
for shop in json.loads(zipfile.ZipFile(HERE / "shops.zip").read("shops.json")):
    label = shop["Place"]
    if shop["Whitespring"]:
        places.setdefault(label, resort)
    elif label.startswith("Bij ") and label[4:] in places:
        places.setdefault(label, places[label[4:]])

(HERE / "places.json").write_text(json.dumps(places, separators=(",", ":")), encoding="utf-8")

# ---------- report what has no position ----------
pickups = json.loads(zipfile.ZipFile(HERE / "pickups.zip").read("pickups.json"))
wanted = [p["Name"] for p in pickups["Places"]]
shop_labels = [x["Place"] for x in json.loads(zipfile.ZipFile(HERE / "shops.zip").read("shops.json"))]
print(len(places), "places | pickup places without position:", sorted({n for n in wanted if n not in places}))
print("vendor places without position:", sorted({n for n in shop_labels if n not in places}))
for name in ("Binnen: Vault 79", "Mosstown", "Camden Park", "Whitespring Refuge"):
    print(name, places.get(name))
