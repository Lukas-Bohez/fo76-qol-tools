import re
from pathlib import Path
w=Path(__file__).parent
full=(w/'MapMenu.expansion.as').read_text(encoding="utf-8-sig")
start=full.index('      private function appalachiaNameMatches(')
end=full.index('      private function appalachiaClearWaypoint(',start)
s=full[start:end]
s=re.sub(r'private function (\w+)\(([^)]*)\)\s*:\s*[\w.]+',lambda m:m[1]+'('+re.sub(r':\s*\w+','',m[2])+')',s)
s=re.sub(r'\bvar (\w+)\s*:\s*\w+\b',r'var \1',s)
s=re.sub(r'\bfor each\((var )?(\w+) in (.*?)\)',r'for (\1\2 of \3)',s)
s=s.replace(' as Array','').replace(' is Array',' instanceof Array').replace('catch(problem:Error)','catch(problem)')
s=s.replace('if(!RegExp(group[0]).test(title))','if(!group[0].test(title))')
s='class Routes {\n'+s+'\n}\n'
(w/'actual-route-test.cjs').write_text('''
const assert = require("node:assert/strict");
const int = x => Number(x)|0;
const uint = x => Number(x)>>>0;
class Point { constructor(x,y){this.x=x;this.y=y;} }
let views = {};
const BSUIDataManager = { GetDataFromClient: name => ({data:views[name]||{}}) };
const GlobalFunc = {
  PlayMenuSound: ()=>{},
  ShowHUDMessage: msg=>notes.push(msg)
};
const notes = [];
'''+s+'''
function current(id,text,n=0,max=1,tracked=false) {
  return {ID:id,text,currentValue:n,thresholdValue:max,isTracked:tracked,subChallenges:[]};
}
function category(type, challenges) {return {type,challenges,isDisplayed:true};}
const pinCalls=[];
const mod = new Routes();
mod.appalachiaEggHints = {};
mod.appalachiaMapReady=()=>true;
mod._MapDataObj={StartX:0.1,StartY:0.2,MarkerData:[]};
mod.Map_mc={
  TextureHolder_mc:{width:4096,height:4096},
  normalizedToMapSpace:p=>new Point(p.x*4096,p.y*4096),
  mapToNormalizedSpace:p=>new Point(p.x/4096,p.y/4096)
};
mod.BGSCodeObj={isMarkerPlaced:()=>false, MoveMarker:(_,x,y)=>pinCalls.push([x,y])};
mod.appalachiaLastChoice="";
function published() {return notes.at(-1).split("|");}
function select(title) {
  views.ChallengeData={categories:[category(0,[current(1,title)])]};
  mod.appalachiaLastChoice="";
  mod.appalachiaChallengeWaypoint(true);
  return published();
}
assert.equal(select("Kill Scorched at the Top of the World")[5],"Top of the World");
assert.equal(select("Kill Anglers in the Mire")[5],"Gnarled Shallows");
assert.equal(select("Collect Caps around the Cranberry Bog")[5],"Abandoned Bog Town");
assert.equal(select("Kill a Deathclaw in Burning Springs")[5],"Dino Peaks Mini Golf");
assert.equal(select("Kill Radscorpions in the Savage Divide")[5],"Next step (no new map pin)");
mod._MapDataObj.MarkerData=[{markerType:"InWorldMutatedPublicEventMarker",text:"Moonshine Jamboree",x:0.2,y:0.4}];
assert.equal(select("Kill a Mutated Enemy")[5],"Moonshine Jamboree");
assert.match(select("Epic - Kill a Creature While Mutated")[6],/your active mutations/i);
assert.equal(select("Build Anything in a Shelter")[5],"Next step (no new map pin)");
assert.match(published()[6],/inside/i);
const first=current(11,"Kill a Scorched",0,10,true);
const second=current(12,"Scrap junk to produce Glass",0,10);
const third=current(13,"Become a Bounty Hunter at the Trading Post");
views.ChallengeData={categories:[category(0,[first,second]),category(5,[third])]};
mod.appalachiaLastChoice="";
mod.appalachiaChallengeWaypoint(true);
assert.equal(published()[7],"11");
first.currentValue=10;
mod.appalachiaChallengeWaypoint(true);
assert.equal(published()[7],"12");
mod.appalachiaChallengeWaypoint(true);
assert.equal(published()[7],"13");
third.currentValue=1;
second.currentValue=10;
views.ChallengeTrackerData={challenges:[{name:"Stale tracked challenge",categoryType:0,progressValue:0,progressTotal:1}]};
assert.deepEqual(mod.appalachiaChallengeRows(),[]);
views.ChallengeData={};
assert.equal(mod.appalachiaChallengeRows()[0].name,"Stale tracked challenge");
mod.appalachiaCameraStep=0;
mod.appalachiaCameraGuide();
assert.match(published()[6],/Suspicious Person/);
mod.appalachiaCameraGuide();
assert.match(published()[6],/Tinker/);
mod.appalachiaCameraGuide();
assert.match(published()[6],/viewfinder/);
console.log("Passed K selection, post-completion cycling, region restrictions, alternate source, native event fixtures and camera steps using the extracted map route code.");
''',encoding="utf-8")
