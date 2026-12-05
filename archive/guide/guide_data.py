from collections import Counter
import json
import os
from pathlib import Path
import unicodedata
from PIL import Image

root=Path(__file__).parent
temp=root.parent
def norm(name):
    key=''.join(c for c in unicodedata.normalize("NFKD",name).casefold() if c.isalnum())
    return key.removeprefix('the')
locations={}
for item in json.loads((temp/'f76-map-locations.json').read_text(encoding="utf-8-sig")):
    if item['n']=='Fissure Site':
        continue
    locations[norm(item['n'])]={'Name':item['n'],'X':item['x'],'Y':item['y']}
lookup={v['Name']:v for v in locations.values()}

def stop(name,detail='Check around the named marker.',caption=None,count=0):
    entry=locations[norm(name)]
    return dict(entry,Label=caption or entry['Name'],Detail=detail,Count=count)
def route(*places):
    return [stop(spot) if isinstance(spot,str) else stop(*spot) for spot in places]

enemy_page='https://fo76challenges.com/guides/enemies'
targets=[]
def add(name,kind,notes,pages,stops,source=enemy_page,key=None):
    assert stops
    targets.append({'Id':key or norm(name),'Name':name,'Kind':kind,'Guide':notes,'Atlas':pages,
                    'Stops':stops,'Source':source})
def enemy(name,page,*places,notes='Use the pinned area, then press Q for the normal V.A.T.S. target highlight.'):
    add(name,'Enemy',notes,f'Dailies and Weeklies / page {page}',route(*places))

add('Mirelurk Eggs','Collectible',
    'Look for pale lime eggs on their original models. Move along the shallow shoreline or inside the named cave. Some eggs hatch instead of counting. Check off the stop to advance.',
    'Dailies and Weeklies / page 06',[
    stop('Highland Marsh','Search nests along the marsh pools and shoreline. Adults and a queen can be nearby.',count=18),
    stop("Mire's Eye","Enter the cave and check the water and the area around the queen's carcass.",count=11),
    stop('Ohio River Adventures','Walk south along the riverbank from the dock and inspect the clutches. The pin is the fast-travel anchor.',count=13),
    stop('Hemlock Springs Dump','Search eggs in and around the dump.',count=14),
    stop('Grafton Dam','Search inside the dam. Check the lower level and the large red pipe.',count=3),
    stop('Abandoned Convoy','Search the convoy area for the small clutch.',count=3)],
    'https://www.falloutbuilds.com/fo76/map/resources/mirelurk-egg/','eggs')

camera=route(
    ('Beckley Mine Exhibit','If the quest marker lands here, follow it into the Beckley workshop area.'),
    ('Camden Park','If the marker points here, follow it at the amusement park.'),
    ('Colonel Kelly Monument','Check the uphill steps and seating near the monument.'),
    ('The Giant Teapot','Use the exact quest marker near the teapot.'),
    ('Kanawha Nuka-Cola Plant','Bethesda lists the lobby. Use the marked entrance.'),
    ('Landview Lighthouse','Follow the marker at the lighthouse.'),
    ('Miners Monument','Follow the marker around the memorial.'),
    ('Ohio River Adventures','Check the dock when the quest marker lands here.'),
    ('Palace of the Winding Path','Use the quest marker at the palace.'),
    ('Philippi Battlefield Cemetery','Search the marked spot at the cemetery.'),
    ('Point Pleasant','Check the quest marker in town or by the Mothman Museum.'),
    ('Tyler County Fairgrounds','Look at the rows of seats by the stage when the marker points here.'),
    ('Uncanny Caverns','Follow the quest marker at the caverns.'),
    ("Wavy Willard's Water Park",'Start by checking the parking lot and its cars.'))
add('ProSnap Deluxe Camera','Quest',
    'At your C.A.M.P. use My Personal Terminal > Automated Alerts > Suspicious Person > Download Coordinates. If the task is hidden, track it in Pip-Boy > Data > Miscellaneous. Follow its live marker and loot the Broken ProSnap Deluxe Camera. Then choose the tourist location below and switch to the nearest Tinker bench.',
    'Quests / page 11',camera,'https://help.bethesda.net/app/answers/detail/a_id/46325/','camera')
