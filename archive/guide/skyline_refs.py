import json
import struct
from pathlib import Path
from loot_names import DATA, localized, records

OUT = Path(__file__).parent

def subrecords(blob):
    pos = 0
    long_size = None
    while pos + 6 <= len(blob):
        tag, size = struct.unpack_from("<4sH", blob, pos)
        pos += 6
        if long_size is not None:
            size, long_size = long_size, None
        if tag == b"XXXX":
            long_size = struct.unpack_from("<I", blob, pos)[0]
        else:
            yield tag, blob[pos:pos+size]
        pos += size

def read_form_name(full, names):
    if len(full) == 4:
        return names.get(struct.unpack("<I", full)[0], "")
    return full.rstrip(b"\0").decode("utf-8", "replace")

if __name__ == "__main__":
    names = localized()
    p = DATA/"SeventySix.esm"
    items = {}
    refs = []
    markers = []
    with p.open("rb") as f:
        for kind, form, data in records(f, p.stat().st_size, {b"ACTI",b"MISC",b"CONT",b"STAT",b"REFR"}):
            if kind == b"REFR":
                subs = dict(subrecords(data))
                if b"NAME" in subs and len(subs.get(b"DATA",b"")) == 24:
                    base_id = struct.unpack("<I", subs[b"NAME"])[0]
                    pos = struct.unpack_from("<fff",subs[b"DATA"])
                    if b"XMRK" in subs:
                        title = read_form_name(subs.get(b"FULL",b""), names)
                        if title:
                            markers.append([form,title,*pos])
                    if base_id >= 0x750000:
                        refs.append((form,base_id,*pos))
                continue
            fields = dict(subrecords(data))
            edid = fields.get(b"EDID", b"").rstrip(b"\0").decode("ascii","replace")
            nam = read_form_name(fields.get(b"FULL", b""), names)
            combined = (nam+" "+edid).casefold()
            if "braininajar" in combined or "brain in a jar" in combined or "jarbrain" in combined:
                items[form] = [kind.decode(),edid,nam,
                               fields.get(b"MODL",b"").rstrip(b"\0").decode("ascii","replace")]
    out={ "base":items, "jars":[list(ref) for ref in refs if ref[1] in items], "markers":markers}
    (OUT/"skyline-refs.json").write_text(json.dumps(out,ensure_ascii=False),encoding="utf-8")
    print("Found",len(items),"brain bases,",len(out["jars"]),"references and",len(markers),"world map markers.")
    for form, item in items.items():
        print(f"{form:08X}",item,sum(ref[1]==form for ref in out["jars"]))
