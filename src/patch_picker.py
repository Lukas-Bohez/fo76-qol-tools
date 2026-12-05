"""Make K on the in-game map open a list of your unfinished challenges to choose from.

Changes the MapMenu script of the challenge-waypoint map mod (apply patch_pin.py first):
  * K opens/closes the list instead of picking a challenge itself,
  * the list holds your unfinished daily, weekly and tracked challenges (A shows all),
  * choosing one places the waypoint; no waypoint is picked automatically any more.

  python patch_picker.py [--source MapMenu.as] [--archive mod.ba2]            dry run
  python patch_picker.py ... --install                                       write, with backup

--source is the compile input matching the MapMenu.swf inside the archive. Close the game first.
"""
import difflib, os, re, shutil, struct, subprocess, sys, zlib
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
WORK = HERE / "picker-build"
GAME = Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76"))
JAVA = os.environ.get("JAVA") or shutil.which("java") or "java"
JAR = os.environ.get("FFDEC_JAR", "ffdec-cli.jar")
FFDEC = [JAVA, "-Xmx2g", "-jar", JAR]
HEADER, RECORD = struct.Struct("<4sI4sIQ"), struct.Struct("<I4sIIQIII")


def option(name, default):
    return Path(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


SOURCE = option("--source", HERE / "MapMenu.as")
ARCHIVE = option("--archive", GAME / "Data" / "AppalachiaChallengeWaypoints.ba2")

MEMBERS = '''      private var appalachiaPicker:Sprite;

      private var appalachiaPickerMarker:Sprite;

      private var appalachiaPickerFooter:TextField;

      private var appalachiaPickerItems:Array;

      private var appalachiaPickerIndex:int = 0;

      private var appalachiaPickerTop:int = 0;

      private var appalachiaPickerAll:Boolean = false;

      private var appalachiaPickerHold:uint = 0;

'''

METHODS = r'''      private function appalachiaPickerToggle() : void
      {
         if(this.appalachiaPicker != null)
         {
            this.appalachiaPickerClose();
            return;
         }
         if(!this.appalachiaMapReady()) return;
         try
         {
            this.appalachiaPickerAll = false;
            if(!this.appalachiaPickerLoad())
            {
               this.appalachiaPickerAll = true;
               if(!this.appalachiaPickerLoad())
               {
                  GlobalFunc.ShowHUDMessage("No unfinished challenges are available yet. Open Challenges once, return to the map and press K.");
                  return;
               }
            }
            this.appalachiaPicker = new Sprite();
            this.appalachiaPicker.addEventListener(MouseEvent.MOUSE_WHEEL,this.appalachiaPickerWheel);
            this.addChild(this.appalachiaPicker);
            var corner:Point = this.globalToLocal(new Point(460,150));
            this.appalachiaPicker.x = corner.x;
            this.appalachiaPicker.y = corner.y;
            this.appalachiaAutoPlaced = true;
            this.Map_mc.disableInput = true;
            if(this.uiController == PlatformChangeEvent.PLATFORM_PC_KB_MOUSE)
            {
               this.BGSCodeObj.showCursor();
               this.SelectorCursor_mc.visible = false;
            }
            this.appalachiaPickerHold = setInterval(this.appalachiaPickerHoldMap,100);
            this.appalachiaPickerDraw();
            GlobalFunc.PlayMenuSound("UIMenuPopUpGeneric");
         }
         catch(problem:Error)
         {
            this.appalachiaPickerClose();
            GlobalFunc.ShowHUDMessage("The challenge list could not open: " + problem.message);
         }
      }

      private function appalachiaPickerLoad() : Boolean
      {
         this.appalachiaLoadRoutes();
         var start:Point = this.Map_mc.normalizedToMapSpace(new Point(this._MapDataObj.StartX,this._MapDataObj.StartY));
         var mapWidth:Number = this.Map_mc.TextureHolder_mc.width / 4096;
         var mapHeight:Number = this.Map_mc.TextureHolder_mc.height / 4096;
         var options:Array = [];
         for each(var row:Object in this.appalachiaChallengeRows())
         {
            if(!this.appalachiaPickerAll && row.categoryType > 1 && !row.tracked) continue;
            var option:Object = this.appalachiaCandidate(row,start,mapWidth,mapHeight);
            option.order = row.tracked ? 0 : 1 + row.categoryType;
            option.group = row.tracked ? "Tracked" : row.categoryName != "" ? row.categoryName : row.categoryType == 0 ? "Daily" : row.categoryType == 1 ? "Weekly" : "Other";
            option.position = options.length;
            options.push(option);
         }
         if(options.length == 0) return false;
         options.sortOn(["order","group","position"],[Array.NUMERIC,0,Array.NUMERIC]);
         var items:Array = [];
         var group:String = null;
         var chosen:int = -1;
         for each(var entry:Object in options)
         {
            if(entry.group != group)
            {
               group = entry.group;
               items.push({header:group});
            }
            if(this.appalachiaChoiceKey(entry.entry) == this.appalachiaLastChoice) chosen = items.length;
            items.push(entry);
         }
         this.appalachiaPickerItems = items;
         this.appalachiaPickerIndex = chosen >= 0 ? chosen : 1;
         this.appalachiaPickerTop = Math.max(0,Math.min(this.appalachiaPickerIndex - 7,items.length - 14));
         return true;
      }

      private function appalachiaPickerText(parent:Sprite, value:String, x:Number, y:Number, width:Number, height:Number, size:int, colour:uint, align:String = "left") : TextField
      {
         var format:TextFormat = new TextFormat("$MAIN_Font",size,colour);
         format.align = align;
         var field:TextField = new TextField();
         field.defaultTextFormat = format;
         field.x = x;
         field.y = y;
         field.width = width;
         field.height = height;
         field.selectable = false;
         field.mouseEnabled = false;
         field.multiline = height > 40;
         field.wordWrap = height > 40;
         TextFieldEx.setNoTranslate(field,true);
         field.text = value;
         parent.addChild(field);
         return field;
      }

      private function appalachiaPickerButton(label:String, x:Number, width:Number, action:Function) : void
      {
         var button:Sprite = new Sprite();
         button.x = x;
         button.y = 14;
         button.graphics.beginFill(0x2A3B30,1);
         button.graphics.drawRect(0,0,width,34);
         button.graphics.endFill();
         this.appalachiaPickerText(button,label,0,4,width,30,18,0xF6EFDC,"center");
         button.addEventListener(MouseEvent.CLICK,action);
         this.appalachiaPicker.addChild(button);
      }

      private function appalachiaPickerDraw() : void
      {
         var box:Sprite = this.appalachiaPicker;
         while(box.numChildren > 0) box.removeChildAt(0);
         box.graphics.clear();
         box.graphics.lineStyle(2,0xFFD98B,1);
         box.graphics.beginFill(0x101813,0.96);
         box.graphics.drawRect(0,0,1000,700);
         box.graphics.endFill();
         this.appalachiaPickerText(box,"Choose a challenge",20,14,420,40,28,0xFFD98B);
         this.appalachiaPickerButton(this.appalachiaPickerAll ? "A: daily + weekly" : "A: show all",590,230,this.appalachiaPickerSwitch);
         this.appalachiaPickerButton("K: close",840,140,this.appalachiaPickerCloseClick);
         this.appalachiaPickerMarker = new Sprite();
         this.appalachiaPickerMarker.mouseEnabled = false;
         this.appalachiaPickerMarker.graphics.beginFill(0x3E5A48,1);
         this.appalachiaPickerMarker.graphics.drawRect(0,0,980,34);
         this.appalachiaPickerMarker.graphics.endFill();
         this.appalachiaPickerMarker.x = 10;
         var rows:Array = [];
         var last:int = Math.min(this.appalachiaPickerItems.length,this.appalachiaPickerTop + 14);
         for(var i:int = this.appalachiaPickerTop; i < last; i++)
         {
            var item:Object = this.appalachiaPickerItems[i];
            var row:Sprite = new Sprite();
            row.name = "item" + i;
            row.x = 10;
            row.y = 62 + (i - this.appalachiaPickerTop) * 34;
            if(item.header != null)
            {
               this.appalachiaPickerText(row,String(item.header).toUpperCase(),6,6,960,28,17,0x9BD8FF);
            }
            else
            {
               row.graphics.beginFill(0x000000,0);
               row.graphics.drawRect(0,0,980,34);
               row.graphics.endFill();
               var progress:String = "  (" + Number(item.entry.progressValue) + "/" + Number(item.entry.progressTotal) + ")";
               this.appalachiaPickerText(row,String(item.entry.name) + progress,16,4,660,30,19,0xF6EFDC);
               this.appalachiaPickerText(row,item.point != null ? String(item.name) : "no map spot",684,5,286,30,17,item.point != null ? 0xFFD98B : 0x8C9A90,"right");
               row.addEventListener(MouseEvent.MOUSE_OVER,this.appalachiaPickerOver);
               row.addEventListener(MouseEvent.CLICK,this.appalachiaPickerClick);
            }
            rows.push(row);
         }
         box.addChild(this.appalachiaPickerMarker);
         for each(var added:Sprite in rows) box.addChild(added);
         this.appalachiaPickerText(box,this.appalachiaPickerItems.length > 14 ? "Scroll for more" : "",760,544,220,26,16,0x8C9A90,"right");
         this.appalachiaPickerText(box,"Click, or Up/Down and Enter, to set the waypoint.",20,544,700,26,16,0x8C9A90);
         this.appalachiaPickerFooter = this.appalachiaPickerText(box,"",20,576,960,116,18,0xF6EFDC);
         this.appalachiaPickerShowIndex();
      }

      private function appalachiaPickerShowIndex() : void
      {
         var item:Object = this.appalachiaPickerItems[this.appalachiaPickerIndex];
         if(item == null || item.header != null) return;
         this.appalachiaPickerMarker.y = 62 + (this.appalachiaPickerIndex - this.appalachiaPickerTop) * 34;
         this.appalachiaPickerFooter.text = String(item.entry.name) + "\n" + String(item.hint);
      }

      private function appalachiaPickerMove(step:int) : void
      {
         var next:int = this.appalachiaPickerIndex + step;
         while(next >= 0 && next < this.appalachiaPickerItems.length && this.appalachiaPickerItems[next].header != null) next += step;
         if(next < 0 || next >= this.appalachiaPickerItems.length) return;
         this.appalachiaPickerIndex = next;
         var top:int = this.appalachiaPickerTop;
         if(next - 1 < top) top = Math.max(0,next - 1);
         if(next >= top + 14) top = next - 13;
         if(top != this.appalachiaPickerTop)
         {
            this.appalachiaPickerTop = top;
            this.appalachiaPickerDraw();
         }
         else
         {
            this.appalachiaPickerShowIndex();
         }
      }

      private function appalachiaPickerOver(event:MouseEvent) : void
      {
         if(this.appalachiaPicker == null || !this.appalachiaPicker.visible) return;
         this.appalachiaPickerIndex = int(Sprite(event.currentTarget).name.substr(4));
         this.appalachiaPickerShowIndex();
      }

      private function appalachiaPickerClick(event:MouseEvent) : void
      {
         if(this.appalachiaPicker == null) return;
         this.appalachiaPickerIndex = int(Sprite(event.currentTarget).name.substr(4));
         this.appalachiaPickerShowIndex();
         this.appalachiaPickerChoose();
      }

      private function appalachiaPickerWheel(event:MouseEvent) : void
      {
         if(this.appalachiaPicker == null) return;
         var top:int = Math.max(0,Math.min(this.appalachiaPickerTop + (event.delta > 0 ? -3 : 3),this.appalachiaPickerItems.length - 14));
         if(top == this.appalachiaPickerTop) return;
         this.appalachiaPickerTop = top;
         this.appalachiaPickerIndex = this.appalachiaPickerItems[top].header != null ? top + 1 : top;
         this.appalachiaPickerDraw();
      }

      private function appalachiaPickerSwitch(event:Event = null) : void
      {
         if(this.appalachiaPicker == null) return;
         this.appalachiaPickerAll = !this.appalachiaPickerAll;
         if(!this.appalachiaPickerLoad())
         {
            this.appalachiaPickerAll = !this.appalachiaPickerAll;
            return;
         }
         this.appalachiaPickerDraw();
      }

      private function appalachiaPickerChoose() : void
      {
         if(this.appalachiaPicker == null || !this.appalachiaPicker.visible) return;
         var item:Object = this.appalachiaPickerItems[this.appalachiaPickerIndex];
         if(item == null || item.header != null) return;
         var placed:Boolean = false;
         if(item.point != null && (this.BGSCodeObj.canPlaceMarker == null || this.BGSCodeObj.canPlaceMarker()))
         {
            this.BGSCodeObj.MoveMarker(null,item.point.x,item.point.y);
            GlobalFunc.PlayMenuSound("UIMapWaypointPlace");
            placed = true;
         }
         this.appalachiaLastChoice = this.appalachiaChoiceKey(item.entry);
         this.appalachiaPublishWaypoint(item.entry,item.name,item.hint);
         if(placed)
         {
            // close a moment later, so the same click or key press cannot reach the map
            this.appalachiaPicker.visible = false;
            setTimeout(this.appalachiaPickerClose,400);
         }
         else
         {
            this.appalachiaPickerFooter.text = "No waypoint for this one. " + String(item.hint);
         }
      }

      private function appalachiaPickerKey(code:uint) : void
      {
         if(code == 38 || code == 87) this.appalachiaPickerMove(-1);
         else if(code == 40 || code == 83) this.appalachiaPickerMove(1);
         else if(code != this.uUniMapKeyCodeX)
         {
            this.uUniMapKeyCodeX = code;
            if(code == 13 || code == 69) this.appalachiaPickerChoose();
            else if(code == 65) this.appalachiaPickerSwitch();
            else if(code == 75) this.appalachiaPickerClose();
         }
      }

      private function appalachiaPickerHoldMap() : void
      {
         if(this.appalachiaPicker == null) return;
         this.Map_mc.disableInput = true;
         this.SelectorCursor_mc.visible = false;
      }

      private function appalachiaPickerCloseClick(event:Event) : void
      {
         if(this.appalachiaPicker == null) return;
         this.appalachiaPicker.visible = false;
         setTimeout(this.appalachiaPickerClose,400);
      }

      private function appalachiaPickerClose() : void
      {
         if(this.appalachiaPickerHold != 0)
         {
            clearInterval(this.appalachiaPickerHold);
            this.appalachiaPickerHold = 0;
         }
         if(this.appalachiaPicker == null) return;
         this.removeChild(this.appalachiaPicker);
         this.appalachiaPicker = null;
         this.Map_mc.disableInput = !this.mapBaseEnabled;
         if(this.uiController == PlatformChangeEvent.PLATFORM_PC_KB_MOUSE)
         {
            this.BGSCodeObj.hideCursor();
            this.SelectorCursor_mc.visible = this.mapBaseEnabled;
         }
         if(this.stage != null) this.stage.focus = this.Map_mc;
      }

'''

KEYS = '''         if(this.appalachiaPicker != null)
         {
            this.appalachiaPickerKey(param1.keyCode);
            return;
         }
'''
# while the list is open the map ignores every game command; Esc closes the list
EVENTS = '''         if(this.appalachiaPicker != null)
         {
            if(!param2 && (param1 == "Cancel" || param1 == "Start")) this.appalachiaPickerClose();
            return true;
         }
'''


def prepare(text):
    def swap(old, new):
        nonlocal text
        assert text.count(old) == 1, "unexpected MapMenu source near " + old.strip()[:80]
        text = text.replace(old, new)

    for after, line in (("   import flash.display.Shape;\n", "   import flash.display.Sprite;\n"),
                        ("   import flash.text.TextFormat;\n", "   import flash.text.TextField;\n"),
                        ("   import flash.utils.Timer;\n", "   import flash.utils.clearInterval;\n")):
        if line not in text:
            swap(after, after + line)
    swap("      private var appalachiaAutoPending:uint = 0;\n", MEMBERS + "      private var appalachiaAutoPending:uint = 0;\n")

    # the challenge spot table moves into its own method so the list can use it too
    routes = re.findall(r"^[ \t]*if\(this\.appalachiaRoutes == null\) this\.appalachiaRoutes = \[\[.*\n", text, re.M)
    assert len(routes) == 1, "challenge spot table not found"
    swap(routes[0], "            this.appalachiaLoadRoutes();\n")
    loader = "      private function appalachiaLoadRoutes() : void\n      {\n" + routes[0] + "      }\n\n"
    swap("      private function appalachiaMapReady() : Boolean\n",
         loader + METHODS + "      private function appalachiaMapReady() : Boolean\n")

    # no automatic choice when the map opens
    auto = re.search(r"(private function appalachiaAutoWaypoint\(\) : void\s*\{\s*this\.appalachiaAutoPending = 0;\n)"
                     r"\s*if\(!this\.appalachiaAutoPlaced\)\s*\{\s*this\.appalachiaChallengeWaypoint\(false\);\s*\}\n", text)
    assert auto, "automatic waypoint not found"
    text = text[:auto.start()] + auto.group(1) + text[auto.end():]

    swap("else this.appalachiaChallengeWaypoint(true);", "else this.appalachiaPickerToggle();")
    swap("         if(param1.keyCode == 75 && !param1.ctrlKey && !param1.altKey &&\n",
         KEYS + "         if(param1.keyCode == 75 && !param1.ctrlKey && !param1.altKey &&\n")
    user = re.search(r"public function ProcessUserEvent\(param1:String, param2:Boolean\) : Boolean\s*\{\s*"
                     r"var _loc3_:Boolean = false;\n", text)
    assert user, "ProcessUserEvent not found"
    text = text[:user.end()] + EVENTS + text[user.end():]
    return text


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
installed, output, patched = WORK / "mapmenu.installed.swf", WORK / "mapmenu.picker.swf", WORK / "MapMenu.picker.as"
installed.write_bytes(payloads[index])
before = export(installed, WORK / "before")
if "appalachiaPickerToggle" in before:
    sys.exit("Already patched.")
assert "appalachiaPinPoll" in before, "apply patch_pin.py first"

patched.write_text(prepare(SOURCE.read_text(encoding="utf-8-sig").replace("\r\n", "\n")), encoding="utf-8")
output.unlink(missing_ok=True)
run = subprocess.run(FFDEC + ["-replace", str(installed), str(output), "MapMenu", str(patched)],
                     capture_output=True, text=True, errors="ignore")
assert run.returncode == 0 and output.exists(), run.stdout + run.stderr

after = export(output, WORK / "after")
assert "appalachiaPickerToggle" in after and "Choose a challenge" in after
changed = list(difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0))[2:]
removed = [l[1:].strip() for l in changed if l.startswith("-")]