bench_data={
    'Flatwoods':'Check the Responders settlement work area.',
    'The Whitespring Resort':"Free travel when available. Choose the Mall and find Artisans' Corner for all bench types.",
    'Nuka-World On Tour':'Use the public crafting area near the service tents.',
    'Foundation':'Use the work area in the Settler settlement.',
    'The Crater':'Look in the core or work area.',
    'Watoga Station':'Check the station work area beside the vendor.',
    'Highway Town':'Check the settlement work area and interior.',
    "Fisherman's Rest":'Look around the fishing settlement.',
    'Point Pleasant':'Check work areas in town. Nearby cultists can be hostile.',
    'Anchor Farm':'Check the farm buildings.',
    'Grafton Station':'Check the railway station bench area.',
    'Grafton Dam':'Check inside the marked installation.',
    'Grafton Steel':'Check the facilities. There can be Super Mutants.',
    'Eastern Regional Penitentiary':'Look near the workshop areas. The compound can be hostile.',
    'Palace of the Winding Path':'Search the palace work areas.',
    'Fort Atlas':'Check the Brotherhood facility inside.',
    'Fort Defiance':'The source lists an interior workshop. Some access is quest-dependent.',
    'Garrahan Mining Headquarters':'Check the interior workshop.',
    'Braxson\'s Quality Medical Supplies':'Check the work area near the fast-travel anchor.',
    'Berkeley Springs Station':'Check the station work area.',
    'Overseer\'s Home':'Check the safe interior and surrounding work area.',
    'Crimson Prospect':'Check the camp workshop. The area may be hostile.',
    'Morgantown Airport':'Check inside the terminal.',
    'Billings Homestead':'Check around the main farmwork buildings.',
    'The Rusty Pick':'Check inside the building.',
    'Blackwater Mine':'Check the work areas near the mine.',
    'Camp Venture':'Check the camp workshop. Watch for enemies.',
    'Gulper Lagoon':'Check around the lagoon installations.',
    'Hemlock Holes':'Check near the clubhouse area.',
    'Dolly Sods Wilderness':'Check around the cabin.',
    'High Knob Lookout':'Check the nearby work area.',
    'Gilman Lumber Mill':'Check the mill facilities.',
    'Big Bend Tunnel West':'Check the work area at the western end.',
    'Grafton':'Check the town workshops or the pawn shop interior.',
    'Arktos Pharma':'Check the pharma complex workshop areas.',
    'Federal Disposal Field HZ-21':'Check the workshop facilities. A claimed workshop can involve PvP.',
    'Abandoned Bog Town':'Check the workshop facilities. A claimed workshop can involve PvP.',
    'Athens':'Check the nearby town work area.',
    'Ash Cave':'Check the work area at the site.',
    'Solomon\'s Pond':'Check the work area at the house.',
    'Emmett Mountain Disposal Site':'Look inside the disposal site.',
    'Harpers Ferry Tunnel':'Look inside the tunnel installation.',
    'Riverside Manor':'Check the interior work area. Some access is quest-dependent.',
    'Raleigh Clay\'s Bunker':'Find the bench in the bunker.',
    'Ransacked Bunker':'Check the bunker work area.',
    'Lewisburg':'Check inside Van Lowe Taxidermy.',
    'Cow Spots Creamery':'Look near the creamery buildings.',
    'Bram Quarry':'Check the facilities at the quarry.',
}
bench_data['Brim Quarry']=bench_data.pop('Bram Quarry')
benches=[stop(key,value) for key,value in bench_data.items()]
add("Tinker's Workbench",'Service',
    "Select your current landmark for nearby named bench locations. For camera crafting, open the Camera category and craft both the ProSnap Deluxe Camera and Camera Film. Whitespring Mall's Artisans' Corner is a dependable fallback.",
    'Weapons / pages 11–14',benches,'https://gamesomg.com/fallout-76-map/','bench')

