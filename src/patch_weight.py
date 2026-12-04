"""Make Invent-O-Matic skip junk above a share of carry capacity (config: junkWeightLimit, junkExempt).

Only the bytecode of ItemWorker.transfer changes. Run with the game closed;
without --install it builds and checks but writes nothing to the game.
"""
import difflib, os, re, shutil, struct, subprocess, sys, zlib
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
WORK = HERE / "weight-build"
DATA = Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"
ARCHIVE = DATA / "InventOmaticStash-UO.ba2"
JAVA = os.environ.get("JAVA") or shutil.which("java") or "java"
FFDEC = [JAVA, "-Xmx2g", "-jar", os.environ.get("FFDEC_JAR", "ffdec-cli.jar")]
HEADER, RECORD = struct.Struct("<4sI4sIQ"), struct.Struct("<I4sIIQIII")
sys.path.insert(0, str(HERE))
from swf_bodyindex import bodies


def q(name):
    return f'QName(PackageNamespace(""),"{name}")'


SECURE = 'getlocal0\ngetproperty QName(PrivateNamespace("ItemWorker"),"secureTrade")\n' \
         f'getproperty {q("PlayerInventory_mc")}\n'
CONFIG = "getscopeobject 1\ngetslot 3\n"
STACK_WEIGHT = f'getscopeobject 1\ngetslot 5\ngetproperty {q("weight")}\ngetscopeobject 1\ngetslot 14\nmultiply\n'

# config.junkQueued = 0, once per transfer
RESET = CONFIG + f'pushbyte 0\nsetproperty {q("junkQueued")}\n'
# after amount = getAmount(...): when taking junk would pass the limit, amount = 0
CHECK = (
    "getscopeobject 1\ngetslot 2\niffalse junkdone\n"                    # only out of containers
    + CONFIG + f'getproperty {q("junkWeightLimit")}\niffalse junkdone\n'  # feature off
    + CONFIG + f'getproperty {q("junkExempt")}\n'
    + f'getscopeobject 1\ngetslot 5\ngetproperty {q("text")}\n'
    + f'callproperty {q("indexOf")}, 1\npushbyte 0\nifge junkdone\n'      # supplies are always taken
    + SECURE + f'getproperty {q("carryWeightCurrent")}\n'
    + CONFIG + f'getproperty {q("junkQueued")}\nadd\n' + STACK_WEIGHT + "add\n"
    + SECURE + f'getproperty {q("carryWeightMax")}\n'
    + CONFIG + f'getproperty {q("junkWeightLimit")}\nmultiply\n'
    + "ifnle junkover\n"
    + CONFIG + CONFIG + f'getproperty {q("junkQueued")}\n' + STACK_WEIGHT + f'add\nsetproperty {q("junkQueued")}\n'
    + "jump junkdone\n"
    + "junkover:\ngetscopeobject 1\npushbyte 0\nsetslot 14\n"
    + "junkdone:\n"
)


def run(*args):
    result = subprocess.run(FFDEC + [str(a) for a in args], capture_output=True, text=True, errors="ignore")
    assert result.returncode == 0, result.stdout + result.stderr


def export(swf):
    target = WORK / "export"
    shutil.rmtree(target, ignore_errors=True)
    run("-selectclass", "ItemWorker", "-format", "script:pcode", "-export", "script", target, swf)
    return (target / "scripts" / "ItemWorker.pcode").read_text(encoding="utf-8-sig").splitlines()


def method_block(lines):
    start = next(i for i, line in enumerate(lines) if line.strip() == 'name "ItemWorker/private/transfer"') - 1
    assert lines[start].strip() == "method"
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "end ; method")
    return [line.strip() for line in lines[start:end + 1]]


def insert_after(block, anchor, text):
    hits = [i for i in range(len(block)) if block[i:i + len(anchor)] == anchor]
    assert len(hits) == 1, (anchor, hits)
    at = hits[0] + len(anchor)
    return block[:at] + text.strip().splitlines() + block[at:]


