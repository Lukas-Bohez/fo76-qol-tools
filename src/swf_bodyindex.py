"""Print the method body index of <class>.<method> in a SWF. Usage: bodyindex.py file.swf Class method"""
import struct, sys, zlib, lzma


def bodies(path, cls, method):
    raw = open(path, "rb").read()
    if raw[:3] == b"CWS":
        raw = raw[:8] + zlib.decompress(raw[8:])
    assert raw[:3] in (b"CWS", b"FWS")
    nbits = raw[8] >> 3
    pos = 8 + (5 + nbits * 4 + 7) // 8 + 4
    found = []
    while pos < len(raw):
        head, = struct.unpack_from("<H", raw, pos)
        pos += 2
        code, length = head >> 6, head & 63
        if length == 63:
            length, = struct.unpack_from("<I", raw, pos)
            pos += 4
        if code in (72, 82):
            abc = raw[pos:pos + length]
            if code == 82:
                abc = abc[abc.index(b"\0", 4) + 1:]
            found += parse(abc, cls, method)
        pos += length
    return found


def parse(b, cls, method):
    i = 4

    def u8():
        nonlocal i
        i += 1
        return b[i - 1]

    def u30():
        value = shift = 0
        while True:
            byte = u8()
            value |= (byte & 127) << shift
            shift += 7
            if not byte & 128 or shift >= 35:
                return value

    for _ in range(2):
        for _ in range(max(u30() - 1, 0)):
            u30()
    n = max(u30() - 1, 0)
    i += 8 * n
    strings = [""]
    for _ in range(max(u30() - 1, 0)):
        length = u30()
        strings.append(b[i:i + length].decode("utf-8", "replace"))
        i += length
    for _ in range(max(u30() - 1, 0)):
        u8(), u30()
    for _ in range(max(u30() - 1, 0)):
        for _ in range(u30()):
            u30()
    names = [""]
    for _ in range(max(u30() - 1, 0)):
        kind = u8()
        if kind in (7, 13):
            u30()
            names.append(strings[u30()])
        elif kind in (15, 16):
            names.append(strings[u30()])
        elif kind in (17, 18):
            names.append("")
        elif kind in (9, 14):
            names.append(strings[u30()])
            u30()
        elif kind in (27, 28):
            u30()
            names.append("")
        elif kind == 29:
            u30()
            for _ in range(u30()):
                u30()
            names.append("")
        else:
            raise ValueError(f"multiname kind {kind}")
    for _ in range(u30()):
        params = u30()
        u30()
        for _ in range(params):
            u30()
        u30()
        flags = u8()
        if flags & 8:
            for _ in range(u30()):
                u30(), u8()
        if flags & 128:
            for _ in range(params):
                u30()
    for _ in range(u30()):
        u30()
        for _ in range(u30() * 2):
            u30()

    def traits():
        out = []
        for _ in range(u30()):
            name = names[u30()]
            kind = u8()
            if kind & 15 in (0, 6):
                u30(), u30()
                if u30():
                    u8()
            else:
                u30()
                target = u30()
                if kind & 15 in (1, 2, 3):
                    out.append((name, target))
            if kind & 64:
                for _ in range(u30()):
                    u30()
        return out

    count = u30()
    wanted = None
    for _ in range(count):
        name = names[u30()]
        u30()
        if u8() & 8:
            u30()
        for _ in range(u30()):
            u30()
        u30()
        for trait, index in traits():
            if name == cls and trait == method:
                wanted = index
    for _ in range(count):
        u30()
        traits()
    for _ in range(u30()):
        u30()
        traits()
    out = []
    for body in range(u30()):
        index = u30()
        for _ in range(4):
            u30()
        length = u30()
        i += length
        for _ in range(u30()):
            for _ in range(5):
                u30()
        traits()
        if index == wanted:
            out.append((body, length))
    return out


if __name__ == "__main__":
    print(bodies(*sys.argv[1:4]))
