import json
from pathlib import Path
w=Path(__file__).parent
doc=json.loads((w/'guide-data.json').read_text(encoding="utf-8"))
landmarks={r["Name"]:r for r in doc["Landmarks"]}
def stop(landmark,detail):
    return dict(landmarks[landmark],Label=landmark,Detail=detail,Count=0)
def target(id,name,kind,steps,guide,source):
    return {"Id":id,"Name":name,"Kind":kind,"Stops":[stop(*x) for x in steps],
            "Guide":guide,"Atlas":"","Source":source}
def poi(query):
    return next(n for n in landmarks if query.lower() in n.lower())
photo=target("bucketphotos","Bucket List photo stops","Quest",[
    ("Pumpkin House","Photograph the front of the house."),
    ("Red Rocket Mega Stop","Frame the Red Rocket logo on the sign."),
    (poi("Freddy Fear"),"Photograph the storefront."),
    ("Dolly Sods Wilderness","Photograph the front of the cabin."),
    (poi("Berkeley Springs"),"Photograph the front of Berkeley Springs Castle."),
    ("Harpers Ferry","Frame the Armory courtyard. You can aim from behind the fence."),
    ("Valley Galleria","Enter and photograph the skylight from inside.")],
    "Equip the ProSnap and bring Camera Film. Aim until the landmark name appears in the viewfinder, then shoot. Track Bucket List in your Pip-Boy for the game's confirmed objectives.",
    "https://guides4gamers.com/fallout-76/quests/bucket-list/")
glass=target("glass","Glass • beakers and bottles","Scrap component",[
    ("Morgantown High School","Search the cafeteria tables and shelves for tall drinking glasses and beer bottles. Use Scrap Items at any workbench."),
    ("Transmission Station 1AT-U03","Search the laboratory counters for beakers, test tubes and glass junk."),
    ("AVR Medical Center","Check lab counters and shelves for beakers, glasses and bottles."),
    ("Valley Galleria","Check the food court for bottles and glasses.")],
    "At a workbench, choose Scrap Items. A Beaker or Large Beaker gives 2 Glass. Bottles and drinking glasses count too.",
    "https://nukesdragons.com/fallout-76/db/components/glass")
camera=next(x for x in doc["Targets"] if x["Id"]=="camera")
camera["Guide"]="At C.A.M.P., use My Personal Terminal > Automated Alerts > Suspicious Person > Download Coordinates. Track Investigate the Suspicious Person in Pip-Boy > Data > Misc. Follow its live marker and loot the Broken ProSnap Deluxe Camera, note and holotape from the tourist. In the list below, choose the spot the quest marks."
repair=next(x for x in doc["Targets"] if x["Id"]=="bench")
repair["Stops"].insert(0, stop("The Whitespring North Entrance","From the travel list, choose Whitespring Mall. Enter Artisans' Corner for a Tinker's Workbench."))
scorched=next(x for x in doc["Targets"] if x["Id"]=="scorched")
scorched["Guide"]="Start at Morgantown Airport. Berry Mentats highlight living targets in normal gameplay. Use V.A.T.S. to confirm the target is Scorched."
hints={"Morgantown Airport":"Sweep the runway, tents and hangars. Check the terminal interior if the outside has been cleared.",
       "Camden Park":"Sweep the entrance, midway, and paths around the rides.",
       "Helvetia":"Follow the main street and check around the buildings.",
       "Wavy Willard's Water Park":"Check the parking lot, entrance and paths around the pools."}
for x in scorched["Stops"]:
    if x["Name"] in hints: x["Detail"]=hints[x["Name"]]
doc["Targets"].extend([photo,glass])
(w/'guide-expansion-data.json').write_text(json.dumps(doc,ensure_ascii=False),encoding='utf-8')
print([s['Name'] for s in photo['Stops']])
