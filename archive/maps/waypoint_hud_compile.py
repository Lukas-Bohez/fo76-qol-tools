import json
from pathlib import Path
w = Path(__file__).parent

def edit(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)

def source(folder, name):
    return (w / folder / "scripts" / (name + ".as")).read_text(encoding="utf-8-sig")

def save(name, value):
    (w / name).write_text(value, encoding="utf-8")

m = (w / "MapMenu.challenge.as").read_text(encoding="utf-8")
guide = json.loads((w / "guide-data.json").read_text(encoding="utf-8"))
eggs = next(target["Stops"] for target in guide["Targets"] if target["Id"] == "eggs")
egg_hints = {stop["Name"]:stop["Detail"] for stop in eggs}
egg_hints["Ohio River Adventures"] = "From the dock, follow the riverbank south and check the clutches."
m = edit(m, "      private var appalachiaTracked:Array;", """      private var appalachiaTracked:Array;

      private var appalachiaAutoPending:uint = 0;
      private var appalachiaEggHints:Object = __EGG_HINTS__;
""".replace("__EGG_HINTS__",json.dumps(egg_hints,ensure_ascii=True)))
m = edit(m, "setTimeout(this.appalachiaAutoWaypoint,500);", "this.appalachiaScheduleAuto();", 2)
m = edit(m, "            this.Map_mc.toggleWidgets(this.bPauseVisible);", """            this.Map_mc.toggleWidgets(this.bPauseVisible);
            if(!this.bPauseVisible) this.appalachiaScheduleAuto();""")
m = edit(m, "            this.BGSCodeObj.canPlaceMarker != null && this.BGSCodeObj.MoveMarker != null;", "            this.BGSCodeObj.MoveMarker != null;")
m = edit(m, "      private function appalachiaAutoWaypoint() : void\n      {", """      private function appalachiaScheduleAuto() : void
      {
         if(!this.appalachiaAutoPlaced && this.appalachiaAutoPending == 0)
         {
            this.appalachiaAutoPending = setTimeout(this.appalachiaAutoWaypoint,500);
         }
      }

      private function appalachiaAutoWaypoint() : void
      {
         this.appalachiaAutoPending = 0;""")
m = edit(m, "         var bestName:String = \"\";", """         var bestName:String = "";
         var bestEntry:Object;
         var bestGroup:String = "";
         var bench:String;
         var candidateBench:String;
         var benchEntry:Object;""")
m = edit(m, "         if(!this.appalachiaMapReady() || !this.BGSCodeObj.canPlaceMarker()) return;", """         if(!this.appalachiaMapReady() ||
            (this.BGSCodeObj.canPlaceMarker != null && !this.BGSCodeObj.canPlaceMarker())) return;""")
m = edit(m, """               if(!/^(kill|collect|gather|scrap|photograph|take a (picture|photo)|pick up|acquire|retrieve) /.test(title) ||
                  /(^| )(mutated|mutation|mutations)( |$)/.test(title)) continue;""", """               title = title.replace(/^ +| +$/g,"");
               if(/(^| )(mutated|mutation|mutations)( |$)/.test(title)) continue;
               candidateBench = this.appalachiaBench(title);
               if(candidateBench != "" && benchEntry == null)
               {
                  benchEntry = entry;
                  bench = candidateBench;
               }
               if(!/^(kill|collect|gather|scrap|photograph|take a (picture|photo)|pick up|acquire|retrieve) /.test(title)) continue;""")
m = edit(m, "                     bestName = String(stop[0]);", """                     bestName = String(stop[0]);
                     bestEntry = entry;
                     bestGroup = String(group[0]);""")
