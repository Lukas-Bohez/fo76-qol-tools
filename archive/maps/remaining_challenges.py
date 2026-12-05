def add_remaining_challenges(add,loc):
    add(r"^nw(?: |$)|^nuclear winter|^survival mode\b",
        "This challenge belongs to a discontinued game mode. It is unavailable in Adventure.")
    add(r"^unused$|^nonplayerfacing challenge$|^challenge notused|^hidden challenge",
        "This is an internal or retired objective. If the game displays a parent challenge, use its visible objectives.")
    add(r"^complete a week [12] .*challenge|^complete a week [12] challenge",
        "Open the limited-time event's Challenges tab. Finish a listed challenge for the specified week while it is active.")
    for name,place in {
        "blood eagles":"The Kill Box","cultists":"Point Pleasant","lost":"Dark Hollow Manor",
        "mole miners":"Blackwater Mine","robots":"RobCo Research Center","rust raiders":"The Rust Kingdom",
        "scorched":"Morgantown Airport","super mutants":"West Tek Research Center"
    }.items():
        add("^"+name+"$","Find the named faction. Apply the weapon, conditions or outfit from its parent challenge.",loc(place))
    add(r"^(communists|fanatics)$","Check the parent challenge for the location, enemy variant and any expedition requirements.")
    add(r"^glowing ambusher$|^catch.*glowing ambusher","Fish in the Ash Heap. Try Lake Reynolds in a radstorm with Improved Bait.",loc("Lake Reynolds"))
    add(r"^pick .*ash roses?","Use the fire escapes in Lewisburg to reach the rooftop gardens and harvest Ash Rose.",loc("Lewisburg"))
    add(r"^pick .*strangler blooms?","Search the river west of Dyer Chemical around roots. Look for an actual Strangler Bloom rather than a plain pod.",loc("Dyer Chemical"))
    add(r"^pick .*rhododendron","Search the Lewisburg rooftop gardens for Rhododendron.",loc("Lewisburg"))
    add(r"^nuka connoisseur","Drink the named flavor from Pip-Boy > Food and Drink. Check vending machines and vendors for that specific flavor.")
    add(r"^lifestyle","Expand this challenge for its requirements. Use the specified faction outfit, mutation or behavior for each unchecked step.")
    add(r"stat greater than|^have an? .* stat","Review the specified SPECIAL stat in the Pip-Boy. Raise it through your loadout and check the challenge counter.")
    add(r"^read .*magaizines|^read .*manual","Find and use the exact issue in Pip-Boy > Aid. Check the challenge list for issues that still count.")
    add(r"^shoot .*syringer","Bring a Syringer and Syringer Ammo. Identify the named target in V.A.T.S. and land a hit with the Syringer.")
    add(r"^melt robots with a flamer","Bring a Flamer and Fuel. Identify a robot and defeat it with the requested weapon.",loc("RobCo Research Center"))
    add(r"^exterminate critters with farm tools","Equip the requested farm tool and defeat eligible critters. Check the parent objective for permitted tools or enemies.")
    add(r"^hunt rabbits|^hunt the mothman","Check the named target in the relevant enemy map page. Search nearby spawn areas and confirm it with V.A.T.S.")
    add(r"^summer camp.*backpack","Use an Armor Workbench. Select your backpack, then apply an eligible mod.")
    add(r"^storm.*workshop","Equip the specified backpack, then clear and claim an available workshop from its bench.")
    add(r"^solve a nuke launch code","Track the appropriate silo mission. Use a Nuclear Keycard and the active code for that silo, then follow the launch objectives.")
    add(r"^start a fire.*oil trap","Find the oil trap in the active quest or event. Follow its native objective and use the requested ignition prompt.")
    add(r"^prepare a feast","Use a Cooking Station and make the food shown in the parent objective. Check off the required dishes.")
    add(r"^scavenge appalachia|^mix it up|^hit rock bottom|^get smashed|^set the world on fire|^test of might",
        "Open the expanded challenge checklist. Complete each unchecked requirement before changing your loadout or location.")
