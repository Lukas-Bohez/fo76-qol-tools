"""Build pickups.zip: where food, drink, chems and ingredients are placed in the world. Read-only on the game.

Rerun after a game patch:  python build_pickups.py   (then build.ps1)
"""
import io, json, math, re, zipfile, functools
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

from esm import *

HERE = Path(__file__).parent
TOP_PER_ITEM = 15
NEAR_MARKER = 120 * 70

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


def body(pos, size, flags):
    data = e.m[pos + 24:pos + 24 + size]
    return zlib.decompress(data[4:]) if flags & 0x40000 else data


# ---------- which placed objects give which item ----------
items = {fid: meta(p, sz, f)[1] for _, p, sz, f, fid, _ in e.group(b"ALCH")}
items = {k: v for k, v in items.items() if v and not re.search(r"^(zzz|test|debug|dummy)", v, re.I)}
lists = {fid: (p, sz, f) for _, p, sz, f, fid, _ in e.group(b"LVLI")}


@functools.lru_cache(maxsize=None)
def certain_item(fid, depth=0):
    """The one item this base always gives, or None when it is random."""
    if fid in items:
        return fid
    if fid not in lists or depth > 5:
        return None
    found = set()
    for tag, val in e.subs(*lists[fid]):
        if tag == b"LVLO":
            found.add(certain_item(u32(val) if len(val) == 4 else struct.unpack_from("<I", val, 4)[0], depth + 1))
        elif tag == b"LVOV" and struct.unpack("<f", val[:4])[0] > 5:
            return None
        elif tag == b"LVCV" and struct.unpack("<f", val[:4])[0] > 5:
            return None
    return found.pop() if len(found) == 1 else None


bases = {fid: fid for fid in items}
for fid in lists:
    if certain_item(fid):
        bases[fid] = certain_item(fid)
for _, p, sz, f, fid, _ in e.group(b"FLOR"):  # plants: harvest gives PFIG
    for tag, val in e.subs(p, sz, f):
        if tag == b"PFIG" and certain_item(u32(val)):
            bases[fid] = certain_item(u32(val))
print("items", len(items), "placeable bases", len(bases))

# ---------- world pass ----------
cells, markers, doors, found, positions = {}, [], {}, [], {}
wanted_links = set()


def walk_world(top):
    worlds = {}
    pos0, size0 = e.top[top]
    for kind, pos, size, flags, fid, stack in e.walk(pos0 + 24, pos0 + size0):
        if kind == b"WRLD":
            worlds[fid] = meta(pos, size, flags)[0]
            continue
        if kind == b"CELL":
            edid, full = meta(pos, size, flags)
            cells[fid] = full or edid
            continue
        if kind != b"REFR":
            continue
        raw = body(pos, size, flags)
        at = raw.find(b"NAME\x04\x00")
        base = u32(raw[at + 6:]) if at >= 0 else None
        marker, door = b"XMRK" in raw, b"XTEL" in raw
        if base not in bases and not marker and not door and fid not in wanted_links:
            continue
        xyz = tel = link = None
        full = ""
        for tag, val in e.subs(pos, size, flags):
            if tag == b"DATA" and len(val) >= 12:
                xyz = struct.unpack_from("<3f", val)
            elif tag == b"XTEL":
                tel = (u32(val), struct.unpack_from("<3f", val, 4))
            elif tag == b"FULL" and len(val) == 4:
                full = s.get(u32(val), "")
            elif tag == b"XLKR" and len(val) == 8 and u32(val) == 0:
                link = struct.unpack_from("<I", val, 4)[0]
        if xyz is None:
            continue
        cell = next((u32(l) for g, l in reversed(stack) if g in (6, 8, 9)), None)
        world = worlds.get(next((u32(l) for g, l in stack if g == 1), None))
        if fid in wanted_links:
            positions[fid] = xyz
        if marker and full and world == "APPALACHIA":
            markers.append((full, xyz, link))
        if tel:
            doors[fid] = (cell, world, xyz, tel)
        if base in bases and not flags & 0x820:  # skip deleted and initially disabled
            found.append((bases[base], cell if top == b"CELL" else None, world, xyz))


walk_world(b"WRLD")  # first pass: learn which references are fast travel arrival points
wanted_links = {m[2] for m in markers if m[2]}
markers.clear()
found.clear()
walk_world(b"CELL")
walk_world(b"WRLD")
print("placed pickups", len(found), "markers", len(markers))

# interiors you can actually walk into from the open world (this drops test cells and expeditions)
entry = {}  # interior cell -> arrival position
changed = True
while changed:
    changed = False
    for cell, world, xyz, tel in doors.values():
        other = doors.get(tel[0])
        if not other or other[1] is not None or other[0] in entry:
            continue
        if world == "APPALACHIA" or cell in entry:
            entry[other[0]] = tel[1]
            changed = True

