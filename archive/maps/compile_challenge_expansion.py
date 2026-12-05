from pathlib import Path
w=Path(__file__).parent
def read(n): return (w/n).read_text(encoding="utf-8-sig")
def write(n,s): (w/n).write_text(s,encoding="utf-8")
def edit(s,a,b):
  assert s.count(a)==1,(a,s.count(a))
  return s.replace(a,b)
m=read("MapMenu.waypoint-hud.as")
m=edit(m,"      private var appalachiaTracked:Array;", """      private var appalachiaTracked:Array;

      private var appalachiaLastChoice:String = "";
      private var appalachiaCameraStep:int = -1;
      private var appalachiaExpansion:Array;
      private var appalachiaLandmarks:Object;
      private var appalachiaRegionExamples:Object;
      private var appalachiaQualifiedTargets:Object;""")
m=edit(m,'         BSUIDataManager.Subscribe("ChallengeTrackerData",this.appalachiaOnChallengeTracker);','''         BSUIDataManager.Subscribe("ChallengeTrackerData",this.appalachiaOnChallengeTracker);
         BSUIDataManager.Subscribe("ChallengeData",this.appalachiaOnChallengeList);''')
m=edit(m,"      private function appalachiaOnChallengeTracker(","""      private function appalachiaOnChallengeList(event:FromClientDataEvent) : void
      {
         if(event != null && event.data != null && event.data.categories is Array) this.appalachiaScheduleAuto();
      }

      private function appalachiaOnChallengeTracker(""")
a=m.index("      private function appalachiaChallengeWaypoint(")
b=m.index("      private function appalachiaWaypointHint(",a)
m=m[:a]+read("challenge_expansion_map.asinc").replace("__ROUTES__",read("map-route-data.json")).replace("__EXPANSION__",read("challenge-expansion-rules.json")).replace("__NAMED_PLACES__",read("challenge-named-landmarks.json"))+m[b:]
m=edit(m,"param1.keyCode == 75 && !param1.shiftKey && !param1.ctrlKey && !param1.altKey &&","param1.keyCode == 75 && !param1.ctrlKey && !param1.altKey &&")
m=edit(m,"            this.appalachiaChallengeWaypoint(true);","            if(param1.shiftKey) this.appalachiaCameraGuide();\n            else this.appalachiaChallengeWaypoint(true);")
m=m.replace("[K: CHALLENGE]","[K: CHALLENGE | SHIFT+K: CAMERA]")
m=edit(m,'var fields:Array = ["[AppalachiaWaypoint]",entry.categoryType,progress,total,title,location.replace(/\\|/g," "),hint.replace(/\\|/g," ")];',
'''var fields:Array = ["[AppalachiaWaypoint]",entry.categoryType,progress,total,title,location.replace(/\\|/g," "),hint.replace(/\\|/g," "),entry.id];''')
write("MapMenu.expansion.as",m)
h=read("HUDMenu.waypoint.as")
h=edit(h,"      private var appalachiaCategory:int = 0;","      private var appalachiaCategory:int = 0;\n      private var appalachiaChallengeId:uint = 0;")
h=edit(h,'         BSUIDataManager.Subscribe("ChallengeTrackerData",this.appalachiaTrackerUpdate);','''         BSUIDataManager.Subscribe("ChallengeTrackerData",this.appalachiaTrackerUpdate);
         BSUIDataManager.Subscribe("ChallengeData",this.appalachiaChallengeListUpdate);''')
h=edit(h,'         if(parts.length != 7 || (parts[1] != "0" && parts[1] != "1")) return;','''         if(parts.length != 8) return;
         this.appalachiaChallengeId = uint(parts[7]);''')
h=edit(h,'         this.appalachiaHeading.text = (this.appalachiaCategory == 0 ? "DAILY" : "WEEKLY") +\n            "  " + this.appalachiaProgress + "/" + this.appalachiaTotal;', '''         var category:String = this.appalachiaCategory == -1 ? "CAMERA GUIDE" :
            this.appalachiaCategory == 0 ? "DAILY" : this.appalachiaCategory == 1 ? "WEEKLY" : "CHALLENGE";
         this.appalachiaHeading.text = category + "  " + (this.appalachiaCategory == -1 ? this.appalachiaProgress+1 : this.appalachiaProgress) + "/" + this.appalachiaTotal;''')
h=edit(h,'         if(this.appalachiaTitle == "" || event == null || event.data == null ||',
'''         if(this.appalachiaChallengeId != 0 || this.appalachiaCategory == -1 || this.appalachiaTitle == "" || event == null || event.data == null ||''')
h=edit(h,'      private function appalachiaTrackerUpdate(','''      private function appalachiaChallengeListUpdate(event:FromClientDataEvent) : void
      {
         if(this.appalachiaChallengeId == 0 || this.appalachiaTitle == "" || event == null || event.data == null ||
            !(event.data.categories is Array) || event.data.categories.length == 0) return;
         for each(var category:Object in event.data.categories)
         {
            if(category == null || !(category.challenges is Array)) continue;
            for each(var item:Object in category.challenges)
            {
               if(item == null || uint(item.ID) != this.appalachiaChallengeId) continue;
               var progress:int = Math.max(0,int(item.currentValue));
               var total:int = Math.max(1,int(item.thresholdValue));
               if(this.appalachiaProgress != progress || this.appalachiaTotal != total)
               {
                  this.appalachiaProgress = progress;
                  this.appalachiaTotal = total;
                  this.appalachiaRedraw();
               }
               return;
            }
         }
         this.appalachiaTitle = "";
         this.appalachiaUpdateVisibility();
      }

      private function appalachiaTrackerUpdate(''')
write("HUDMenu.expansion.as",h)
