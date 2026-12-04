"""Build the shop finder data (shops.zip) from the installed game files. Read-only on the game.

Rerun after a game patch:  python build_shops.py
Then rebuild the app:      powershell -File build.ps1
"""
import heapq, io, json, math, re, zipfile
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from esm import *

HERE = Path(__file__).parent
UNITS_PER_METER = 70.0
START_MARKER = "The Whitespring Resort"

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


# ---------- vendors, stock ----------
npc_recs = {fid: (pos, size, flags) for _, pos, size, flags, fid, _ in e.group(b"NPC_")}
faction_chest = {}
for _, pos, size, flags, fid, _ in e.group(b"FACT"):
    for tag, val in e.subs(pos, size, flags):
        if tag == b"VENC":
            faction_chest[fid] = u32(val)


def npc_chest(fid, depth=0):
    if fid not in npc_recs or depth > 4:
        return None
    template = None
    for tag, val in e.subs(*npc_recs[fid]):
        if tag == b"SNAM" and u32(val) in faction_chest:
            return faction_chest[u32(val)]
        if tag == b"TPLT":
            template = u32(val)
    return npc_chest(template, depth + 1) if template else None


vendors = {}
for fid in npc_recs:
    edid, name = meta(*npc_recs[fid])
    if re.search("vendor", edid, re.I) and not re.search("^(zzz|cut|test|debug)", edid, re.I):
        chest = npc_chest(fid)
        if chest and name:
            vendors[fid] = {"edid": edid, "name": name, "chest": chest}

# ---------- world: cells, placed vendors, doors, markers, floors ----------
chest_refs = {v["chest"] for v in vendors.values()}
cells, worlds, placed, doors, chest_base, markers = {}, {}, {}, {}, {}, []
for top in (b"CELL", b"WRLD"):
    pos0, size0 = e.top[top]
    for kind, pos, size, flags, fid, stack in e.walk(pos0 + 24, pos0 + size0):
        if kind == b"WRLD":
            worlds[fid] = meta(pos, size, flags)[0]
        elif kind == b"CELL":
            edid, full = meta(pos, size, flags)
            cells[fid] = {"edid": edid, "name": full}
        elif kind in (b"ACHR", b"REFR"):
            raw = body(pos, size, flags)
            marker = b"XMRK" in raw
            if kind == b"REFR" and fid not in chest_refs and not marker and b"XTEL" not in raw:
                continue
            base = xyz = tel = None
            full = ""
            for tag, val in e.subs(pos, size, flags):
                if tag == b"NAME":
                    base = u32(val)
                elif tag == b"DATA" and len(val) >= 12:
                    xyz = struct.unpack_from("<3f", val)
                elif tag == b"XTEL":
                    tel = (u32(val), struct.unpack_from("<3f", val, 4))
                elif tag == b"FULL" and len(val) == 4:
                    full = s.get(u32(val), "")
            cell = next((u32(l) for g, l in reversed(stack) if g in (6, 8, 9)), None)
            world = worlds.get(next((u32(l) for g, l in stack if g == 1), None))
            here = {"cell": cell, "world": world, "pos": xyz}
            if fid in chest_refs:
                chest_base[fid] = base
            if marker and full and world == "APPALACHIA":
                markers.append((full, xyz))
            if kind == b"ACHR" and base in vendors and base not in placed:
                placed[base] = here
            if tel:
                doors[fid] = dict(here, tel=tel)

item_names = {}
for group in (b"ALCH", b"AMMO", b"WEAP", b"ARMO", b"MISC", b"BOOK", b"KEYM", b"NOTE", b"UTIL", b"CNCY"):
    if group in e.top:
        for _, pos, size, flags, fid, _ in e.group(group):
            item_names[fid] = meta(pos, size, flags)[1]
lists = {fid: (pos, size, flags) for _, pos, size, flags, fid, _ in e.group(b"LVLI")}
containers = {fid: (pos, size, flags) for _, pos, size, flags, fid, _ in e.group(b"CONT")}
list_cache = {}


def expand(fid, seen=frozenset()):
    if fid in item_names:
        return {item_names[fid]} if item_names[fid] else set()
    if fid not in lists or fid in seen:
        return set()
    if fid not in list_cache:
        out = set()
        for tag, val in e.subs(*lists[fid]):
            if tag == b"LVLO":
                ref = u32(val) if len(val) == 4 else struct.unpack_from("<I", val, 4)[0]
                out |= expand(ref, seen | {fid})
        list_cache[fid] = out
    return list_cache[fid]


