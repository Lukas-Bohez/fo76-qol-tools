"""Read local Fallout 76 archives and write a verified texture overlay."""

import collections
import hashlib
import io
import struct
import subprocess
import zlib
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import esm

DATA = Path(esm.DATA)


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def texture_sources():
    paths = sorted(
        DATA.glob("SeventySix - *Textures*.ba2"),
        key=lambda path: ("Update" in path.name, path.name),
    )
    return {name: path for path in paths for name in read_archive(path)}


HEADER = struct.Struct("<4sI4sIQ")
ENTRY = struct.Struct("<I4sIBBHHHBBBB")
CHUNK = struct.Struct("<QIIHHI")
FORMATS = {71: 8, 72: 8, 74: 16, 75: 16, 77: 16, 78: 16}


def resources(name, includes):
    path = DATA / name
    with path.open("rb") as f:
        signature, version, kind, count, names_offset = struct.unpack("<4sI4sIQ", f.read(24))
        assert (signature, version, kind) == (b"BTDX", 1, b"GNRL"), (
            path.name,
            signature,
            version,
            kind,
        )
        f.seek(names_offset)
        names = [
            f.read(struct.unpack("<H", f.read(2))[0]).decode("ascii").lower().replace("\\", "/")
            for _ in range(count)
        ]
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
        if not (DATA / archive).is_file():
            continue
        for name, blob in resources(
            archive, lambda path: path.startswith("strings/") and "seventysix_en." in path
        ):
            count, size = struct.unpack_from("<II", blob)
            strings = memoryview(blob)[8 + 8 * count :]
            for key, offset in struct.iter_unpack("<II", memoryview(blob)[8 : 8 + 8 * count]):
                if name.endswith(".strings"):
                    item = (
                        bytes(strings[offset : offset + 160])
                        .split(b"\0", 1)[0]
                        .decode("utf-8", "replace")
                    )
                else:
                    n = struct.unpack_from("<I", strings, offset)[0]
                    item = (
                        bytes(strings[offset + 4 : offset + 4 + n])
                        .rstrip(b"\0")
                        .decode("utf-8", "replace")
                    )
                trans[key] = item
    assert trans
    return trans


def read_archive(path, keep=None):
    results = {}
    with path.open("rb") as f:
        signature, version, kind, count, names_at = struct.unpack("<4sI4sIQ", f.read(24))
        assert signature == b"BTDX"
        f.seek(names_at)
        names = [
            f.read(struct.unpack("<H", f.read(2))[0]).decode("ascii").lower().replace("\\", "/")
            for i in range(count)
        ]
        if keep is None:
            return set(names)
        assert keep <= set(names) and (version, kind) == (1, b"DX10")
        f.seek(24)
        for name in names:
            record = struct.unpack("<I4sIBBHHHBBBB", f.read(24))
            chunks = [struct.unpack("<QIIHHI", f.read(24)) for i in range(record[4])]
            if name in keep:
                results[name] = (record, chunks)
        return results


def readexact(pipe, size):
    output = bytearray()
    while len(output) < size:
        buf = pipe.read(size - len(output))
        if not buf:
            raise RuntimeError("Color processor stopped before returning a texture")
        output.extend(buf)
    return bytes(output)


def sample_image(w, h, fmt, payload):
    size = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * FORMATS[fmt]
    head = bytearray(128)
    struct.pack_into("<4s7I", head, 0, b"DDS ", 124, 0x81007, h, w, size, 0, 1)
    struct.pack_into(
        "<II4s",
        head,
        76,
        32,
        4,
        b"DXT1" if FORMATS[fmt] == 8 else b"DXT5" if fmt >= 77 else b"DXT3",
    )
    struct.pack_into("<I", head, 108, 0x1000)
    return Image.open(io.BytesIO(head + payload[:size])).convert("RGBA")


def pack(result, assets, excluded, processor):
    target = result.name
    records = []
    observed = collections.Counter()
    preview = Image.new("RGB", (760, 184 * 14), (28, 35, 34))
    draw = ImageDraw.Draw(preview)
    rawbytes = 0
    test_index = 0
    process = subprocess.Popen(
        [str(processor)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        reservation = HEADER.size + sum(
            ENTRY.size + CHUNK.size * len(record[1]) for _, _, record, _, _ in assets
        )
        with result.open("wb") as file:
            file.seek(reservation)
            for path, name, (record, chunks), palette, group in assets:
                entries = []
                with path.open("rb") as source:
                    for offset, length, size, first, last, sentinel in chunks:
                        source.seek(offset)
                        blob = source.read(length or size)
                        original = zlib.decompress(blob) if length else blob
                        assert len(original) == size
                        rawbytes += size
                        process.stdin.write(
                            struct.pack("<iii", size, record[9], palette) + original
                        )
                        process.stdin.flush()
                        changed = readexact(process.stdout, size)
                        if first == 0 and test_index < 14 and group not in observed:
                            before = sample_image(record[7], record[6], record[9], original)
                            after = sample_image(record[7], record[6], record[9], changed)
                            assert (
                                ImageChops.difference(
                                    before.getchannel("A"), after.getchannel("A")
                                ).getbbox()
                                is None
                            ), name
                            for column, image in enumerate((before, after)):
                                image.thumbnail((282, 157))
                                preview.paste(
                                    image, (column * 300 + 12, test_index * 184 + 9), image
                                )
                            draw.text((611, test_index * 184 + 66), group, fill="#f3efce")
                            test_index += 1
                        packed = zlib.compress(changed, 3)
                        entries.append((file.tell(), len(packed), size, first, last, sentinel))
                        file.write(packed)
                observed[group] += 1
                records.append((record, entries, name))
                if len(records) % 100 == 0:
                    print(target, len(records), "/", len(assets), flush=True)
            names_at = file.tell()
            for _, _, name in records:
                encoded = name.encode("ascii")
                file.write(struct.pack("<H", len(encoded)) + encoded)
            file.seek(0)
            file.write(HEADER.pack(b"BTDX", 1, b"DX10", len(records), names_at))
            for record, entries, _ in records:
                file.write(ENTRY.pack(*record))
                for entry in entries:
                    file.write(CHUNK.pack(*entry))
            assert file.tell() == reservation
    finally:
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("Texture conversion failed")
    names = {x[2] for x in records}
    meta = read_archive(result, names)
    assert not (set(meta) & excluded)
    with result.open("rb") as f:
        for record, chunks in meta.values():
            assert record[9] in FORMATS
            for offset, packed, raw, *_ in chunks:
                f.seek(offset)
                assert len(zlib.decompress(f.read(packed))) == raw
    if test_index:
        preview.crop((0, 0, 760, test_index * 184)).save(
            result.with_suffix(".preview.jpg"), quality=90
        )
    print(
        target,
        len(meta),
        "textures",
        len(observed),
        "groups",
        round(result.stat().st_size / 1048576, 1),
        "MiB",
        flush=True,
    )
    return {
        "textures": len(meta),
        "families": dict(observed),
        "uncompressed": rawbytes,
        "sha256": digest(result),
    }
