"""Build challenges.json (challenge names, fixed insect spawn points) and minimap.jpg from the game files.

Rerun after a game patch:  python build_challenges.py   (then build.ps1)
"""
import io, json, math, re, struct, zlib
from collections import defaultdict
from pathlib import Path

from PIL import Image

from esm import *

HERE = Path(__file__).parent
UNITS_PER_METER = 70.0
NEAR = 150 * UNITS_PER_METER
SPECIES = [  # (guide target id, title, matches the NPC editor id)
    ("bloodbugs", "Bloodbugs", r"bloodbug"),
    ("radroaches", "Radroaches", r"radroach"),
    ("ticks", "Ticks", r"(lvl|enc|_)tick(?!et)"),
    ("bloatflies", "Bloatflies", r"bloatfly"),
    ("stingwings", "Stingwings", r"stingwing"),
    ("ants", "Rad ants", r"radant|fireant"),
    ("cavecrickets", "Cave crickets", r"cavecricket"),
]

e = Esm()
s = strings()


def fields(pos, size, flags):
    edid = full = ""
    for tag, val in e.subs(pos, size, flags):
        if tag == b"EDID":
            edid = z(val)
        elif tag == b"FULL" and len(val) == 4:
            full = s.get(u32(val), "")
    return edid, full


# ---------- challenges the player can follow (CNAM 0 = daily, 1 = weekly, TNAM = how many) ----------
challenges = {}
for _, p, sz, f, fid, _ in e.group(b"CHAL"):
    edid, full = fields(p, sz, f)
    if not full or "<" in full or re.match(r"(?i)(cut|zzz|del|test|post|debug)_?", edid):
        continue
    numbers = {tag: u32(val) for tag, val in e.subs(p, sz, f) if tag in (b"CNAM", b"TNAM")}
    kind = {0: "Daily", 1: "Weekly"}.get(numbers.get(b"CNAM"), "Overig")
    challenges.setdefault((full.strip(), kind), numbers.get(b"TNAM", 0))

# ---------- where the game places insects ----------
wanted = {}
for _, p, sz, f, fid, _ in e.group(b"NPC_"):
    edid = fields(p, sz, f)[0].lower()
    if "corpse" in edid or "dead" in edid or edid.startswith("zzz"):
        continue
    for key, _, pattern in SPECIES:
        if re.search(pattern, edid):
            wanted[fid] = key

markers, placed, worlds = [], [], {}
start, size = e.top[b"WRLD"]
for kind, pos, length, flags, fid, stack in e.walk(start + 24, start + size):
    if kind == b"WRLD":
        worlds[fid] = fields(pos, length, flags)[0]
        continue
    if kind not in (b"REFR", b"ACHR"):
        continue
    raw = e.m[pos + 24:pos + 24 + length]
    if flags & 0x40000:
        raw = zlib.decompress(raw[4:])
    if kind == b"REFR" and b"XMRK" not in raw:
        continue
    if worlds.get(next((u32(l) for g, l in stack if g == 1), None)) != "APPALACHIA":
        continue
    xyz, full, base = None, "", None
    for tag, val in e.subs(pos, length, flags):
        if tag == b"DATA" and len(val) >= 12:
            xyz = struct.unpack_from("<3f", val)
        elif tag == b"FULL" and len(val) == 4:
            full = s.get(u32(val), "")
        elif tag == b"NAME":
            base = u32(val)
    if xyz is None:
        continue
    if kind == b"REFR" and full:
        markers.append((full, xyz))
    elif kind == b"ACHR" and base in wanted and not flags & 0x820:
        placed.append((wanted[base], xyz))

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

spawns = []
for key, title, _ in SPECIES:
    near = defaultdict(int)
    for species, xyz in placed:
        if species != key:
            continue
        name, at = min(markers, key=lambda m: math.dist(m[1][:2], xyz[:2]))
        if math.dist(at[:2], xyz[:2]) <= NEAR:
            near[(name, at)] += 1
    stops = [{"Name": name, "X": round(ax * at[0] + bx), "Y": round(ay * at[1] + by),
              "Label": "Vast spawnpunt: " + name, "Count": count,
              "Detail": "Het spel plaatst hier " + title.lower() + " in de buurt van de marker. Niet elke server heeft ze; "
                        "zijn ze er niet, meld dat met 'Onduidelijk'."}
             for (name, at), count in sorted(near.items(), key=lambda kv: (-kv[1], kv[0][0]))[:12]]
    if stops:
        spawns.append({"Id": key, "Name": title, "Stops": stops})

(HERE / "challenges.json").write_text(json.dumps(
    {"Challenges": [{"Name": n, "Kind": k, "Count": c} for (n, k), c in sorted(challenges.items())], "Spawns": spawns, "MetersPerUnit": round(1 / (abs(ax) * UNITS_PER_METER), 4)}),
    encoding="utf-8")


# ---------- minimap: the clean world map, same framing as the guide coordinates ----------
def world_map():
    path = Path(DATA) / "ClearWorldMaps.ba2"
    with open(path, "rb") as f:
        _, _, kind, count, _ = struct.unpack("<4sI4sIQ", f.read(24))
        assert kind == b"DX10"
        for _ in range(count):
            head = struct.unpack("<I4sIBBHHHBBH", f.read(24))
            chunks = [struct.unpack("<QIIHHI", f.read(24)) for _ in range(head[4])]
            if (head[6], head[7], head[9]) == (8192, 8192, 71):
                offset, packed, unpacked = chunks[0][:3]
                f.seek(offset)
                data = f.read(packed or unpacked)
                data = (zlib.decompress(data) if packed else data)[:2048 * 2048 * 8]
                header = struct.pack("<4sIIIIIII44x", b"DDS ", 124, 0x1007, 8192, 8192, len(data), 0, 1)
                header += struct.pack("<II4sIIIII", 32, 4, b"DXT1", 0, 0, 0, 0, 0) + struct.pack("<IIIII", 0x1000, 0, 0, 0, 0)
                return Image.open(io.BytesIO(header + data)).convert("RGB")
    raise SystemExit("No 8192 px map in " + path.name)


world_map().resize((4096, 4096), Image.LANCZOS).save(HERE / "minimap.jpg", quality=82)
print({k: sum(1 for _, kind in challenges if kind == k) for k in ("Daily", "Weekly", "Overig")}, "challenges;", {s_["Name"]: len(s_["Stops"]) for s_ in spawns},
      "| meters per map unit", round(1 / (abs(ax) * UNITS_PER_METER), 3), "| landmarks matched", len(pairs))