for fid, v in vendors.items():
    base = chest_base.get(v["chest"])
    stock = set()
    if base in containers:
        for tag, val in e.subs(*containers[base]):
            if tag == b"CNTO":
                stock |= expand(u32(val))
    v["items"] = sorted(n for n in stock if not re.search(r"^(zzz|test|debug|dummy)", n, re.I))

shops = {f: v for f, v in vendors.items() if f in placed and v["items"]}


# rough chance (0-1) that one restock of a leveled list contains the item
def entries(fid):
    use_all, out = False, []
    for tag, val in e.subs(*lists[fid]):
        if tag == b"LVLF":
            use_all = bool(val[0] & 4)
        elif tag == b"LVLO":
            out.append([u32(val) if len(val) == 4 else struct.unpack_from("<I", val, 4)[0], 0.0, 1.0])
        elif tag == b"LVOV" and out:
            out[-1][1] = min(100.0, max(0.0, struct.unpack("<f", val[:4])[0]))
        elif tag == b"LVIV" and out:
            out[-1][2] = struct.unpack("<f", val[:4])[0]
    return use_all, out


chances = {}


def chance(fid):
    """{item name: probability} for one roll of fid."""
    if fid in item_names:
        return {item_names[fid]: 1.0} if item_names[fid] else {}
    if fid not in lists:
        return {}
    if fid not in chances:
        chances[fid] = {}  # guards against loops
        use_all, out = entries(fid)
        rolled = [{n: (1 - none / 100) * (1 - (1 - p) ** max(1, round(count))) for n, p in chance(ref).items()}
                  for ref, none, count in out]
        result = {}
        for name in {n for r in rolled for n in r}:
            if use_all:
                miss = 1.0
                for r in rolled:
                    miss *= 1 - r.get(name, 0)
                result[name] = 1 - miss
            else:
                result[name] = sum(r.get(name, 0) for r in rolled) / len(rolled)
        chances[fid] = result
    return chances[fid]


for fid, v in shops.items():
    miss = {name: 1.0 for name in v["items"]}
    for tag, val in e.subs(*containers[chest_base[v["chest"]]]):
        if tag == b"CNTO":
            count = max(1, struct.unpack_from("<I", val, 4)[0])
            for name, p in chance(u32(val)).items():
                if name in miss:
                    miss[name] *= (1 - p) ** count
    v["odds"] = {name: round((1 - m) * 100) for name, m in miss.items()}
print("placed vendors with stock:", len(shops))

# ---------- walkable floors around The Whitespring ----------
interiors = {fid for fid, c in cells.items() if c["edid"] in ("WhitespringRefuge01", "WhitespringMall01")}
# where fast travel actually drops you: the map marker's linked reference
start = None
pos0, size0 = e.top[b"WRLD"]
links = {}
for kind, pos, size, flags, fid, stack in e.walk(pos0 + 24, pos0 + size0):
    if kind == b"REFR" and fid == 0x0009A453:
        start = next(struct.unpack_from("<3f", v) for tg, v in e.subs(pos, size, flags) if tg == b"DATA")
        break
assert start, "fast travel arrival point of " + START_MARKER + " not found"


def near_resort(p):
    return abs(p[0] - start[0]) < 9000 and abs(p[1] - start[1]) < 9000


tris = []  # (area, (a, b, c))
for top in (b"CELL", b"WRLD"):
    pos0, size0 = e.top[top]
    for kind, pos, size, flags, fid, stack in e.walk(pos0 + 24, pos0 + size0):
        if kind != b"NAVM":
            continue
        cell = next((u32(l) for g, l in reversed(stack) if g in (6, 8, 9)), None)
        world = worlds.get(next((u32(l) for g, l in stack if g == 1), None))
        if top == b"CELL" and cell not in interiors:
            continue
        if top == b"WRLD" and world != "APPALACHIA":
            continue
        area = cell if top == b"CELL" else "outside"
        for tag, val in e.subs(pos, size, flags):
            if tag != b"NVNM":
                continue
            nv = u32(val[16:])
            verts = [struct.unpack_from("<3f", val, 20 + i * 12) for i in range(nv)]
            if area == "outside" and not any(near_resort(p) for p in verts[:50]):
                continue
            off = 20 + nv * 12
            nt = u32(val[off:])
            for i in range(nt):
                idx = struct.unpack_from("<3H", val, off + 4 + i * 21)
                if max(idx) < nv:
                    tris.append((area, tuple(verts[j] for j in idx)))

