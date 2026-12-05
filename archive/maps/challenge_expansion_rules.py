import json,re
from pathlib import Path
w=Path(__file__).parent
doc=json.loads((w/'guide-data.json').read_text(encoding='utf-8'))
landmarks={row['Name'].casefold():row for row in doc['Landmarks']}
def loc(name,hint=''):
    p=landmarks[name.casefold()]
    return [p['Name'],p['X'],p['Y'],hint]
rules=[]
def add(match,hint='',*stops):
    rules.append([match,hint,list(stops)])

white=loc('The Whitespring North Entrance')
highway=loc('Highway Town')
trading=loc('The Trading Post')
add(r'brain.*jar','Open Appalachia Guide > Skyline jars. Collect one jar, then follow the new Pip-Boy marker.',trading)
add(r'head hunt|grunt hunt|bount(y|ies)|bounty hunter','Use the bounty contact or board. Track the hunt and follow its live objective. For group or location checklists, expand the challenge in the native menu.')
add(r'scrap.*(glass|beakers?)|collect.*beakers?','Collect glass junk, then use Scrap Items at any workbench.',
    loc('Morgantown High School','Inside, check cafeteria tables and shelves for beer bottles and tall drinking glasses. Scrap them at any bench.'),
    loc('Transmission Station 1AT-U03','Search the lab for beakers, test tubes and glass junk. Scrap them at any bench.'),
    loc('AVR Medical Center','Look on lab counters and shelves for beakers or bottles. Scrap them at any bench.'))
add(r'scrap.*acid','Collect Abraxo Cleaner, then use Scrap Items at any workbench.',
    loc('Morgantown High School','Check rooms and shelves for Abraxo Cleaner, then scrap it at a bench.'),
    loc('Tanagra Town','Climb the giant tree, enter the cave and loot Waste Acid from Cave Crickets.'))
add(r'(kill|destroy|cripple).*insect','Bring any weapon required by the challenge.',
    loc('Aaronholt Homestead','Search the crop field and roadside for insects. Keep the required weapon equipped.'),
    loc('Tanagra Town','Climb the giant tree and enter the cave near its top for Cave Crickets.'))
add(r'cripple.*human','Use V.A.T.S. with Concentrated Fire, pick the requested body part and use a low-damage weapon if the target dies first.',
    loc('The Kill Box','Target Blood Eagles; aim at the exact limb or head in the challenge.'),
    loc('Rollins Labor Camp','Target Blood Eagles; aim at the exact limb or head in the challenge.'))
add(r'pre war food|prewar food','Look for boxed or canned food. Leave it unopened until the collect counter updates.',
    loc("Mama Dolce's Food Processing",'Search shelves and containers. If Feed the People is active, complete it for Canned Meat Stew.'),
    loc('Valley Galleria','Check the shops, food court and containers for packaged pre-war food.'))
add(r'craft.*bulk','Use the Tinker Workbench at Artisans’ Corner > Bulk. Bring the raw component and plastic.',white)
from remaining_challenges import add_remaining_challenges
add_remaining_challenges(add,loc)
from specific_challenges import add_specific_challenges
add_specific_challenges(add,loc,white)
add(r'drink.*purified water|collect.*purified water','Check Aid/Drinks in your Pip-Boy, your CAMP purifier or a teammate’s unlocked purifier.')
add(r'build|deploy.*c a m p|deploy.*camp|place.*workshop','Open Build Mode at your C.A.M.P. or claimed workshop. If the task names a Shelter, build inside it.')
add(r'gold star|complete.*(daily|weekly).*challenge','Finish the required number of other tasks in the matching Challenges tab. Press K again to pick another.')
add(r'complete.*quest.*event','Open Pip-Boy > Data to track a quest in the named region, or choose an active event in that region from World Activity.')
add(r'^(epic )?complete.*(daily op|daily operation)','Open World Activity > Daily Ops. Wear the equipment and join the team specified by the challenge.')
add(r'^(epic )?expeditions|complete.*expedition','Find the Expeditions entry on the map, then start or join the named expedition. Do the optional objectives if the challenge requires them.')
add(r'complete.*(event|activity)|mutated (event|creature)|infestation','Open World Activity on the map. Join an active event of the required kind or region. Use the live event marker.')
add(r'pet.*heal|heal.*pet','Use the pet’s interact prompt when hurt or downed. For a required species, activate it in Pip-Boy > Pets first.')
add(r'pet.*(kill|hostil)|kill.*pet','Activate the required pet in Pip-Boy > Pets. Let the pet deliver the kill if the challenge says the pet must kill.')
add(r'pet|radhog','Use Pip-Boy > Pets to activate the named pet before doing the task. Bring the required bait for fishing or collect flux inside an active blast zone.')
add(r'photomode','Go outside in the named region. Open the map and use Photomode. Check the challenge after each shot.')
add(r'(take|photograph).*(picture|photo)|^photograph','Equip the required camera or open Photomode, as specified. In camera challenges, wait for the requested subject’s name in the viewfinder.')
add(r'collect.*caps|collect.*bottlecap','Loot humanoids, cap stashes and event rewards in the named region. Check the counter before changing server.')
add(r'brew.*(tea|drink)|^brew','Use the cooking recipes for tea or the Brewing Station for alcohol. Make the named drink or check the challenge’s list of eligible recipes.')
add(r'learn.*(recipe|plan)','Open your Pip-Boy’s Notes, read an unlearned plan or recipe, and check the counter.')
add(r'diseases?|contract','Check the challenge’s sublist for missing diseases. Use the corresponding hazard, diseased creature or food, then check progress.')
add(r'harvest|collect wood','Use the Harvest or Gather prompt on plants or fallen logs. Expand the challenge for the missing species; nuked flora requires a blast zone.')
add(r'claim.*workshop','Look for an unclaimed workshop on the map. Clear the enemies, then claim it at the workshop bench. Workshops can involve PvP.')
add(r'friend|revive.*player|while in a group|while on a team','Use Social to add a friend or join a public team. For revives, wait for a teammate to go down and use the revive prompt.')
add(r'gain xp|level up|reach level|explore appalachia','Play events or clear enemies. For playtime challenges, count eligible time in Adventure.')
add(r'craft|scrap|^mod |^repair |^apply','Bring the named gear or components and use a matching station at Artisans’ Corner. Your CAMP bench works too.',white)
add(r'holotape games','Expand the challenge for missing titles, then check terminals and holotapes. The built-in Pip-Boy games are individual titles.')
add(r'magazine|astoundingly awesome|backwoodsman|grognak|tesla science','Search magazine spawn points; check that the issue is the one your challenge still needs.',
    loc('Tyler County Fairgrounds','Check counters and display shelves at the fairgrounds. Magazine spawns may be empty.'),
    loc('Pleasant Valley Ski Resort','Check the lodge and cabins for magazine spawns. Issues are random.'))
