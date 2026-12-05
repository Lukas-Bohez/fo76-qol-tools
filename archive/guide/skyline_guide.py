import json
import math
from pathlib import Path
from PIL import Image
from skyline_fit import by, dedup, pairs, mask, dist, p, k, refs, landmarks, key

work=Path(__file__).parent
page="https://fallout.bethesda.net/en-US/news/fallout-76-world-pets-release-notes"
jar_guide="https://www.ghoul-earth.com/guides/brain-in-a-jar-collectibles/"
data_file=work/"guide-data.json"
data=json.loads(data_file.read_text(encoding="utf-8"))
data["Targets"]=[t for t in data["Targets"] if t["Id"] not in {"skylinejars","skylinebounties","worldpets"}]

def coordinates(x,y):
    return [s*v+b for v,(s,b) in zip((x,y),pairs)]

def target(id_, name, kind, guide, note, source, stops):
    return dict(Id=id_,Name=name,Kind=kind,Guide=guide,Atlas=note,Stops=stops,Source=source)

def place(label, detail):
    match=next(item for item in landmarks if item["n"]==label)
    return dict(Name=label,Label=label,X=match["x"],Y=match["y"],Detail=detail,Count=0)

assert len(mask)>=400 and max(dist[i] for i in mask)<3
assert len(refs["jars"])==len({r[0] for r in refs["jars"]})==150
assert {r[1] for r in refs["jars"]}=={0x008ABB18}
places=[]
counts={}
for form,base,x,y,z in sorted(refs["jars"],key=lambda r:(-r[3],r[2])):
    px,py=coordinates(x,y)
    assert 1400<px<2850 and 3000<py<4096,(px,py)
    neighbors=[(math.hypot(x-lx,y-ly),name,lx,ly) for lx,ly,name in dedup.values()
               if key(name) not in {"hemlockholes","slumbermillmotel"}]
    distance,name,lx,ly=min(neighbors)
    # Use world directions and the fixed placement itself to distinguish nearby jars.
    angle=math.atan2(x-lx,y-ly)
    bearing=("N","NE","E","SE","S","SW","W","NW")[round(angle*4/math.pi)%8]
    label=f"{name} · {bearing}" if distance>=280 else name
    counts[label]=counts.get(label,0)+1
    places.append(dict(Name=f"Jar {form:08X}",Label=f"{label} #{counts[label]}",
        Detail=f"Fixed outdoor pickup near {name}. Compare the gold pin to the landmark. Check nearby ledges, roofs and open buildings if it is above ground level.",
        X=round(px,2),Y=round(py,2),Count=0))
assert len({(item["X"],item["Y"]) for item in places})==150
xs=[pt["X"] for pt in places]
ys=[pt["Y"] for pt in places]
size=max(max(xs)-min(xs),max(ys)-min(ys))+100
size=int(math.ceil(size/10)*10)
left=round((min(xs)+max(xs)-size)/2)
top=min(4096-size,round((min(ys)+max(ys)-size)/2))
assert all(left<x<left+size for x in xs) and all(top<y<top+size for y in ys)
original=Image.open(work.parent/"f76-tzmap-base.png")
assert original.size==(4096,4096)
original.crop((left,top,left+size,top+size)).convert("RGB").save(work/"guide-skyline.jpg",quality=92)
data["SkylineMap"]=dict(X=left,Y=top,Size=size)
data["Targets"] += [
    target("skylinejars","Brain in a Jar","World Pets · Collectible",
       "Find any jar to start A Matter of Matter. Take the first one to Dr. Regina Marcs at the Brown House at Rapidan Camp to get the V63-Z Custom.",
       "150 fixed outdoor pickups. Checkoffs are saved on this PC. Reset when tracking a different character.",jar_guide,places),
    target("skylinebounties","Skyline Valley Bounties","World Pets · Activity",
       "Talk to Marshal Canton at The Trading Post. Follow the hunt marker the game gives you from there.",
       "The game shows the current target after you start a hunt.",page,
       [place("The Trading Post","Find Marshal Canton, the Robobrain at the bounty hub.")]),
    target("worldpets","World Pets","World Pets · Quick start",
       "Open Pip-Boy → Stats → Pets and select an owned pet. Open Pet Buffs there to equip up to two unlocked passives. Species share progression across skins.",
       "The new pet commands are available when looking at your pet or from the emote wheel. A downed pet can be revived with a regular Stimpak.",page,[])
]
data_file.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
print("Guide targets",len(data["Targets"]),"jar placements",len(places),"regional crop",data["SkylineMap"])
print("Sample stops:",*[r["Label"] for r in places[:5]])
