def add_specific_challenges(add,loc,white):
    fishing = {
        "Ash Heap":(["ashen ambusher","deathjaw","sooty sawgill"],"Lake Reynolds"),
        "Cranberry Bog":(["blisterfish","bog lurker","bog sawgill"],"Quarry X3"),
        "Forest":(["bloodwhisker","kanawha piranha","timber sawgill"],"Ohio River Adventures"),
        "Mire":(["gulpy","spikesnapper","muddy sawgill"],"Fisherman's Rest"),
        "Savage Divide":(["armored spinefish","spinefish","leatherback","alpine sawgill"],"Lake Eloise"),
        "Toxic Valley":(["potbelly kelt","purple radpole","noxious sawgill"],"Toxic Dried Lakebed"),
        "Skyline Valley":(["bluefin zapper","stormswimmer","static sawgill"],"Three Ponds"),
        "Burning Springs":(["brahfin","withered radeye","rusty sawgill"],"Tycoon Lake"),
    }
    for region,(species,stop) in fishing.items():
        fish=r"^(?:(?:catch|reel in) (?:\d+ |an? |the )?)?(?:glowing )?(?:"+"|".join(species)+r")\b"
        add(fish, "Fish in "+region+". Improved Bait helps with uncommon fish; for Glowing Fish, try radstorm or nuke weather.",loc(stop))
        add(r"^catch.*fish.*\b(?:in|around) (?:the )?"+region.lower()+r"\b",
            "Find water deep enough for the Fish prompt in "+region+". Use Common Bait for generic catches.",loc(stop))
    add(r"learn how to fish|casting off|big fish in a small pond","Talk to Captain Raymond and The Fisherman. Finish Casting Off to unlock fishing.",loc("Fisherman's Rest"))
    add(r"^organ grinder$|^catch.*organ grinder","Use Improved or Superb Bait at the water inside Organ Cave.",loc("Organ Cave North"))
    add(r"^ryl tkannoth|^catch.*ryl tkannoth","Use Improved or Superb Bait at Big Maw.",loc("Big Maw"))
    add(r"^wavy willard$|^catch.*wavy willard","Use Improved or Superb Bait at the Water Park's fishable water.",loc("Wavy Willard's Water Park"))
    add(r"\baxolotl\b","Check the monthly axolotl and its two regions. Use Improved or Superb Bait and try rain or nuke weather.")
    add(r"\b(bog sucker|fern skipper|fernskipper|fester koi|orange overseer|any (fall|summer|winter|spring) fish)\b","This catch depends on the seasonal fish rotation. Check the named season and cast in an eligible region.")
    add(r"^(yellow bullhead|redbelly|walleye|ridge trout|sunscream|chain pickerel|brook silverside|smoky salmon)$",
        "Use Common Bait in suitable water. Try clear weather for generic fish.")
    add(r"gleaming depths|en06 guardian|drill complex|enclave research lab|vulcan research lab|ultracite terror",
        "Enter the Gleaming Depths raid in the Ash Heap with a team. Check the encounter objective and prepare gear before entering.",loc("Gleaming Depths"))
    add(r"vault (94|96)","Check the objective's availability and required difficulty. Legacy Vault Raid objectives do not count as a modern Daily Op.")
    add(r"conduit.*encryptid","Join Encryptid at the Pylon Ambush Site. Activate a pylon when prompted and stay alive while your team takes down the Imposter.",loc("Pylon Ambush Site"))
    add(r"deal.*critical hit|critical hits in vats","Use V.A.T.S. and land hits to fill the crit meter. Use the critical-hit key, then fire at the required target.")
    add(r"rank up.*perk card|fully rank up","Open Perks. Combine duplicate cards of the named perk or SPECIAL category until the required rank.")
    add(r"cure addictions","Use Addictol or another item that explicitly cures addictions. Check Pip-Boy > Effects for an active addiction first.")
    add(r"smelt .* ore","Bring the named ore and Waste Acid. Use a Chemistry Station and pick the Smelting recipe.",white)
    add(r"cannibalize corpses","Equip Cannibal. Aim at an eligible corpse and choose Eat before the corpse disappears.")
    add(r"milk.*brahmin","Approach a live Brahmin and use the Milk prompt. Try another Brahmin if this one kicks or gives no milk.",loc("Flatwoods"))
    add(r"give out candy|trick or treat|candy bowl","During the Halloween event, stock your Spooky Candy Bowl with Mystery Candy or take candy from another player's bowl, as requested.")
    add(r"feed a (cat|dog)|have a (cat|dog) perform a trick|^(cat|dog) get to know",
        "Activate the named pet in Pip-Boy > Pets, then use its Interact prompt and the Feed or Command option. Check the daily limit.")
    add(r"^join a (group|team)|^while naked and in a group","Open Social and join a public team. Apply any clothing condition before doing the required action.")
    add(r"^buiild|^light up a workshop","Use Build Mode at the stated CAMP or claimed workshop, and choose the named build category.")
    add(r"^pick .*flowers?$|^pick .*(blossom|bloodleaf|thistle)|gather flora","Look for the specific unharvested plant and use the Harvest prompt. Use the flora page in the Dailies and Weeklies map book.")
    add(r"^play .*instrument|^play (an? )?(bass|snare drum|acoustic guitar)","Use the instrument's Play prompt and wait for the counter to update.")
    add(r"athletic course","Find the course start and follow the marked gates in order. Restart if you miss a checkpoint.")
    add(r"whitespring refuge.*encounter|encounter.*whitespring refuge","Enter the Refuge and talk to the NPC with the active random encounter. Finish the encounter before leaving.",loc("The Whitespring Resort"))
    add(r"log in at|sign in at|take the junior roboticist tour|blow the whistle","Go to the named place and use the terminal or interact prompt for that specific objective.")
    add(r"^chew.*bubblegum|^take a chem|^utilize stealth boys|health restored.*consuming|restore health.*consuming",
        "Use the named item from Pip-Boy > Aid or Food and Drink. For a healing objective, take it while health is below maximum.")
    add(r"simultaneously.*workshops|^loot chests|^travel on foot","Check the counter after each applicable action. For travel challenges, move on foot under the stated outfit or effects.")
