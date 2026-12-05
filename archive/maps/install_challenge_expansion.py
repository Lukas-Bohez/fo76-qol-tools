import hashlib
import os
import re
import shutil
import struct
import subprocess
import zlib
from datetime import datetime
from pathlib import Path

from loot_names import DATA, resources

work = Path(__file__).parent
documents = Path.home() / "Documents" / "My Games" / "Fallout 76"
prefs = documents / "Fallout76Prefs.ini"
archive_name = "AppalachiaChallengeWaypoints.ba2"
archive_path = DATA / archive_name
header = struct.Struct("<4sI4sIQ")
record = struct.Struct("<I4sIIQIII")

def require_closed():
    processes = subprocess.check_output(["tasklist","/NH","/FI","IMAGENAME eq Fallout76.exe"])
    if processes.lstrip().startswith(b"Fallout76.exe"):
        raise SystemExit("Close Fallout 76 before changing its archives or display settings.")

def name_record(archive, wanted):
    with (DATA / archive).open("rb") as stream:
        signature, version, kind, count, table = header.unpack(stream.read(header.size))
        assert (signature,version,kind) == (b"BTDX",1,b"GNRL")
        stream.seek(table)
        for index in range(count):
            name = stream.read(struct.unpack("<H",stream.read(2))[0])
            if name.lower().replace(b"\\",b"/") == wanted:
                stream.seek(header.size + index*record.size)
                return name,record.unpack(stream.read(record.size))
    raise RuntimeError(f"Missing resource {wanted} in {archive}")

def atomic_replace(path, content):
    staged = path.with_name(path.name + ".waypoint-stage")
    staged.write_bytes(content)
    os.replace(staged,path)

require_closed()
active = re.search(rb"(?im)^sResourceArchive2List\s*=\s*([^\r\n]+)", (documents / "Fallout76Custom.ini").read_bytes())[1]
names = [name.strip().decode("ascii") for name in active.split(b",")]
assert names[names.index("UniMap.ba2")+1] == archive_name
assert all(book + ".ba2" in names for book in (
    "ClearWorldMaps","AppalachiaChallenges","AppalachiaQuests","AppalachiaEvents","AppalachiaWeapons"))
assert "HUDModLoader.ba2" not in names and "HUDChallenges.ba2" not in names
map_check = (work / "expansion-map-check/scripts/MapMenu.as").read_text(encoding="utf-8-sig")
hud_check = (work / "expansion-hud-check/scripts/HUDMenu.as").read_text(encoding="utf-8-sig")
message_check = (work / "expansion-hud-check/scripts/Messages.as").read_text(encoding="utf-8-sig")
assert all(snippet in map_check for snippet in ("this.BGSCodeObj.MoveMarker(null,choice.point.x,choice.point.y)", "appalachiaChallengeRows", "appalachiaLiveEvent", "appalachiaCameraGuide", '"[AppalachiaWaypoint]"', "SHIFT+K: CAMERA"))
assert all(snippet in hud_check for snippet in ("HUDModes.POWER_ARMOR", "this.appalachiaRedraw()", 'addEventListener("Appalachia::WaypointTask"', 'BSUIDataManager.Subscribe("ChallengeTrackerData"'))
assert 'new CustomEvent("Appalachia::WaypointTask"' in message_check and '"[AppalachiaWaypoint]|"' in message_check

bundle = [
    (b"interface/mapmenu.swf","UniMap.ba2","expansion-map.swf"),
    (b"interface/hudmenu.swf","SeventySix - Interface.ba2","expansion-hud.swf"),
]
offset = header.size + record.size * len(bundle)
records = bytearray()
blobs = bytearray()
file_names = bytearray()
expected = {}
for path, original, filename in bundle:
    payload = (work / filename).read_bytes()
    assert payload[:3] == b"CWS" and len(payload) > 1_000_000
    name, template = name_record(original,path)
    file_names.extend(struct.pack("<H",len(name)) + name)
    packed = zlib.compress(payload,7)
    a, extension, b, flags, _, _, _, sentinel = template
    records.extend(record.pack(a,extension,b,flags,offset+len(blobs),len(packed),len(payload),sentinel))
    blobs.extend(packed)
    expected[path.decode("ascii")] = payload
archive = header.pack(b"BTDX",1,b"GNRL",len(bundle),offset+len(blobs)) + records + blobs + file_names

from beaker_visibility import read_archive, BEAKERS, EGG, BENCH, TOOLS
visibility_name = 'AppalachiaVisibility.ba2'
visibility_path = DATA / visibility_name
new_visibility = (work / visibility_name).read_bytes()
expected_textures = BEAKERS | {EGG, BENCH, TOOLS}
assert read_archive(work / visibility_name) == expected_textures
assert visibility_name in names
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
originals = {archive_path:archive_path.read_bytes(), visibility_path:visibility_path.read_bytes()}
changes = {archive_path:archive, visibility_path:new_visibility}
for path,contents in originals.items():
    if contents != changes[path]:
        shutil.copy2(path,path.with_name(path.name+".before-expansion-"+stamp+".bak"))
require_closed()
try:
    for path,contents in changes.items():
        if contents != originals[path]:
            atomic_replace(path,contents)
    assert dict(resources(archive_name,lambda path:path in expected)) == expected
    assert read_archive(visibility_path) == expected_textures
    assert visibility_path.read_bytes() == new_visibility
except BaseException:
    for path,contents in originals.items():
        if path.read_bytes() != contents:
            atomic_replace(path,contents)
    raise
print('Verified installed Challenge and Camera HUD bundle',hashlib.sha256(archive).hexdigest())
print('Verified installed five glass textures and preserved eggs and bench textures.')
print('Verified all five existing map books; no game started or settings changed.')