m = edit(m, """            if(target == null)
            {
               if(manual) GlobalFunc.ShowHUDMessage("No known stop for the tracked Daily or Weekly challenges.");
               return;
            }
            this.BGSCodeObj.MoveMarker(null,target.x,target.y);
            this.appalachiaAutoPlaced = true;
            GlobalFunc.PlayMenuSound("UIMapWaypointPlace");
            GlobalFunc.ShowHUDMessage("Challenge waypoint: " + bestName);""", """            if(target == null && benchEntry != null)
            {
               target = this.Map_mc.mapToNormalizedSpace(new Point(2056*mapWidth,2401*mapHeight));
               bestName = "Whitespring North Entrance";
               bestEntry = benchEntry;
               bestGroup = "workbench";
            }
            if(target == null)
            {
               if(manual) GlobalFunc.ShowHUDMessage("No known stop for the tracked Daily or Weekly challenges.");
               return;
            }
            if(!isFinite(target.x) || !isFinite(target.y) || target.x < 0 || target.x > 1 || target.y < 0 || target.y > 1) return;
            this.BGSCodeObj.MoveMarker(null,target.x,target.y);
            this.appalachiaAutoPlaced = true;
            GlobalFunc.PlayMenuSound("UIMapWaypointPlace");
            this.appalachiaPublishWaypoint(bestEntry,bestName,this.appalachiaWaypointHint(bestGroup,bestName,bench,String(bestEntry.name)));""")
m = edit(m, "      private function onPlaceWaypointPress() : *", """      private function appalachiaBench(title:String) : String
      {
         if(/^(build|place) /.test(title)) return "";
         if(/^cook /.test(title)) return "Cooking Station";
         if(!/^(craft|scrap|modify|repair|apply) /.test(title)) return "";
         if(/\\\\bpower armou?r\\\\b/.test(title)) return "Power Armor Station";
         if(/\\\\barmou?r\\\\b/.test(title)) return "Armor Workbench";
         if(/\\\\b(weapon|weapons|gun|guns|melee|ranged)\\\\b/.test(title)) return "Weapons Workbench";
         if(/\\\\b(ammo|ammunition|camera film|grenade|grenades)\\\\b/.test(title)) return "Tinker's Workbench";
         if(/^scrap (junk|items)\\\\b/.test(title)) return "Scrap Items at a workbench";
         return "";
      }

      private function appalachiaWaypointHint(group:String, location:String, bench:String, title:String) : String
      {
         if(group == "workbench") return "Enter the Mall and find Artisans' Corner. " + bench + ". Your CAMP works, too.";
         if(group == "eggs" && this.appalachiaEggHints[location] != null) return String(this.appalachiaEggHints[location]);
         if(group == "deathclaws" && location == "Deathclaw Island") return "Cross the river and search the centre of the island.";
         if(group == "deathclaws" && location == "Hopewell Cave") return "Follow the cave entrance inward and watch for the Deathclaw.";
         if(/^scrap /i.test(title)) return "Pick up the relevant junk here, then scrap it at a workbench.";
         return "";
      }

      private function appalachiaPublishWaypoint(entry:Object, location:String, hint:String) : void
      {
         var progress:uint = uint(Math.max(0,Number(entry.progressValue)));
         var total:uint = uint(Math.max(1,Number(entry.progressTotal)) || 1);
         var title:String = String(entry.name).replace(/[\\\\r\\\\n|]/g," ").replace(/ *\\\\(\\\\d+ *\\\\/ *\\\\d+\\\\) *$/,"");
         var fields:Array = ["[AppalachiaWaypoint]",entry.categoryType,progress,total,title,location.replace(/\\\\|/g," "),hint.replace(/\\\\|/g," ")];
         GlobalFunc.ShowHUDMessage(fields.join("|"));
      }

      private function appalachiaClearWaypoint() : void
      {
         this.appalachiaAutoPlaced = true;
         GlobalFunc.ShowHUDMessage("[AppalachiaWaypoint]|clear");
      }

      private function onPlaceWaypointPress() : *""".replace("\\\\","\\"))
m = edit(m, "                  this.BGSCodeObj.MoveMarker(null,_loc1_.x,_loc1_.y);", """                  this.BGSCodeObj.MoveMarker(null,_loc1_.x,_loc1_.y);
                  this.appalachiaClearWaypoint();""")
for call in [
    "                        this.BGSCodeObj[_loc2_](this.mbUniMapTemp,_loc3_.x,_loc3_.y);",
    "                  this.BGSCodeObj[_loc2_](this.Map_mc.selectedMarker,_loc3_.x,_loc3_.y);",
]:
    m = edit(m,call,call + "\n" + call[:len(call)-len(call.lstrip())] + 'if(_loc2_ == "MoveMarker" || _loc2_ == "RemoveMarker") this.appalachiaClearWaypoint();')