add(r'daily quest','Open Pip-Boy > Data > Daily. Track a daily quest you still need, then follow its live marker.')
add(r'complete.*quest|chapter|story|^finish ','Expand the challenge for its requirements. Track the matching quest under Pip-Boy > Data and follow its objectives.')
add(r'explore.*burning springs','Open the challenge checklist, then discover the marked locations in Burning Springs.',highway)
add(r'discover|^visit |explore','Expand the checklist for missing locations. Select the corresponding region in the in-game guide and approach each site until it is discovered.')
add(r'^(drink|eat|consume|use) ','Check the exact item and any region or gear requirement in the title. Use it from the correct Pip-Boy tab.')
add(r'^(catch|reel|fish)','Equip a rod and bait at fishable water. Match the region, weather, bait and pet specified in the challenge.')
add(r'kill|destroy|cripple|deal damage','Check the exact enemy, weapon and region in the task. Use Dailies and Weeklies in the map books to find the enemy; use V.A.T.S. to identify it.')
add(r'axolotl|^any .* fish|sawgill|spinefish|chain pickerel|glowing fish','Use a fishing spot in the requested region and the matching bait. For an axolotl, check the current monthly rotation and required region.')
add(r'cook|boil water|ferment|meal','Use a Cooking Station at your CAMP or the right recipe station. Read the required recipe and bring the listed ingredients.',white)
add(r'sell |buy |vendor|trade ','Use the named vendor or player vendor. Check the rules for the category or eligible item first.')
add(r'lockpick|pick .*lock|pick locks|hack ','Bring the required lockpicking or hacking rank. Master Infiltrator can help. Look for an owned lock only if you intend any resulting Wanted status.')
add(r'equip|wearing|under the effects','Equip the required outfit or effect first, then repeat the exact action in the title and check the counter.')
add(r'reload|weapon.*condition|deal .*damage|damage.*(with|to)','Check the required weapon or damage type, then test on one valid enemy and confirm progress.')
add(r'^launch|^nuke|blast zone|collect.*flux','Track the appropriate silo mission and follow its objectives, or join an existing blast zone if only collection is required.')
add(r'poss(um|um:)|tadpole|pioneer scout|pass.*exam','Check the badge or test under Challenges. Use the Pioneer Scout camp terminal for knowledge exams and follow the named practical route.',loc('Pioneer Scout Camp'))
add(r'clear |defeat |win |^finish','Track the named mission or event. Match any difficulty, location or team requirement in the title.')
add(r'plant|decorate|build|repair.*camp|^place ','Use Build Mode at the stated CAMP, Workshop or Shelter and choose the named build category.')
add(r'claim |purchase','Open the named reward screen or map activity and check its requirements before claiming.')
add(r'complete.*challenges|^complete activities|^complete challenges','Open the named category or event challenge and complete the unchecked objectives listed there.')
add(r'^(at |go to |find the site)','Follow the area named in the challenge. Where a physical landmark is recognized, the map pins that landmark.')
add(r'collect|^find |pick up|acquire|retrieve','Check the required item and open the relevant category in the Appalachia Guide. Expand the native challenge when it has a checklist.')
fallback='Open Challenges and select this row to read its conditions or missing subgoals. Track any named quest in Pip-Boy > Data.'
titles=[row['title'] for row in json.loads((w/'installed-challenge-catalog.json').read_text(encoding='utf-8')) if row['title']]
assert all(0<=p[1]<=4096 and 0<=p[2]<=4096 for _,_,stops in rules for p in stops)
(w/'challenge-expansion-rules.json').write_text(json.dumps(rules,ensure_ascii=True,separators=(',',':')),encoding='ascii')
print('Rules',len(rules),'matching',sum(any(re.search(pattern,t,re.I) for pattern,*_ in rules) for t in titles),'of',len(titles),'catalog records with English titles, before existing spawn rules and general guidance.')