def spot_table(script):
    """The challenge spot table, without layout, so a move can be told apart from a change."""
    start = script.index("this.appalachiaRoutes = [[")
    return "".join(script[start:script.index("]];", start) + 3].split())


assert spot_table(before) == spot_table(after), "the spot table changed, nothing installed"
moved = spot_table(before)
expected = ("if(this.appalachiaRoutes == null)", "appalachiaChallengeWaypoint(", "if(!this.appalachiaAutoPlaced)")
surprising = [l for l in removed if l not in ("", "{", "}") and not any(word in l for word in expected)
              and "".join(l.split()) not in moved]
print(sum(l.startswith("+") for l in changed), "lines added,", len(removed), "removed")
for line in removed:
    if line not in ("", "{", "}"):
        print("  removed:", line[:120])
assert not surprising, "unexpected removals, nothing installed: " + repr(surprising[:5])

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
backup = ARCHIVE.with_name(ARCHIVE.name + ".before-picker-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".bak")
shutil.copy2(ARCHIVE, backup)
ARCHIVE.write_bytes(archive)
written = ARCHIVE.read_bytes()
check = [list(RECORD.unpack_from(written, HEADER.size + i * RECORD.size)) for i in range(count)]
assert [payload(r, written) for r in check] == payloads
print("Installed. Backup:", backup.name)