centres = [tuple(sum(p[k] for p in t) / 3 for k in range(3)) for _, t in tris]
graph = defaultdict(list)
edges = defaultdict(list)
for i, (area, t) in enumerate(tris):
    keys = [(area,) + tuple(round(c / 4) for c in p) for p in t]
    for a, b in ((0, 1), (1, 2), (2, 0)):
        edges[frozenset((keys[a], keys[b]))].append((i, t[a], t[b]))
for shared in edges.values():
    for i, a, b in shared:
        for j, _, _ in shared:
            if i != j:
                mid = tuple((a[k] + b[k]) / 2 for k in range(3))
                graph[i].append((j, math.dist(centres[i], mid) + math.dist(mid, centres[j]), mid))

by_area = defaultdict(list)
for i, (area, _) in enumerate(tris):
    by_area[area].append(i)


def nearest(area, p):
    ids = by_area.get(area)
    if not ids:
        return None
    best = min(ids, key=lambda i: math.dist(centres[i], p))
    return best if math.dist(centres[best], p) < 900 else None



def area_of(rec):
    return rec["cell"] if rec["cell"] in interiors else ("outside" if rec["world"] == "APPALACHIA" else None)


for did, d in doors.items():
    other = doors.get(d["tel"][0])
    if not other:
        continue
    a_area, b_area = area_of(d), area_of(other)
    if a_area is None or b_area is None or (a_area == "outside" and not near_resort(d["pos"])):
        continue
    a, b = nearest(a_area, d["pos"]), nearest(b_area, d["tel"][1])
    if a is not None and b is not None:
        # a door costs a loading screen: count it as 15 m so the route does not hop in and out
        graph[a].append((b, 15 * UNITS_PER_METER, d["pos"]))

source = nearest("outside", start)
dist, prev = {source: 0.0}, {}
queue = [(0.0, source)]
while queue:
    d0, i = heapq.heappop(queue)
    if d0 > dist[i]:
        continue
    for j, cost, mid in graph[i]:
        if d0 + cost < dist.get(j, 1e18):
            dist[j] = d0 + cost
            prev[j] = (i, mid)
            heapq.heappush(queue, (d0 + cost, j))
print("floor triangles:", len(tris), "reachable from fast travel:", len(dist))


def route_to(area, p):
    """Legs [(area, [points])] from the fast travel point to p, or None."""
    ids = [i for i in by_area.get(area, []) if i in dist and math.dist(centres[i], p) < 500]
    if not ids:
        return None
    goal = min(ids, key=lambda i: math.dist(centres[i], p))
    chain = [(tris[goal][0], p)]
    i = goal
    while i in prev:
        j, mid = prev[i]
        if tris[j][0] != tris[i][0]:
            chain.append((tris[i][0], centres[i]))
            chain.append((tris[j][0], mid))
        else:
            chain.append((tris[i][0], mid))
        i = j
    chain.append(("outside", start))
    chain.reverse()
    legs = []
    for area_, point in chain:
        if not legs or legs[-1][0] != area_:
            legs.append((area_, []))
        legs[-1][1].append(point)
    return legs


# ---------- directions ----------
def simplify(points, tolerance):
    if len(points) < 3:
        return points
    (ax, ay), (bx, by) = points[0][:2], points[-1][:2]
    length = math.hypot(bx - ax, by - ay) or 1
    far, index = max((abs((bx - ax) * (ay - p[1]) - (ax - p[0]) * (by - ay)) / length, i)
                     for i, p in enumerate(points[1:-1], 1))
    if far <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[:index + 1], tolerance)[:-1] + simplify(points[index:], tolerance)


def directions(points):
    path = simplify(points, 170)
    steps, heading, walked, climbed, angle = [], None, 0.0, 0.0, 0.0
    turn_text = "Loop"
    for a, b in zip(path, path[1:]):
        vector = (b[0] - a[0], b[1] - a[1])
        length = math.hypot(*vector)
        if length < 60:
            continue
        if heading is not None:
            angle = math.degrees(math.atan2(heading[0] * vector[1] - heading[1] * vector[0],
                                            heading[0] * vector[0] + heading[1] * vector[1]))
            if abs(angle) > 40:
                steps.append((turn_text, walked, climbed))
                walked = climbed = 0.0
                side = "links" if angle > 0 else "rechts"
                turn_text = ("Keer om naar " if abs(angle) > 135 else "Ga ") + side
        # compare with the direction this step started in, so gentle bends still add up to a turn
        if heading is None or abs(angle) > 40:
            heading = vector
        walked += length
        climbed += b[2] - a[2]
    steps.append((turn_text, walked, climbed))
    out = []
    for text, walked, climbed in steps:
        line = f"{text}, ongeveer {max(1, round(walked / UNITS_PER_METER))} m"
        if climbed > 90:
            line += " (trap/helling omhoog)"
        elif climbed < -90:
            line += " (trap/helling omlaag)"
        out.append(line)
    return out


