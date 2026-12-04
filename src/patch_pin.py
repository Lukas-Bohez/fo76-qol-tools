"""Let the in-game map place the waypoint the Appalachia Guide asks for.

Adds a few members to the MapMenu script of the map mod: while the map is open it reads
Data\\AppalachiaGuidePin.xml and, if that is new and recent, puts your waypoint there.

  python patch_pin.py [--source MapMenu.as] [--archive mod.ba2]            dry run
  python patch_pin.py ... --install                                       write, with backup

--source is the compile input matching the MapMenu.swf inside the archive. Close the game first.
"""
import difflib, os, shutil, struct, subprocess, sys, zlib
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
WORK = HERE / "pin-build"
GAME = Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76"))
JAVA = os.environ.get("JAVA") or shutil.which("java") or "java"
JAR = os.environ.get("FFDEC_JAR", "ffdec-cli.jar")
FFDEC = [JAVA, "-Xmx2g", "-jar", JAR]
HEADER, RECORD = struct.Struct("<4sI4sIQ"), struct.Struct("<I4sIIQIII")


def option(name, default):
    return Path(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


SOURCE = option("--source", HERE / "MapMenu.as")
ARCHIVE = option("--archive", GAME / "Data" / "AppalachiaChallengeWaypoints.ba2")

IMPORTS = "   import flash.utils.setInterval;\n"
MEMBERS = '''      private var appalachiaPinTimer:uint = 0;

      private static var appalachiaPinDone:String = "";

'''
START = "         if(this.appalachiaPinTimer == 0) this.appalachiaPinTimer = setInterval(this.appalachiaPinPoll,750);\n"
METHODS = r'''      private function appalachiaPinPoll() : void
      {
         if(!this.appalachiaMapReady()) return;
         var loader:URLLoader = new URLLoader();
         loader.addEventListener(Event.COMPLETE,this.appalachiaPinLoaded);
         loader.addEventListener(IOErrorEvent.IO_ERROR,this.appalachiaPinMissing);
         try
         {
            loader.load(new URLRequest("..\\AppalachiaGuidePin.xml"));
         }
         catch(problem:Error)
         {
         }
      }

      private function appalachiaPinMissing(event:Event) : void
      {
      }

      private function appalachiaPinLoaded(event:Event) : void
      {
         try
         {
            var pin:XML = new XML(URLLoader(event.target).data);
            var stamp:String = String(pin.@t);
            if(stamp == "" || stamp == appalachiaPinDone || new Date().getTime() - Number(stamp) > 600000 || !this.appalachiaMapReady()) return;
            var point:Point = this.Map_mc.mapToNormalizedSpace(new Point(Number(pin.@x) * this.Map_mc.TextureHolder_mc.width / 4096,Number(pin.@y) * this.Map_mc.TextureHolder_mc.height / 4096));
            if(!(point.x >= 0 && point.x <= 1 && point.y >= 0 && point.y <= 1)) return;
            if(this.BGSCodeObj.canPlaceMarker != null && !this.BGSCodeObj.canPlaceMarker()) return;
            this.BGSCodeObj.MoveMarker(null,point.x,point.y);
            appalachiaPinDone = stamp;
            GlobalFunc.PlayMenuSound("UIMapWaypointPlace");
            this.appalachiaClearWaypoint();
            GlobalFunc.ShowHUDMessage("Waypoint uit je Guide: " + String(pin.@name));
         }
         catch(problem:Error)
         {
         }
      }

'''
# (text that must occur exactly once, our addition, whether it goes after)
INSERTS = [
    ("   import flash.utils.setTimeout;\n", IMPORTS, False),
    ("      private var appalachiaAutoPending:uint = 0;\n", MEMBERS, False),
    ('BSUIDataManager.Subscribe("ChallengeData",this.appalachiaOnChallengeList);\n', START, True),
    ("      private function appalachiaMapReady() : Boolean\n", METHODS, False),
]


def export(swf, folder):
    shutil.rmtree(folder, ignore_errors=True)
    subprocess.run(FFDEC + ["-selectclass", "MapMenu", "-export", "script", str(folder), str(swf)],
                   check=True, capture_output=True)
    return (folder / "scripts" / "MapMenu.as").read_text(encoding="utf-8-sig")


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


def payload(rec, source=None):
    raw = (source or blob)[rec[4]:rec[4] + (rec[5] or rec[6])]
    return zlib.decompress(raw) if rec[5] else raw


payloads = [payload(r) for r in records]
index = next(i for i, n in enumerate(names) if n.lower().replace(b"\\", b"/") == b"interface/mapmenu.swf")

WORK.mkdir(exist_ok=True)
installed, output, patched = WORK / "mapmenu.installed.swf", WORK / "mapmenu.pin.swf", WORK / "MapMenu.pin.as"
installed.write_bytes(payloads[index])
before = export(installed, WORK / "before")
if "appalachiaPinPoll" in before:
    sys.exit("Already patched.")

text = SOURCE.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
for anchor, addition, after in INSERTS:
    assert text.count(anchor) == 1, "unexpected MapMenu source near " + anchor.strip()
    text = text.replace(anchor, anchor + addition if after else addition + anchor)
patched.write_text(text, encoding="utf-8")
output.unlink(missing_ok=True)
run = subprocess.run(FFDEC + ["-replace", str(installed), str(output), "MapMenu", str(patched)],
                     capture_output=True, text=True, errors="ignore")
assert run.returncode == 0 and output.exists(), run.stdout + run.stderr

after = export(output, WORK / "after")
assert "appalachiaPinPoll" in after and "AppalachiaGuidePin.xml" in after
# nothing that was installed may change or disappear
changed = [l for l in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0)
           if l[:1] in "+-" and l[:3] not in ("+++", "---")]
removed = [l for l in changed if l.startswith("-") and l[1:].strip() not in ("", "{", "}")]
print(len(changed), "changed lines,", len(removed), "removed")
print("\n".join(l[:160] for l in changed))
assert not removed and len(changed) < 90, "unexpected differences, nothing installed"

if "--install" not in sys.argv:
    sys.exit("Dry run only. Add --install to write the archive.")
payloads[index] = output.read_bytes()
offset = HEADER.size + RECORD.size * count
table, data = bytearray(), bytearray()
for rec, content in zip(records, payloads):
    packed = zlib.compress(content, 7)
    rec[4], rec[5], rec[6] = offset + len(data), len(packed), len(content)
    table += RECORD.pack(*rec)
    data += packed
archive = HEADER.pack(magic, version, kind, count, offset + len(data)) + table + data
archive += b"".join(struct.pack("<H", len(n)) + n for n in names)
backup = ARCHIVE.with_name(ARCHIVE.name + ".before-pin-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".bak")
shutil.copy2(ARCHIVE, backup)
ARCHIVE.write_bytes(archive)
written = ARCHIVE.read_bytes()
check = [list(RECORD.unpack_from(written, HEADER.size + i * RECORD.size)) for i in range(count)]
assert [payload(r, written) for r in check] == payloads
print("Installed. Backup:", backup.name)
