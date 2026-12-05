from pathlib import Path
w=Path(__file__).parent
p=w/'challenge_expansion_map.asinc'
s=p.read_text(encoding="utf-8-sig")
i=s.index('      private function appalachiaCameraGuide()')
s=s[:i]+'''      private function appalachiaCameraMarker(kind:String) : Object
      {
         if(this._MapDataObj == null || !(this._MapDataObj.MarkerData is Array)) return null;
         var best:Object = null;
         var distance:Number = Number.POSITIVE_INFINITY;
         var x:Number;
         var y:Number;
         var delta:Number;
         var description:String;
         var label:String;
         for each(var marker:Object in this._MapDataObj.MarkerData)
         {
            if(marker == null || marker.markerType != "ActiveQuest" || marker.isOffMap) continue;
            description = (String(marker.text)+" "+String(marker.subHeader)+" "+String(marker.bodyText))
               .toLowerCase().replace(/[^a-z0-9 ]/g," ").replace(/ +/g," ");
            if(kind == "tourist")
            {
               if(!/investigate (the )?suspicious person|investigate (the )?tourist|suspicious person s location|ansel abrahms|anne litzinger/.test(description)) continue;
            }
            else if(kind == "repair")
            {
               if(!/craft (a|the) (prosnap deluxe )?camera|repair (the|your) (tourist s |broken |prosnap deluxe )?camera/.test(description)) continue;
            }
            else
            {
               if(!/photograph|take (a )?(picture|photo)/.test(description) ||
                  !/pumpkin house|red rocket (mega stop|sign)|freddy fear|dolly sods|berkeley springs castle|harpers ferry armory|valley galleria/.test(description)) continue;
            }
            x = Number(marker.x);
            y = Number(marker.y);
            if(!isFinite(x) || !isFinite(y) || x < 0 || x > 1 || y < 0 || y > 1) continue;
            delta = (x-this._MapDataObj.StartX)*(x-this._MapDataObj.StartX) +
               (y-this._MapDataObj.StartY)*(y-this._MapDataObj.StartY);
            if(best != null && delta >= distance) continue;
            distance = delta;
            label = String(marker.bodyText == null || String(marker.bodyText) == "" ? marker.text : marker.bodyText)
               .replace(/[\\r\\n|]/g," ").substr(0,95);
            best = {point:new Point(x,y),label:label};
         }
         return best;
      }

      private function appalachiaMarkCamera(point:Point) : void
      {
         if(point == null || !isFinite(point.x) || !isFinite(point.y) ||
            point.x < 0 || point.x > 1 || point.y < 0 || point.y > 1) return;
         if(this.BGSCodeObj.canPlaceMarker != null && !this.BGSCodeObj.canPlaceMarker()) return;
         this.BGSCodeObj.MoveMarker(null,point.x,point.y);
      }

      private function appalachiaCameraGuide() : void
      {
         var tourist:Object = this.appalachiaCameraMarker("tourist");
         var photos:Object = this.appalachiaCameraMarker("photo");
         var step:int = this.appalachiaCameraStep % 3;
         if(this.appalachiaCameraStep == 0 && tourist == null)
         {
            if(photos != null) step = 2;
            else if(this.appalachiaCameraMarker("repair") != null) step = 1;
         }
         this.appalachiaCameraStep = (step+1) % 3;
         this.appalachiaAutoPlaced = true;
         var item:Object = {name:"Get the ProSnap Deluxe Camera",id:0,categoryType:-1,
            progressValue:step,progressTotal:3};
         if(step == 0)
         {
            if(tourist != null)
            {
               this.appalachiaMarkCamera(tourist.point);
               this.appalachiaPublishWaypoint(item,"1. Find the tourist",
                  "Follow the marked tourist objective. Loot the Broken ProSnap, note and holotape. For repair tools, press Shift+K again.");
            }
            else
            {
               this.appalachiaPublishWaypoint(item,"1. Find the tourist",
                  "CAMP > My Personal Terminal > Automated Alerts > Suspicious Person. Download coordinates. Track the objective in Pip-Boy > Data > Misc.");
            }
         }
         else if(step == 1)
         {
            var pt:Point = this.Map_mc.mapToNormalizedSpace(new Point(2056*this.Map_mc.TextureHolder_mc.width/4096,2401*this.Map_mc.TextureHolder_mc.height/4096));
            this.appalachiaMarkCamera(pt);
            this.appalachiaPublishWaypoint(item,"2. Repair the camera",
               "Loot the Broken ProSnap first. Craft the camera and Camera Film at a Tinker's Workbench, in Whitespring Mall's Artisans' Corner or your CAMP.");
         }
         else
         {
            if(photos != null) this.appalachiaMarkCamera(photos.point);
            this.appalachiaPublishWaypoint(item,photos == null ? "3. Take a picture" : photos.label,
               "Equip the ProSnap and its film. Aim, wait for the required target's name in the viewfinder, then shoot. Track Bucket List to see its photo locations.");
         }
      }

'''.replace('/[\\r\\n|]/','/[\\\\r\\\\n|]/')
p.write_text(s,encoding="utf-8")
