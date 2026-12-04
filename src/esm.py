"""Minimal read-only reader for SeventySix.esm and Localization.ba2."""
import mmap, os, struct, zlib

GAME = os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")
DATA = os.path.join(GAME, "Data")


def ba2_file(archive, wanted):
    with open(archive, "rb") as f:
        magic, ver, kind, count, names_at = struct.unpack("<4sI4sIQ", f.read(24))
        assert magic == b"BTDX" and kind == b"GNRL"
        records = [struct.unpack("<I4sIIQIII", f.read(36)) for _ in range(count)]
        f.seek(names_at)
        for rec in records:
            (length,) = struct.unpack("<H", f.read(2))
            name = f.read(length).decode("latin1").lower().replace("\\", "/")
            if name == wanted:
                back = f.tell()
                f.seek(rec[4])
                raw = f.read(rec[5] or rec[6])
                return zlib.decompress(raw) if rec[5] else raw
        raise KeyError(wanted)


def strings():
    blob = ba2_file(DATA + r"\SeventySix - Localization.ba2", "strings/seventysix_en.strings")
    count, _ = struct.unpack_from("<II", blob, 0)
    base = 8 + count * 8
    table = {}
    for i in range(count):
        sid, off = struct.unpack_from("<II", blob, 8 + i * 8)
        end = blob.index(b"\0", base + off)
        table[sid] = blob[base + off:end].decode("utf-8", "replace")
    return table


class Esm:
    def __init__(self):
        self.f = open(DATA + r"\SeventySix.esm", "rb")
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        self.size = len(self.m)
        self.top = {}
        pos = 24 + struct.unpack_from("<I", self.m, 4)[0]
        while pos < self.size:
            size = struct.unpack_from("<I", self.m, pos + 4)[0]
            self.top[bytes(self.m[pos + 8:pos + 12])] = (pos, size)
            pos += size

    def walk(self, start, end, stack=()):
        """Yield (type, offset, size, flags, formid, group_stack) for every record."""
        m = self.m
        pos = start
        while pos < end:
            kind = m[pos:pos + 4]
            size = struct.unpack_from("<I", m, pos + 4)[0]
            if kind == b"GRUP":
                label = m[pos + 8:pos + 12]
                gtype = struct.unpack_from("<I", m, pos + 12)[0]
                yield from self.walk(pos + 24, pos + size, stack + ((gtype, label),))
                pos += size
            else:
                flags, fid = struct.unpack_from("<II", m, pos + 8)
                yield kind, pos, size, flags, fid, stack
                pos += 24 + size

    def group(self, name):
        pos, size = self.top[name]
        return self.walk(pos + 24, pos + size)

    def subs(self, pos, size, flags):
        data = self.m[pos + 24:pos + 24 + size]
        if flags & 0x40000:
            data = zlib.decompress(data[4:])
        i, big = 0, None
        while i + 6 <= len(data):
            tag = data[i:i + 4]
            (length,) = struct.unpack_from("<H", data, i + 4)
            i += 6
            if tag == b"XXXX":
                big = struct.unpack_from("<I", data, i)[0]
                i += length
                continue
            if big is not None:
                length, big = big, None
            yield tag, data[i:i + length]
            i += length


def u32(b):
    return struct.unpack_from("<I", b, 0)[0]


def z(b):
    return b.split(b"\0")[0].decode("latin1")
