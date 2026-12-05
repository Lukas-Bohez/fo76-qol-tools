"""Compare the built overlay with the original texture archive records."""

import collections
import json
import struct
import zlib

from contrast_archive import FORMATS, digest, read_archive, texture_sources
from contrast_config import REPORT, TARGET, WORK


def read_chunk(file, entry):
    offset, packed, size, *_ = entry
    file.seek(offset)
    payload = file.read(packed or size)
    data = zlib.decompress(payload) if packed else payload
    if len(data) != size:
        raise ValueError(f"Incorrect texture chunk length at {offset}")
    return data


def verify():
    overlay = WORK / TARGET
    audit = json.loads(REPORT.read_text(encoding="utf-8"))
    names = read_archive(overlay)
    if names != set(audit["assets"]) or digest(overlay) != audit["archive"]["sha256"]:
        raise ValueError("The archive does not match the build audit")

    originals = texture_sources()
    groups = collections.defaultdict(set)
    for name in names:
        groups[originals[name]].add(name)

    replacements = read_archive(overlay, names)
    with overlay.open("rb") as result:
        for location, group in groups.items():
            previous = read_archive(location, group)
            with location.open("rb") as source:
                for name in group:
                    old_record, old_chunks = previous[name]
                    new_record, new_chunks = replacements[name]
                    if old_record != new_record or [c[2:] for c in old_chunks] != [
                        c[2:] for c in new_chunks
                    ]:
                        raise ValueError(f"Texture metadata changed for {name}")

                    stride = FORMATS[old_record[9]]
                    for before, after in zip(old_chunks, new_chunks):
                        old, new = read_chunk(source, before), read_chunk(result, after)
                        # Sample blocks at both ends of each chunk. The processor
                        # additionally checks BC1 transparency on every block.
                        for offset in (0, len(old) - stride):
                            old_block = old[offset : offset + stride]
                            new_block = new[offset : offset + stride]
                            if old_block[-4:] != new_block[-4:]:
                                raise ValueError(f"Color indices changed for {name}")
                            if stride == 8:
                                old_a, old_b = struct.unpack_from("<HH", old_block)
                                new_a, new_b = struct.unpack_from("<HH", new_block)
                                alpha_changed = (old_a > old_b) != (new_a > new_b)
                            else:
                                alpha_changed = old_block[:8] != new_block[:8]
                            if alpha_changed:
                                raise ValueError(f"Transparency changed for {name}")

    types = collections.Counter(entry["type"] for entry in audit["assets"].values())
    print(f"Verified {len(names)} textures ({types['enemy']} enemy, {types['mission']} mission).")
    print(f"SHA-256: {audit['archive']['sha256']}")


if __name__ == "__main__":
    verify()