m = edit(m, '            _loc1_ += "                         " + this.iUniMapAtoms;', """            if(!this.bUniMapPittNow && !this.bPauseVisible && !this.Map_mc.UniMapLoadedError()) _loc1_ += "   [K: CHALLENGE]";
            _loc1_ += "                         " + this.iUniMapAtoms;""",count=2)
save("MapMenu.waypoint-hud.as",m)

h = source("hud-all","HUDMenu")
h = edit(h, "   import flash.display.MovieClip;", """   import flash.display.MovieClip;
   import flash.display.Sprite;
   import flash.text.TextField;
   import flash.text.TextFormat;
   import flash.text.TextFieldAutoSize;""")
h = edit(h, "      private var m_EntityID:uint = 0;", """      private var m_EntityID:uint = 0;

      private var appalachiaPanel:Sprite;
      private var appalachiaHeading:TextField;
      private var appalachiaTask:TextField;
      private var appalachiaPlace:TextField;
      private var appalachiaHint:TextField;
      private var appalachiaTitle:String = "";
      private var appalachiaCategory:int = 0;
      private var appalachiaProgress:int = 0;
      private var appalachiaTotal:int = 1;
""")
h = edit(h, '         BSUIDataManager.Subscribe("HUDModeData",this.onHUDModeUpdate);', """         BSUIDataManager.Subscribe("HUDModeData",this.onHUDModeUpdate);
         BSUIDataManager.Subscribe("ChallengeTrackerData",this.appalachiaTrackerUpdate);
         addEventListener("Appalachia::WaypointTask",this.appalachiaWaypointMessage);""")
h = edit(h, "         this.m_LastHUDMode = _loc2_;", """         this.m_LastHUDMode = _loc2_;
         this.appalachiaUpdateVisibility();""")
