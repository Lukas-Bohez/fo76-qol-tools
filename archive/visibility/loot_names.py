import os
from pathlib import Path
import struct
import zlib

DATA = Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"

def resources(name, includes):
    path = DATA / name
    with path.open("rb") as f:
        signature, version, kind, count, names_offset = struct.unpack("<4sI4sIQ", f.read(24))
        assert (signature, version, kind) == (b"BTDX", 1, b"GNRL"), (path.name, signature, version, kind)
        f.seek(names_offset)
        names = [f.read(struct.unpack("<H", f.read(2))[0]).decode("ascii").lower().replace("\\", "/") for _ in range(count)]
        for idx, item in enumerate(names):
            if not includes(item):
                continue
            f.seek(24 + idx * 36)
            _, _, _, _, offset, packed, size, _ = struct.unpack("<I4sIIQIII", f.read(36))
            f.seek(offset)
            blob = f.read(packed or size)
            blob = zlib.decompress(blob) if packed else blob
            assert len(blob) == size, (item, len(blob), size)
            yield item, blob

def localized():
    trans = {}
    for archive in ("SeventySix - Localization.ba2", "SeventySix - 00UpdateMain.ba2"):
        for name, blob in resources(archive, lambda path: path.startswith("strings/") and "seventysix_en." in path):
            count, size = struct.unpack_from("<II", blob)
            strings = memoryview(blob)[8 + 8 * count:]
            for key, offset in struct.iter_unpack("<II", memoryview(blob)[8:8 + 8 * count]):
                if name.endswith(".strings"):
                    item = bytes(strings[offset:offset+160]).split(b"\0", 1)[0].decode("utf-8", "replace")
                else:
                    n = struct.unpack_from("<I", strings, offset)[0]
                    item = bytes(strings[offset+4:offset+4+n]).rstrip(b"\0").decode("utf-8", "replace")
                trans[key] = item
    assert trans
    return trans

def records(f, end, keep):
    while f.tell() < end:
        start = f.tell()
        kind, size, flags, form, _, _ = struct.unpack("<4sIIIII", f.read(24))
        if kind == b"GRUP":
            yield from records(f, start + size, keep)
        elif kind in keep:
            blob = f.read(size)
            if flags & 0x40000:
                blob = zlib.decompress(blob[4:])
            yield kind, form, blob
        else:
            f.seek(size, 1)
    assert f.tell() == end, (f.tell(), end)

def item_names():
    trans = localized()
    p = DATA / "SeventySix.esm"
    with p.open("rb") as f:
        for kind, form, blob in records(f, p.stat().st_size, {b"AMMO", b"MISC", b"ALCH", b"WEAP"}):
            parts = {}
            n = None
            pos = 0
            while pos + 6 <= len(blob):
                part, size = struct.unpack_from("<4sH", blob, pos)
                pos += 6
                size = n if n is not None else size
                n = None
                if part == b"XXXX":
                    n = struct.unpack_from("<I", blob, pos)[0]
                elif part in (b"EDID", b"FULL"):
                    parts[part] = blob[pos:pos+size]
                pos += size
            full = parts.get(b"FULL", b"")
            name = trans.get(struct.unpack("<I", full)[0], "") if len(full) == 4 else ""
            if name:
                editor = parts.get(b"EDID", b"").rstrip(b"\0").decode("ascii", "replace")
                yield kind, form, editor, name

if __name__ == "__main__":
    for kind, form, editor, name in item_names():
        low = name.lower()
        if kind == b"AMMO" or (kind == b"MISC" and low in ("cap", "caps", "bottlecap", "bottle cap")) or (kind == b"ALCH" and ("stimpak" in low or "stim pack" in low)) or (kind == b"WEAP" and ("frag grenade" in low or "fragmentation grenade" in low)):
            print(kind.decode(), format(form, "08X"), editor, "|", name)