enemy('Super Mutants','04',('West Tek Research Center','Try the research center interior or exterior.'),'Huntersville','Grafton Steel','Eastern Regional Penitentiary','Wade Airport','Abandoned Bog Town')
enemy('Mirelurks','05',('Highland Marsh','Check the pools and egg nests near the shore.'),'Ohio River Adventures','Toxic Dried Lakebed','Spruce Knob Lake','Quarry X3')
enemy('Mirelurk Queen','05','Highland Marsh',"Mac's Farm",'Spruce Knob Lake','Sunrise Field','Quarry X3')
enemy('Mirelurk King','05','Lake Reynolds','Spruce Knob Lake')
enemy('Mirelurk Hunter','05',('Highland Marsh','Check the Mirelurk-heavy marsh. Spawn variants can rotate.'),'Quarry X3','Spruce Knob Lake',notes='Watch the exact enemy name in V.A.T.S. Individual Mirelurk variants can rotate.')
enemy('Scorched','07','Morgantown Airport','Camden Park','Helvetia',"Wavy Willard's Water Park","Bolton Greens",'Valley Galleria')
enemy('Scorchbeasts','07','Fissure Site Prime','Glassed Cavern','Fort Defiance',notes='Try fissures and flyover areas. The Scorchbeast Queen needs a live Scorched Earth event.')
enemy('Feral Ghouls','08',('The Whitespring Golf Club','Enter the golf clubhouse.'),'The Burrows North','Charleston Capitol Building')
enemy('Glowing Ones','08','Solomon\'s Pond','Garrahan Estate','Vault 94','Blackwater Mine',notes='Glowing variants can rotate. For groups, watch for Radiation Rumble at Emmett Mountain Disposal Site.')
enemy('Lost','08','Dark Hollow Manor','Shining Creek Cavern','Vault 63')
enemy('Mole Miners','08','Welch','Blackwater Mine','Mount Blair Trainyard','The Burning Mine','Monongah')
enemy('Blood Eagles','09','The Kill Box',"Dagger's Den",'Rollins Labor Camp','High Knob Lookout')
enemy('Cultists','09','Point Pleasant','Clancy Manor','Lucky Hole Mine','Kanawha County Cemetery')
enemy('Mutant Hounds','09','Huntersville','Crevasse Dam','West Tek Research Center',"The General's Steakhouse")
enemy('Robots','10','RobCo Research Center','AMS Corporate Headquarters','Vault-Tec Agricultural Research Center','Survey Camp Alpha','Charleston Trainyard')
enemy('Assaultrons','10','AMS Corporate Headquarters','Survey Camp Alpha','Watoga Station')
enemy('Sentry Bots','10','RobCo Research Center','98 NAR Regional')
enemy('Eyebots','10','RobCo Research Center','Watoga Station','AMS Corporate Headquarters','98 NAR Regional')
enemy('Liberators','10','Charleston Trainyard',"Mama Dolce's Food Processing")
enemy('Deathclaws','11','Deathclaw Island','Abandoned Waste Dump','Hopewell Cave','Thunder Mountain Substation TM-02')
enemy('Wendigos','11',('Wendigo Cave','Go deep enough into the cave to reach the Wendigo.'),"Freddy Fear's House of Scares",'Transmission Station 1AT-U03')
enemy('Snallygasters','11',"Toxic Larry's Meat 'n Go",'Flooded Trainyard','Hemlock Holes')
enemy('Yao Guai','11','Dolly Sods Wilderness','Mountainside Bed & Breakfast','Monongah Overlook')
enemy('Grafton Monster','11','Charleston Trainyard','Hemlock Holes','Grafton',notes='Look along the tracks at Charleston Trainyard. The Grafton Day activity is a separate alternative.')
enemy('Blue Devil','11','Middle Mountain Pitstop',notes='The Blue Devil is the boss of Safe and Sound. Wait for the live event.')
enemy('Sheepsquatch','11','South River Bridge','The Freak Show','Arktos Pharma',notes='Can rotate at encounters. A Project Paradise boss or Free Range event can also count.')
enemy('Mothman','11','Transmission Station 1AT-U03','Point Pleasant',notes='Try the Enclave Research Facility. Point Pleasant hosts the seasonal Mothman Equinox.')
enemy('Honey Beasts','12',("Freddy Fear's House of Scares",'Look for the cave to the north.'),'Treetops','Middle Mountain Pitstop','South River Bridge')
enemy('Gulpers','12','Gulper Lagoon','Crevasse Dam',"Sunday Brothers' Cabin")
enemy('Anglers','12','Gnarled Shallows',notes='Search the shallow water around the marked area and check the exact enemy name in V.A.T.S.')
enemy('Cave Crickets','12',('Tanagra Town','Climb the tree path into the cave.'),'Carleton Mine','Shining Creek Cavern')
enemy('Stingwings','12','The Freak Show',"Bleeding Kate's Grindhouse",'Abraxodyne Chemical Power Substation')
enemy('Ticks','12',"Moonshiner's Shack",'Gilman Lumber Mill','Camp Adams')
enemy('Bloodbugs','12','Southhampton Estate','Ransacked Bunker','New River Gorge Bridge - East')
enemy('Bloatflies','12','New River Gorge Resort',"Freddy Fear's House of Scares",'World of Corn')
enemy('Ants','12','Watoga Underground','Thunder Mountain Substation TM-02','The Giant Teapot')
enemy('Radscorpions','12','Kiddie Corner Cabins','Carleton Mine','Tycoon Lake')
enemy('Mole Rats','12','Gauley Mine','Green Country Lodge','Hillfolk Hotdogs')
enemy('Radstags','12','Colonel Kelly Monument','Kiddie Corner Cabins','Toxic Dried Lakebed')
enemy('Dogs and Mongrels','12','Aaronholt Homestead','Green Country Lodge',"Overseer's Camp",'Philippi Battlefield Cemetery')
enemy('Brahmin','12','Flatwoods','The Wayward','Big Bend Tunnel East')
enemy('Radhogs','13',('Ash Cave','Look southwest toward the windmill.'),'Honey Well Apiary')
enemy('Rust Raiders','13','The Rust Kingdom','Abraxodyne Chemical Power Substation')
enemy('Burning Deathclaws','13','Dino Peaks Mini Golf','The Rust Kingdom')
enemy('Burning Radscorpions','13','Tycoon Lake','Jackson Junkyard','Railroad Service Yard','World of Corn')