h = edit(h, "      private function onMenuStackDataUpdate(", """      private function appalachiaWaypointMessage(event:CustomEvent) : void
      {
         var parts:Array = String(event.params.payload).split("|");
         if(parts[1] == "clear")
         {
            this.appalachiaTitle = "";
            this.appalachiaUpdateVisibility();
            return;
         }
         if(parts.length != 7 || (parts[1] != "0" && parts[1] != "1")) return;
         this.appalachiaTitle = String(parts[4]).substr(0,180);
         this.appalachiaCategory = int(parts[1]);
         this.appalachiaTotal = Math.max(1,int(parts[3]));
         this.appalachiaProgress = Math.max(0,int(parts[2]));
         if(this.appalachiaPanel == null) this.appalachiaBuildPanel();
         this.appalachiaTask.text = this.appalachiaTitle;
         this.appalachiaPlace.text = String(parts[5]).substr(0,95);
         this.appalachiaHint.text = String(parts[6]).substr(0,165);
         this.appalachiaRedraw();
      }

      private function appalachiaBuildPanel() : void
      {
         this.appalachiaPanel = new Sprite();
         this.appalachiaPanel.mouseEnabled = false;
         this.appalachiaPanel.mouseChildren = false;
         this.appalachiaPanel.visible = false;
         this.appalachiaHeading = this.appalachiaText(17,0xF5CD69,true);
         this.appalachiaTask = this.appalachiaText(25,0xFFF2C6,true);
         this.appalachiaPlace = this.appalachiaText(20,0xFFE2A0,true);
         this.appalachiaHint = this.appalachiaText(18,0xEFE7C9,false);
         addChild(this.appalachiaPanel);
      }

      private function appalachiaText(size:int, color:uint, bold:Boolean) : TextField
      {
         var field:TextField = new TextField();
         field.defaultTextFormat = new TextFormat("$MAIN_Font",size,color,bold);
         field.width = 352;
         field.x = 16;
         field.autoSize = TextFieldAutoSize.LEFT;
         field.multiline = true;
         field.wordWrap = true;
         field.selectable = false;
         TextFieldEx.setNoTranslate(field,true);
         this.appalachiaPanel.addChild(field);
         return field;
      }

      private function appalachiaRedraw() : void
      {
         this.appalachiaHeading.text = (this.appalachiaCategory == 0 ? "DAILY" : "WEEKLY") +
            "  " + this.appalachiaProgress + "/" + this.appalachiaTotal;
         this.appalachiaHeading.y = 10;
         this.appalachiaTask.y = this.appalachiaHeading.y + this.appalachiaHeading.height + 2;
         this.appalachiaPlace.y = this.appalachiaTask.y + this.appalachiaTask.height + 4;
         this.appalachiaHint.y = this.appalachiaPlace.y + this.appalachiaPlace.height + 2;
         this.appalachiaHint.visible = this.appalachiaHint.text != "";
         var bottom:Number = this.appalachiaHint.visible ?
            this.appalachiaHint.y + this.appalachiaHint.height : this.appalachiaPlace.y + this.appalachiaPlace.height;
         this.appalachiaPanel.graphics.clear();
         this.appalachiaPanel.graphics.beginFill(0x151911,0.87);
         this.appalachiaPanel.graphics.drawRect(0,0,384,bottom + 12);
         this.appalachiaPanel.graphics.endFill();
         this.appalachiaPanel.graphics.beginFill(0xF5CD69,1);
         this.appalachiaPanel.graphics.drawRect(0,0,3,bottom + 12);
         this.appalachiaPanel.graphics.endFill();
         this.appalachiaPositionPanel();
         this.appalachiaUpdateVisibility();
      }

      private function appalachiaPositionPanel() : void
      {
         if(this.appalachiaPanel == null || this.stage == null) return;
         var position:Point = globalToLocal(new Point(54,stage.stageHeight * 0.43));
         this.appalachiaPanel.x = position.x;
         this.appalachiaPanel.y = position.y;
      }

      private function appalachiaUpdateVisibility() : void
      {
         if(this.appalachiaPanel == null) return;
         this.appalachiaPanel.visible = this.appalachiaTitle != "" && this.appalachiaProgress < this.appalachiaTotal &&
            (this.m_LastHUDMode == HUDModes.ALL || this.m_LastHUDMode == HUDModes.ACTIVATE_TYPE ||
             this.m_LastHUDMode == HUDModes.POWER_ARMOR || this.m_LastHUDMode == HUDModes.WORKSHOP_MODE ||
             this.m_LastHUDMode == HUDModes.WORKSHOP_NO_CROSSHAIR_MODE);
      }

      private function appalachiaTrackerUpdate(event:FromClientDataEvent) : void
      {
         if(this.appalachiaTitle == "" || event == null || event.data == null ||
            !(event.data.challenges is Array)) return;
         for each(var entry:Object in event.data.challenges)
         {
            if(entry == null || entry.categoryType != this.appalachiaCategory || entry.name == null) continue;
            var title:String = String(entry.name).replace(/[\\\\r\\\\n|]/g," ").replace(/ *\\\\(\\\\d+ *\\\\/ *\\\\d+\\\\) *$/,"").substr(0,180);
            if(title != this.appalachiaTitle) continue;
            var progress:int = Math.max(0,int(entry.progressValue));
            var total:int = Math.max(1,int(entry.progressTotal));
            if(progress != this.appalachiaProgress || total != this.appalachiaTotal)
            {
               this.appalachiaProgress = progress;
               this.appalachiaTotal = total;
               this.appalachiaRedraw();
            }
            return;
         }
         this.appalachiaTitle = "";
         this.appalachiaUpdateVisibility();
      }

      private function onMenuStackDataUpdate(""".replace("\\\\","\\"))
h = edit(h,"         gotoAndStop(param1.data.AspectRatio);","         gotoAndStop(param1.data.AspectRatio);\n         this.appalachiaPositionPanel();")
save("HUDMenu.waypoint.as",h)

n = source("hud-all","Messages")
n = edit(n, """                     _loc3_ = MessagePayload.data.messages[_loc2_];
                     _loc4_ = false;""","""                     _loc3_ = MessagePayload.data.messages[_loc2_];
                     if(_loc3_ != null && _loc3_.messageText is String &&
                        String(_loc3_.messageText).indexOf("[AppalachiaWaypoint]|") == 0)
                     {
                        dispatchEvent(new CustomEvent("Appalachia::WaypointTask",{"payload":_loc3_.messageText},true));
                        DiscardMessage(_loc3_.messageId);
                        break;
                     }
                     _loc4_ = false;""")
save("Messages.waypoint.as",n)