# ---------- group into places ----------
spots = defaultdict(lambda: defaultdict(list))  # item -> place -> points
grid = defaultdict(list)
for m in markers:
    grid[(int(m[1][0] // NEAR_MARKER), int(m[1][1] // NEAR_MARKER))].append(m)
for item, cell, world, xyz in found:
    if world == "APPALACHIA":
        gx, gy = int(xyz[0] // NEAR_MARKER), int(xyz[1] // NEAR_MARKER)
        near = [m for i in (-1, 0, 1) for j in (-1, 0, 1) for m in grid.get((gx + i, gy + j), ())]
        if not near:
            continue
        best = min(near, key=lambda m: math.dist(m[1][:2], xyz[:2]))
        if math.dist(best[1][:2], xyz[:2]) > NEAR_MARKER:
            continue
        place = ("out", best[0])
    elif world is None and cell in entry:
        place = ("in", cell)
    else:
        continue
    spots[items[item]][place].append(xyz)

kept = {name: sorted(places.items(), key=lambda kv: -len(kv[1]))[:TOP_PER_ITEM] for name, places in spots.items()}
places = {}
for name, top in kept.items():
    for place, points in top:
        places.setdefault(place, [])
        places[place] += points

# ---------- floor plans (north up) ----------
outdoor = defaultdict(list)
indoor = defaultdict(list)
need_cells = {p[1] for p in places if p[0] == "in"}
starts = {}
for place in places:
    if place[0] == "out":
        marker = next(m for m in markers if m[0] == place[1])
        starts[place] = (positions.get(marker[2], marker[1]), "Fast travel")
    else:
        starts[place] = (entry[place[1]], "Ingang")
frames = {}
for place, points in places.items():
    every = points + [starts[place][0]]
    xs, ys = [p[0] for p in every], [p[1] for p in every]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 2200) * 1.2
    frames[place] = ((max(xs) + min(xs)) / 2 - span / 2, (max(ys) + min(ys)) / 2 - span / 2, span)
TILE = 4096
tiles = defaultdict(list)
for place, (x0, y0, span) in frames.items():
    if place[0] == "out":
        for i in range(int(x0 // TILE), int((x0 + span) // TILE) + 1):
            for j in range(int(y0 // TILE), int((y0 + span) // TILE) + 1):
                tiles[(i, j)].append(place)
for top in (b"CELL", b"WRLD"):
    worlds = {}
    pos0, size0 = e.top[top]
    for kind, pos, size, flags, fid, stack in e.walk(pos0 + 24, pos0 + size0):
        if kind == b"WRLD":
            worlds[fid] = meta(pos, size, flags)[0]
        if kind != b"NAVM":
            continue
        cell = next((u32(l) for g, l in reversed(stack) if g in (6, 8, 9)), None)
        world = worlds.get(next((u32(l) for g, l in stack if g == 1), None))
        if top == b"CELL" and cell not in need_cells:
            continue
        if top == b"WRLD" and world != "APPALACHIA":
            continue
        for tag, val in e.subs(pos, size, flags):
            if tag != b"NVNM":
                continue
            nv = u32(val[16:])
            verts = [struct.unpack_from("<3f", val, 20 + i * 12) for i in range(nv)]
            if top == b"WRLD" and not any((int(p[0] // TILE), int(p[1] // TILE)) in tiles for p in verts[::8]):
                continue
            off = 20 + nv * 12
            for i in range(u32(val[off:])):
                idx = struct.unpack_from("<3H", val, off + 4 + i * 21)
                if max(idx) >= nv:
                    continue
                tri = tuple(verts[j] for j in idx)
                if top == b"CELL":
                    indoor[cell].append(tri)
                else:
                    outdoor[(int(tri[0][0] // TILE), int(tri[0][1] // TILE))].append(tri)


def plan(place):
    size = 1400
    x0, y0, span = frames[place]
    if place[0] == "in":
        triangles = indoor[place[1]]
    else:
        triangles = [t for i in range(int(x0 // TILE) - 1, int((x0 + span) // TILE) + 1)
                     for j in range(int(y0 // TILE) - 1, int((y0 + span) // TILE) + 1) for t in outdoor.get((i, j), ())]
    image = Image.new("RGB", (size, size), (16, 24, 19))
    draw = ImageDraw.Draw(image)
    heights = [p[2] for p in places[place]]
    low, high = min(heights) - 400, max(heights) + 400
    for tri in sorted(triangles, key=lambda t: t[0][2]):
        shade = min(1.0, max(0.0, (tri[0][2] - low) / (high - low)))
        colour = (int(40 + 50 * shade), int(60 + 56 * shade), int(50 + 46 * shade))
        draw.polygon([((p[0] - x0) / span * size, size - (p[1] - y0) / span * size) for p in tri], fill=colour)
    return image.resize((700, 700), Image.LANCZOS)


zipped = zipfile.ZipFile(HERE / "pickups.zip", "w", zipfile.ZIP_DEFLATED)
order = sorted(places, key=str)
records = []
for number, place in enumerate(order):
    buffer = io.BytesIO()
    plan(place).quantize(colors=48).save(buffer, "PNG", optimize=True)
    name = f"place{number}.png"
    zipped.writestr(name, buffer.getvalue())
    x0, y0, span = frames[place]
    start, label = starts[place]
    records.append({"Name": place[1] if place[0] == "out" else "Binnen: " + cells.get(place[1], "?"),
                    "Image": name, "MinX": round(x0), "MinY": round(y0), "Span": round(span),
                    "Start": [round(v) for v in start], "StartLabel": label})
index = {place: i for i, place in enumerate(order)}
data = {"Places": records,
        "Items": {name: [{"Place": index[place], "Points": [[round(v) for v in p] for p in points]}
                         for place, points in top] for name, top in kept.items()}}
zipped.writestr("pickups.json", json.dumps(data, separators=(",", ":")))
zipped.close()
print("items with spots", len(kept), "places", len(order), "zip MB", round((HERE / "pickups.zip").stat().st_size / 1e6, 2))
for name in ("Salt", "Pepper", "Nuka-Cola", "Corn"):
    print(name, [(records[index[p]]["Name"], len(pts)) for p, pts in kept.get(name, [])[:6]])