# ---------- pictures ----------
def font(size):
    return ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", size)


def label(draw, xy, text, colour, size, canvas):
    f = font(size)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=f)
    w, h = right - left, bottom - top
    x = min(max(xy[0] + 26, 12), canvas - w - 24)
    y = min(max(xy[1] - h - 34, 12), canvas - h - 24)
    draw.rounded_rectangle((x - 10, y - 8, x + w + 10, y + h + 14), 10, fill=(8, 16, 11), outline=colour, width=3)
    draw.text((x - left, y - top + 2), text, font=f, fill=colour)


def draw_leg(area, points, start_label, end_label):
    size = 1400
    first = simplify(points, 170)
    # turn the plan so that you start by walking up the screen (snapped to quarter turns)
    far = next((p for p in first[1:] if math.dist(p[:2], first[0][:2]) > 250), first[-1])
    angle = math.atan2(far[1] - first[0][1], far[0] - first[0][0])
    quarter = round((math.pi / 2 - angle) / (math.pi / 2)) % 4
    cos, sin = [(1, 0), (0, 1), (-1, 0), (0, -1)][quarter]

    def turn(p):
        return (p[0] * cos - p[1] * sin, p[0] * sin + p[1] * cos)

    route = [turn(p) for p in simplify(points, 45)]
    xs, ys = [p[0] for p in route], [p[1] for p in route]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1400) * 1.35
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    scale = size / span

    def screen(p):
        return ((p[0] - cx) * scale + size / 2, size / 2 - (p[1] - cy) * scale)

    image = Image.new("RGB", (size, size), (16, 24, 19))
    draw = ImageDraw.Draw(image)
    low, high = min(p[2] for p in points) - 200, max(p[2] for p in points) + 200
    floor = [(centres[i][2], tris[i][1]) for i in by_area[area] if low <= centres[i][2] <= high]
    for height, t in sorted(floor, key=lambda x: x[0]):
        shade = 0 if high - low < 1 else (height - low) / (high - low)
        colour = (int(48 + 40 * shade), int(70 + 46 * shade), int(58 + 38 * shade))
        draw.polygon([screen(turn(p)) for p in t], fill=colour, outline=colour)
    line = [screen(p) for p in route]
    draw.line(line, fill=(10, 18, 12), width=22, joint="curve")
    draw.line(line, fill=(255, 217, 139), width=11, joint="curve")
    walked = 0
    for a, b in zip(line, line[1:]):  # arrowheads along the way
        length = math.dist(a, b)
        walked += length
        if walked > 150 and length > 1:
            walked = 0
            ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            draw.polygon([(b[0] + ux * 20, b[1] + uy * 20), (b[0] - uy * 18 - ux * 12, b[1] + ux * 18 - uy * 12),
                          (b[0] + uy * 18 - ux * 12, b[1] - ux * 18 - uy * 12)], fill=(255, 244, 214))
    for point, colour, text in ((line[0], (155, 216, 255), start_label), (line[-1], (255, 126, 96), end_label)):
        draw.ellipse((point[0] - 20, point[1] - 20, point[0] + 20, point[1] + 20), fill=colour,
                     outline=(8, 16, 11), width=5)
        label(draw, point, text, colour, 38, size)
    return image.resize((900, 900), Image.LANCZOS)


guide = json.loads((HERE / "guide-expansion-data.json").read_text(encoding="utf-8-sig"))
background = Image.open(HERE / "guide-background.jpg").convert("RGB")
pairs = [(xyz, (l["X"], l["Y"])) for name, xyz in markers for l in guide["Landmarks"] if l["Name"] == name]


def fit(axis_world, axis_map):
    xs = [p[0][axis_world] for p in pairs]
    ys = [p[1][axis_map] for p in pairs]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return slope, my - slope * mx