def normal(lines):
    """Labels are byte offsets, so they shift when code is inserted: compare without them."""
    return [re.sub(r"\b(ofs[0-9a-f]+|junkover|junkdone)\b", "L", line.strip()) for line in lines if line.strip()]


if any(line.startswith("Fallout76.exe") for line in subprocess.check_output(
        ["tasklist", "/NH", "/FI", "IMAGENAME eq Fallout76.exe"], text=True, errors="ignore").splitlines()):
    sys.exit("Close Fallout 76 first.")

blob = ARCHIVE.read_bytes()
magic, version, kind, count, names_at = HEADER.unpack_from(blob, 0)
assert (magic, version, kind) == (b"BTDX", 1, b"GNRL")
records = [list(RECORD.unpack_from(blob, HEADER.size + i * RECORD.size)) for i in range(count)]
names, pos = [], names_at
for _ in range(count):
    (length,) = struct.unpack_from("<H", blob, pos)
    names.append(blob[pos + 2:pos + 2 + length])
    pos += 2 + length


def payload(source, rec):
    raw = source[rec[4]:rec[4] + (rec[5] or rec[6])]
    return zlib.decompress(raw) if rec[5] else raw


payloads = [payload(blob, r) for r in records]
index = next(i for i, n in enumerate(names) if n.lower().replace(b"\\", b"/") == b"interface/inventomaticstash.swf")
WORK.mkdir(exist_ok=True)
installed = WORK / "installed.swf"
installed.write_bytes(payloads[index])
before = export(installed)
if any("junkWeightLimit" in line for line in before):
    sys.exit("Already patched.")

body = bodies(installed, "ItemWorker", "transfer")
assert len(body) == 1
block = method_block(before)
block = insert_after(block, ['callproperty QName(PrivateNamespace("ItemWorker"),"findMatches"), 3',
                             'coerce QName(PackageNamespace(""),"Array")', "setslot 7"], RESET)
block = insert_after(block, ['callproperty QName(PrivateNamespace("ItemWorker"),"getAmount"), 3',
                             "convert_i", "setslot 14"], CHECK)
source = WORK / "transfer.pcode"
source.write_text("\n".join(block) + "\n", encoding="utf-8")
patched = WORK / "patched.swf"
patched.unlink(missing_ok=True)
run("-replace", installed, patched, "ItemWorker", source, body[0][0])

after = export(patched)
diff = [l for l in difflib.unified_diff(normal(before), normal(after), lineterm="", n=0)
        if l[:1] in "+-" and l[:3] not in ("+++", "---")]
added = [l[1:] for l in diff if l.startswith("+")]
removed = [l[1:] for l in diff if l.startswith("-")]
expected = len((RESET + CHECK).strip().splitlines())
print(f"bytecode diff: {len(added)} lines added (expected about {expected}), removed: {removed}")
assert all(r.startswith("maxstack") for r in removed), "something else changed"
assert any("junkWeightLimit" in l for l in added) and len(added) <= expected + 3

if "--install" not in sys.argv:
    sys.exit("Dry run only. Add --install to write the archive.")
payloads[index] = patched.read_bytes()
offset = HEADER.size + RECORD.size * count
table, data = bytearray(), bytearray()
for rec, content in zip(records, payloads):
    packed = zlib.compress(content, 7)
    rec[4], rec[5], rec[6] = offset + len(data), len(packed), len(content)
    table += RECORD.pack(*rec)
    data += packed
archive = HEADER.pack(magic, version, kind, count, offset + len(data)) + table + data
archive += b"".join(struct.pack("<H", len(n)) + n for n in names)
backup = ARCHIVE.with_name(ARCHIVE.name + ".before-weight-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".bak")
shutil.copy2(ARCHIVE, backup)
ARCHIVE.write_bytes(archive)
blob = ARCHIVE.read_bytes()
check = [list(RECORD.unpack_from(blob, HEADER.size + i * RECORD.size)) for i in range(count)]
assert [payload(blob, r) for r in check] == payloads
print("Installed. Backup:", backup.name)
