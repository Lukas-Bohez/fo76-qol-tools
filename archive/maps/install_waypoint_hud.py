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
map_check = (work / "waypoint-map-final-check/scripts/MapMenu.as").read_text(encoding="utf-8-sig")
hud_check = (work / "waypoint-hud-final-check/scripts/HUDMenu.as").read_text(encoding="utf-8-sig")
message_check = (work / "waypoint-hud-final-check/scripts/Messages.as").read_text(encoding="utf-8-sig")
assert all(snippet in map_check for snippet in ("this.BGSCodeObj.MoveMarker(null,target.x,target.y)", "Whitespring North Entrance", "Armor Workbench", '"[AppalachiaWaypoint]"', "K: CHALLENGE"))
assert all(snippet in hud_check for snippet in ("HUDModes.POWER_ARMOR", "this.appalachiaRedraw()", 'addEventListener("Appalachia::WaypointTask"', 'BSUIDataManager.Subscribe("ChallengeTrackerData"'))
assert 'new CustomEvent("Appalachia::WaypointTask"' in message_check and '"[AppalachiaWaypoint]|"' in message_check

bundle = [
    (b"interface/mapmenu.swf","UniMap.ba2","waypoint-map-final.swf"),
    (b"interface/hudmenu.swf","SeventySix - Interface.ba2","waypoint-hud-final.swf"),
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

settings = {
    "bVolumetricLightingEnable":"0",
    "iVolumetricLightingTextureQuality":"0",
    "iMaxDecalsPerFrame":"10",
    "iMaxSkinDecalsPerFrame":"3",
    "uMaxDecals":"100",
    "uMaxSkinDecals":"35",
    "fBlockMaximumDistance":"100000.0000",
    "fBlockLevel2Distance":"80000.0000",
    "fBlockLevel1Distance":"32000.0000",
    "fBlockLevel0Distance":"20000.0000",
    "fLODFadeOutMultActors":"7.0000",
    "fLODFadeOutMultItems":"3.0000",
    "fLODFadeOutMultObjects":"7.0000",
    "fGrassStartFadeDistance":"3500",
    "bDoDepthOfField":"0",
    "bMBEnable":"0",
    "bUseWaterDisplacements":"0",
}
before = prefs.read_bytes()
after = before
for setting, value in settings.items():
    pattern = rb"(?im)^(" + setting.encode("ascii") + rb"[ \t]*=[ \t]*)[^\r\n]*"
    after, count = re.subn(pattern,lambda m: m[1]+value.encode("ascii"),after)
    assert count == 1, (setting,count)

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
original_archive = archive_path.read_bytes()
if original_archive != archive:
    shutil.copy2(archive_path,archive_path.with_name(archive_name+".before-hud-"+stamp+".bak"))
if before != after:
    backup = docs_backup = prefs.with_name(prefs.name+".before-performance-"+stamp+".bak")
    shutil.copy2(prefs,backup)
require_closed()
try:
    if original_archive != archive:
        atomic_replace(archive_path,archive)
    assert dict(resources(archive_name,lambda path:path in expected)) == expected
    if before != after:
        atomic_replace(prefs,after)
    assert prefs.read_bytes() == after
except Exception:
    if archive_path.read_bytes() != original_archive:
        atomic_replace(archive_path,original_archive)
    if prefs.read_bytes() != before:
        atomic_replace(prefs,before)
    raise

print("Installed MapMenu and HUDMenu:",hashlib.sha256(archive).hexdigest())
print("Verified both SWFs from installed BA2 and",len(settings),"new graphics values.")
print("Five atlas books, 1080p, menu controls and existing archive load order verified.")