add('Mutated Enemies','Activity','Open World Activity and join a Daily Op, or find a green DNA Public Event during the rotation. These are example event venues. Check the live marker.', 'Dailies and Weeklies / pages 02–03',route('Foundation Outpost',"Sunday Brothers' Cabin",'Blackwater Mine','Metal Dome','Fort Defiance'),'https://fo76challenges.com/challenge/kill-creature-mutated-enemy')
add('Burnt Books','Collectible','Search the north-end house in Summersville. Use an alternate stop if already looted.', 'Dailies and Weeklies / page 16',route(('Summersville','Search the house full of books at the northern end of town.')),'https://fo76challenges.com/challenge/collect-item-burnt-book')
add('Soap and Toilet Paper','Collectible','Whitespring Exterior is a practical first stop. Check tables and showers in the red brick service building.', 'Dailies and Weeklies / page 16',route(('The Whitespring Resort','Choose Exterior. Find the red brick building behind the resort.'),'Darling Sister\'s Lab','New River Gorge Bridge - East'),'https://fo76challenges.com/challenge/collect-item-soap')
add('Board Games','Collectible','Start in the upstairs recreation room at Whitespring or check one of the larger indoor spawns.', 'Dailies and Weeklies / page 16',route(('The Whitespring Resort','Search the second-floor recreation room.'),'Dark Hollow Manor','Pleasant Valley Cabins','Mysterious Cave'),'https://fo76challenges.com/challenge/collect-item-board-game')
add('Pre-War Money','Collectible','Look for Collision Course at the airport. The supply crate is awarded after completion.', 'Dailies and Weeklies / page 16',route(('Morgantown Airport','Finish Collision Course, then check the supply crate.')),'https://fo76challenges.com/challenge/collect-item-pre-war-money')
add('Teddy Bears','Collectible','Look at the Dross Toss stand at Camden Park.', 'Dailies and Weeklies / page 16',route(('Camden Park','Check the booth at Dross Toss.')),'https://fo76challenges.com/guides/items')
add('Mothman Eggs','Collectible','Look around cultist altars at Point Pleasant. During Equinox, live objectives can change which sites are active.', 'Dailies and Weeklies / page 16',route('Point Pleasant','Clancy Manor'),'https://fo76challenges.com/challenge/collect-item-mothman-eggs')
add('Chainsaw','Equipment','Look for the base weapon directly in the world. Check the next stop if another player already picked it up.', 'Weapons / page 02',route(('Metal Dome','Across the arena, up the ramp, inside the small metal shed.'),('Crimson Prospect','Check the southwest bus and the bottom metal shelf beside it.'),('Ranger District Office','Check the cabinet across from the cages in the barn.')),'https://fallout.fandom.com/wiki/Chainsaw_(Fallout_76)')

assert len(targets)>=48 and len(benches)>=40 and len(camera)==14
assert len({x['Id'] for x in targets})==len(targets)
for target in targets:
    assert len({s['Name'] for s in target['Stops']})==len(target['Stops']),target['Name']
    assert all(0<=s['X']<=4096 and 0<=s['Y']<=4096 for s in target['Stops'])
out={'Targets':targets,'Landmarks':sorted(lookup.values(),key=lambda x:x['Name'].casefold())}
(root/'guide-data.json').write_text(json.dumps(out,ensure_ascii=True),encoding='utf-8')
base=Image.open(temp/'f76-tzmap-base.png').convert('RGB')
assert base.width==base.height==4096
base.resize((880,880),Image.Resampling.LANCZOS).save(root/'guide-background.jpg',quality=84)
print('Verified',len(targets),'targets,',len(benches),'known workbench anchors,',len(camera),'tourist anchors and',len(lookup),'landmarks.')
