from pathlib import Path
w=Path(__file__).parent
src=w/"unimap-source"/"scripts"/"MapMenu.as"
text=src.read_text(encoding="utf-8-sig")
def replace(old,new):
    global text
    assert text.count(old)==1,old
    text=text.replace(old,new)
replace('   import flash.utils.Timer;', '   import flash.utils.Timer;\n   import flash.utils.setTimeout;')
replace('      private var PlaceWaypointMenuBtn:BSButtonHintData;', '''      private var PlaceWaypointMenuBtn:BSButtonHintData;

      private var appalachiaRoutes:Array;
      private var appalachiaAutoPlaced:Boolean = false;
      private var appalachiaTracked:Array;
''')
replace('         BSUIDataManager.Subscribe("MapMenuDataChanges",this.onMapDataChanged);', '''         BSUIDataManager.Subscribe("MapMenuDataChanges",this.onMapDataChanged);
         BSUIDataManager.Subscribe("ChallengeTrackerData",this.appalachiaOnChallengeTracker);
''')
replace('      private function onMapTextureLoaded() : *\n      {', '''      private function onMapTextureLoaded() : *
      {
         setTimeout(this.appalachiaAutoWaypoint,500);''')
replace('      private function UniMapKeyDownEvent(param1:KeyboardEvent) : void\n      {','''      private function UniMapKeyDownEvent(param1:KeyboardEvent) : void
      {
         if(param1.keyCode == 75 && !param1.shiftKey && !param1.ctrlKey && !param1.altKey &&
              this.uUniMapKeyCodeX != 75 && this.appalachiaMapReady())
         {
            this.uUniMapKeyCodeX = 75;
            this.appalachiaChallengeWaypoint(true);
            return;
         }''')
needle='      private function onPlaceWaypointPress() : *'
new='''      private function appalachiaOnChallengeTracker(event:FromClientDataEvent) : void
      {
         if(event != null && event.data != null)
         {
            this.appalachiaTracked = event.data.challenges as Array;
            setTimeout(this.appalachiaAutoWaypoint,500);
         }
      }

      private function appalachiaMapReady() : Boolean
      {
         return this.stage != null && this.bUniMapConfigLoaded && !this.bUniMapPittNow &&
            !this.bPauseVisible && !this.bPlayerDead && this._MapDataObj != null &&
            this._MapDataObj.mapIsReady && !this._MapDataObj.inExpedition &&
            !this.Map_mc.inTargetingMode && !this.Map_mc.inQuickPlaySpawnPickMode &&
            !this.Map_mc.mapDragging && !this.Map_mc.disableInput &&
            !this.Map_mc.UniMapLoadedError() && this.BGSCodeObj != null &&
            this.BGSCodeObj.canPlaceMarker != null && this.BGSCodeObj.MoveMarker != null;
      }

      private function appalachiaAutoWaypoint() : void
      {
         if(!this.appalachiaAutoPlaced)
         {
            this.appalachiaChallengeWaypoint(false);
         }
      }

      private function appalachiaNameMatches(name:String, aliases:Array) : Boolean
      {
         var term:String;
         var words:String = " " + name + " ";
         for each(term in aliases)
         {
            if(words.indexOf(" " + term + " ") >= 0 ||
               words.indexOf(" " + term + "s ") >= 0 ||
               words.indexOf(" " + term + "es ") >= 0) return true;
         }
         return false;
      }

      private function appalachiaChallengeWaypoint(manual:Boolean) : void
      {
         var entry:Object;
         var group:Array;
         var stop:Array;
         var title:String;
         var bestName:String = "";
         var target:Point = null;
         var nearest:Number = Number.POSITIVE_INFINITY;
         var dist:Number;
         var dx:Number;
         var dy:Number;
         var pt:Point;
         if(!this.appalachiaMapReady() || !this.BGSCodeObj.canPlaceMarker()) return;
         if(!manual && (this.BGSCodeObj.isMarkerPlaced == null || this.BGSCodeObj.isMarkerPlaced())) return;
         try
         {
            if(this.appalachiaTracked == null)
            {
               var provider:Object = BSUIDataManager.GetDataFromClient("ChallengeTrackerData");
               if(provider != null && provider.data != null)
                  this.appalachiaTracked = provider.data.challenges as Array;
            }
            if(this.appalachiaTracked == null || this.appalachiaTracked.length == 0)
            {
               if(manual) GlobalFunc.ShowHUDMessage("Track a Daily or Weekly challenge first.");
               return;
            }
            if(this.appalachiaRoutes == null) this.appalachiaRoutes = __ROUTES__;
            var start:Point = this.Map_mc.normalizedToMapSpace(new Point(this._MapDataObj.StartX,this._MapDataObj.StartY));
            var mapWidth:Number = this.Map_mc.TextureHolder_mc.width / 4096;
            var mapHeight:Number = this.Map_mc.TextureHolder_mc.height / 4096;
            if(mapWidth <= 0 || mapHeight <= 0 || !isFinite(start.x) || !isFinite(start.y)) return;
            for each(entry in this.appalachiaTracked)
            {
               if(entry == null || entry.name == null || (entry.categoryType != 0 && entry.categoryType != 1) ||
                 (entry.progressTotal > 0 && entry.progressValue >= entry.progressTotal)) continue;
               title = String(entry.name).toLowerCase().replace(/[^a-z0-9 ]/g," ").replace(/ +/g," ");
               if(!/^(kill|collect|gather|scrap|photograph|take a (picture|photo)|pick up|acquire|retrieve) /.test(title) ||
                  /(^| )(mutated|mutation|mutations)( |$)/.test(title)) continue;
               for each(group in this.appalachiaRoutes)
               {
                  if(!this.appalachiaNameMatches(title,group[1])) continue;
                  for each(stop in group[2])
                  {
                     pt = new Point(Number(stop[1])*mapWidth,Number(stop[2])*mapHeight);
                     dx = pt.x - start.x;
                     dy = pt.y - start.y;
                     dist = dx*dx + dy*dy;
                     if(dist >= nearest) continue;
                     pt = this.Map_mc.mapToNormalizedSpace(pt);
                     if(!isFinite(pt.x) || !isFinite(pt.y) || pt.x < 0 || pt.x > 1 || pt.y < 0 || pt.y > 1) continue;
                     nearest = dist;
                     target = pt;
                     bestName = String(stop[0]);
                  }
                  break;
               }
            }
            if(target == null)
            {
               if(manual) GlobalFunc.ShowHUDMessage("No known stop for the tracked Daily or Weekly challenges.");
               return;
            }
            this.BGSCodeObj.MoveMarker(null,target.x,target.y);
            this.appalachiaAutoPlaced = true;
            GlobalFunc.PlayMenuSound("UIMapWaypointPlace");
            GlobalFunc.ShowHUDMessage("Challenge waypoint: " + bestName);
         }
         catch(problem:Error)
         {
            if(manual) GlobalFunc.ShowHUDMessage("Could not place the challenge waypoint.");
         }
      }

'''
replace(needle,new.replace("__ROUTES__",(w/"map-route-data.json").read_text(encoding="ascii"))+needle)
(w/"MapMenu.challenge.as").write_text(text,encoding="utf-8")
