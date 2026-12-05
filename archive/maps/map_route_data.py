import json
from pathlib import Path
w=Path(__file__).parent
doc=json.loads((w/"guide-data.json").read_text(encoding="utf-8"))
targets={t["Id"]:t for t in doc["Targets"]}
rules={
 "eggs":["mirelurk egg","mire lurk egg"],
 "mothmaneggs":["mothman egg","moth man egg"],
 "burningdeathclaws":["burning deathclaw"],
 "burningradscorpions":["burning radscorpion"],
 "mirelurkqueen":["mirelurk queen"],"mirelurkking":["mirelurk king"],"mirelurkhunter":["mirelurk hunter"],
 "mutanthounds":["mutant hound"],"supermutants":["super mutant"],
 "scorchbeasts":["scorchbeast","scorch beast"],
 "glowingones":["glowing one"],"feralghouls":["feral ghoul","ghoul"],
 "moleminers":["mole miner"],"molerats":["mole rat"],
 "bloodeagles":["blood eagle"],"cultists":["cultist"],"rustraiders":["rust raider"],
 "assaultrons":["assaultron"],"sentrybots":["sentry bot"],"eyebots":["eyebot","eye bot"],"liberators":["liberator"],
 "graftonmonster":["grafton monster"],"bluedevil":["blue devil"],"sheepsquatch":["sheepsquatch"],
 "deathclaws":["deathclaw"],"wendigos":["wendigo"],"snallygasters":["snallygaster"],
 "yaoguai":["yao guai"],"honeybeasts":["honey beast"],"gulpers":["gulper"],"anglers":["angler"],
 "cavecrickets":["cave cricket","cricket"],"stingwings":["stingwing"],
 "bloodbugs":["bloodbug","blood bug"],"bloatflies":["bloatfly","bloatfl"],"ticks":["tick"],
 "ants":["ant","ants"],"radscorpions":["radscorpion"],"radstags":["radstag"],"radhogs":["radhog","rad hog"],
 "dogsandmongrels":["mongrel","dog","dogs"],"brahmin":["brahmin"],
 "robots":["robot","protectron","mr handy","mr gutsy","robobrain","turret"],"mirelurks":["mirelurk"],
 "scorched":["scorched"],"lost":["lost"],"mothman":["mothman"],
 "burntbooks":["burnt book","burned book"],"soapandtoiletpaper":["soap","toilet paper"],
 "boardgames":["board game"],"prewarmoney":["pre war money","prewar money"],"teddybears":["teddy bear","teddy bears"]
}
extra={
 "adhesive":("Adhesive",["vegetable starch","adhesive"],["Silva Homestead","Lewis & Sons Farming Supply"]),
 "fungus":("Glowing Fungus",["glowing fungus","glowing fungi"],["Flatwoods","Abandoned Bog Town"]),
 "cranberry":("Cranberries",["cranberry","cranberries"],["Aaronholt Homestead","Sunrise Field","Mac's Farm"]),
 "brainfungus":("Brain Fungus",["brain fungus"],["Big Bend Tunnel East","Wendigo Cave"]),
 "nukacola":("Nuka-Cola",["nuka cola","nukacola"],["Nuka-World on Tour","The Whitespring Resort"]),
 "cups":("Coffee cups",["coffee cup","coffee mug"],["The Whitespring Resort","Watoga Shopping Plaza"]),
 "screws":("Screws",["screws","desk fan","typewriter"],["Sugar Grove","National Isolated Radio Array"]),
 "oil":("Oil",["oil can","cooking oil"],["The Whitespring Resort","Watoga Shopping Plaza"]),
 "microscopes":("Microscopes",["microscope"],["AVR Medical Center","West Tek Research Center"]),
 "bobbleheads":("Bobbleheads",["bobblehead"],["Tyler County Fairgrounds","Pleasant Valley Ski Resort"]),
 "magazines":("Magazines",["magazine"],["Tyler County Fairgrounds","Pleasant Valley Ski Resort"])
}
locations={p["Name"].casefold():p for p in doc["Landmarks"]}
data=[]
actions=r"^\s*(kill|collect|gather|scrap|photograph|take a (picture|photo)|pick up|acquire|retrieve)\b"
for ident, aliases in rules.items():
    t=targets[ident]
    data.append([ident,aliases,[[s["Name"],s["X"],s["Y"]] for s in t["Stops"]]])
skipped=[]
for ident,(title,aliases,spots) in extra.items():
    pts=[[locations[n.casefold()][k] for k in ("Name","X","Y")] for n in spots if n.casefold() in locations]
    if pts:
        data.append([ident,aliases,pts])
    skipped.extend(n for n in spots if n.casefold() not in locations)
assert len(data)>=53 and all(0<=x<=4096 and 0<=y<=4096 for group in data for name,x,y in group[2])
def match(text):
    text=re.sub(r"[^a-z0-9 ]"," ",text.lower())
    text=" ".join(text.split())
    if not re.match(actions,text):
        return None
    if re.search(r" (mutated|mutation|mutations)\b",text):
        return None
    for ident,aliases,points in data:
        if any(re.search(r"\b"+a+r"(?=$|[^a-z]|s\b|es\b)",text) for a in aliases):
            return ident
import re
for text, ident in [("Collect a Mirelurk Egg","eggs"),("Collect Mirelurk Eggs (0/3)","eggs"),
 ("Kill a Mirelurk Queen","mirelurkqueen"),("Kill Super Mutants","supermutants"),
 ("Scrap junk to produce Screws","screws"),("Kill a Glowing One","glowingones"),
 ("Kill Mutated Super Mutants","skip"),("Kill an Ant","ants"),("Collect Brain Fungus","brainfungus"),
 ("Drink a Nuka-Cola","skip"),("Build anything in a shelter","skip")]:
    assert match(text)==(None if ident=="skip" else ident),(text,match(text))
(w/"map-route-data.json").write_text(json.dumps(data,ensure_ascii=True,separators=(",",":")),encoding="ascii")
print(len(data),"target patterns with",sum(len(g[2]) for g in data),"stops.", "Name differences:",skipped)