fx, fy = fit(0, 0), fit(1, 1)
errors = sorted(math.hypot(fx[0] * w[0] + fx[1] - m[0], fy[0] * w[1] + fy[1] - m[1]) for w, m in pairs)
print("map fit pairs", len(pairs), "median error px", round(errors[len(errors) // 2], 1))


def draw_map(world_pos, text):
    px = (fx[0] * world_pos[0] + fx[1]) / 4096 * background.width
    py = (fy[0] * world_pos[1] + fy[1]) / 4096 * background.height
    half = 110
    left = min(max(px - half, 0), background.width - 2 * half)
    top = min(max(py - half, 0), background.height - 2 * half)
    image = background.crop((int(left), int(top), int(left) + 2 * half, int(top) + 2 * half)).resize((900, 900), Image.LANCZOS)
    draw = ImageDraw.Draw(image)
    x, y = (px - int(left)) * 900 / (2 * half), (py - int(top)) * 900 / (2 * half)
    draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=(255, 126, 96), outline=(8, 16, 11), width=5)
    label(draw, (x, y), text, (255, 217, 139), 30, 900)
    return image.resize((700, 700), Image.LANCZOS)


# ---------- assemble ----------
output = []
zipped = zipfile.ZipFile(HERE / "shops.zip", "w", zipfile.ZIP_DEFLATED)


def save(name, image):
    buffer = io.BytesIO()
    image.convert("RGB").quantize(colors=128).save(buffer, "PNG", optimize=True)
    zipped.writestr(name, buffer.getvalue())
    return name


def nearest_marker(p):
    return min(markers, key=lambda m: math.dist(m[1][:2], p[:2]))[0]


for fid, v in sorted(shops.items(), key=lambda kv: kv[1]["name"]):
    where = placed[fid]
    cell = cells.get(where["cell"], {})
    area = area_of(where)
    entry = {"Name": v["name"], "Items": v["items"], "Odds": v["odds"], "Pages": [], "Meters": 0, "Whitespring": False}
    legs = route_to(area, where["pos"]) if area is not None and (area != "outside" or near_resort(where["pos"])) else None
    if legs:
        entry["Whitespring"] = True
        entry["Place"] = cells[area]["name"] if area != "outside" else "Buiten bij The Whitespring Resort"
        entry["Meters"] = round(sum(math.dist(a, b) for _, pts in legs for a, b in zip(pts, pts[1:])) / UNITS_PER_METER)
        for number, (leg_area, points) in enumerate(legs):
            if len(points) < 2:
                continue
            last = number == len(legs) - 1
            place = "Buiten" if leg_area == "outside" else cells[leg_area]["name"]
            begin = "Fast travel" if number == 0 else "Je komt hier binnen"
            end = v["name"] if last else "Ga door deze deur"
            lines = directions(points)
            if number == 0:
                lines.insert(0, "Fast travel naar The Whitespring Resort. De plattegrond is zo gedraaid dat je eerst naar boven loopt.")
            else:
                lines.insert(0, "Kijk bij het binnenkomen vooruit, weg van de deur: dat is boven op de plattegrond.")
            lines.append(f"{v['name']} staat hier." if last else "Open de deur aan het einde van de route.")
            entry["Pages"].append({"Title": f"Stap {len(entry['Pages']) + 1}: {place}",
                                   "Image": save(f"{fid:08X}-{number}.png", draw_leg(leg_area, points, begin, end)),
                                   "Text": lines})
    elif where["world"] == "APPALACHIA":
        spot = nearest_marker(where["pos"])
        entry["Place"] = "Bij " + spot
        entry["Pages"].append({"Title": "Kaart", "Image": save(f"{fid:08X}-map.png", draw_map(where["pos"], v["name"])),
                               "Text": [f"Fast travel naar {spot} of de dichtstbijzijnde ontdekte plek en zoek de rode stip."]})
    else:
        inside = cell.get("name") or cell.get("edid") or where["world"] or "onbekende plek"
        entry["Place"] = "Binnen: " + inside
        entrance = next((doors[d["tel"][0]] for d in doors.values()
                         if d["cell"] == where["cell"] and d["tel"][0] in doors
                         and doors[d["tel"][0]]["world"] == "APPALACHIA"), None)
        page = {"Title": "Kaart", "Image": "", "Text": [f"Deze verkoper staat binnen in {inside}."]}
        if entrance:
            page["Image"] = save(f"{fid:08X}-map.png", draw_map(entrance["pos"], "Ingang " + inside))
        entry["Pages"].append(page)
    output.append(entry)

zipped.writestr("shops.json", json.dumps(output))
zipped.close()
print("vendors written:", len(output), "with indoor routes:", sum(x["Whitespring"] for x in output))
for x in output:
    if x["Name"] in ("Bubbles", "Doc Stanley", "Responders Vendor"):
        print("\n", x["Name"], x["Place"], x["Meters"], "m")
        for page in x["Pages"]:
            print("  ", page["Title"], page["Image"])
            for text in page["Text"]:
                print("     -", text)
print("zip MB", round((HERE / "shops.zip").stat().st_size / 1e6, 2))
