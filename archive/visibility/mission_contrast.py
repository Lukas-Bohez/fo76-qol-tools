import collections
import hashlib
import io
import json
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw
from scorched_visibility import DATA, read_archive

WORK=Path(__file__).parent
ENEMIES="AppalachiaEnemyContrast.ba2"
OBJECTS="AppalachiaMissionContrast.ba2"
HEADER=struct.Struct("<4sI4sIQ")
ENTRY=struct.Struct("<I4sIBBHHHBBBB")
CHUNK=struct.Struct("<QIIHHI")
FORMATS={71:8,72:8,74:16,75:16,77:16,78:16}
MISSION_MODELS={'textures/ammo/camera/camerafilm_d.dds',
    'textures/animobjects/pipboy/holotape01_d.dds',
    'textures/animobjects/pipboy/holotape01blue_d.dds',
    'textures/animobjects/pipboy/holotape01green_d.dds',
    'textures/animobjects/pipboy/holotape01red_d.dds',
    'textures/clothes/ring/weddingring_d.dds',
    'textures/dlc01/props/dlc01components_d.dds',
    'textures/dlc01/props/dlc01schematics_d.dds',
    'textures/dlc01/weapons/assaultronhead/assaultronheadgun_d.dds',
    'textures/dlc03/props/dlc03nuclearkey_d.dds',
    'textures/dlc03/setdressing/gardengnome/gardengnome02_d.dds',
    'textures/dlc04/props/dlc04mainframeunitcontrol_d.dds',
    'textures/gore/goresupermutanthead_d.dds',
    'textures/interface/note/dotmatrixpage01_d.dds',
    'textures/interface/note/note_classified01lowpoly_d.dds',
    'textures/interface/note/note_topsecretlowpoly_d.dds',
    'textures/interface/note/notelowpoly_d.dds',
    'textures/landscape/grass/mothmanegg_d.dds',
    'textures/landscape/plants/deadflower_d.dds',
    'textures/landscape/swamp/swampplant02flower_d.dds',
    'textures/props/abraxo_d.dds',
    'textures/props/abraxoclean_d.dds',
    'textures/props/abraxoindustrialgrade_d.dds',
    'textures/props/alientoy_d.dds',
    'textures/props/biomedicalscanner/biomedicalscanner_d.dds',
    'textures/props/bloodpack_d.dds',
    'textures/props/bloodpackempty02_d.dds',
    'textures/props/blowtorch_d.dds',
    'textures/props/bookstacks/bookstacks01_d.dds',
    'textures/props/bosdistresspulser/bosdistresspulser_d.dds',
    'textures/props/bosmagnet01_d.dds',
    'textures/props/bottlecap_d.dds',
    'textures/props/briefcasedetonator/briefcasedetonator01_d.dds',
    'textures/props/burntbook_d.dds',
    'textures/props/camdenparknametag/nametag_d.dds',
    'textures/props/cigar/ashtray_d.dds',
    'textures/props/cigar/cigarcarton_d.dds',
    'textures/props/commendation_d.dds',
    'textures/props/components/componentacid_d.dds',
    'textures/props/components/componentfiberglass_d.dds',
    'textures/props/decantercrystal_d.dds',
    'textures/props/diary/diary_02_d.dds',
    'textures/props/gascanister01_d.dds',
    'textures/props/generictoken_d.dds',
    'textures/props/grognak/paper_d.dds',
    'textures/props/holotag_d.dds',
    'textures/props/instr04document_d.dds',
    'textures/props/ivbag_d.dds',
    'textures/props/ladlespatulacookingoil_d.dds',
    'textures/props/locket01_d.dds',
    'textures/props/meat/meat_d.dds',
    'textures/props/mechanical_mcguffin/mechanical_mcguffin_01_d.dds',
    'textures/props/mechanical_mcguffin/mechanical_mcguffin_03_d.dds',
    'textures/props/mechanical_mcguffin/mechanical_mcguffin_04_d.dds',
    'textures/props/mechanical_mcguffin/mechanical_mcguffin_05_d.dds',
    'textures/props/modpartsbox/modcrate_d.dds',
    'textures/props/motherlodebeacon/motherlode_beacon_d.dds',
    'textures/props/ms19coolant_d.dds',
    'textures/props/mtnz12blackbox/mtnz12_blackbox01_d.dds',
    'textures/props/mtnz12blackbox/mtnz12_blackbox02_d.dds',
    'textures/props/newspaper01_d.dds',
    'textures/props/nuke_launchcard/nuke_launchcard_d.dds',
    'textures/props/psycho_d.dds',
    'textures/props/radio_jammer/radio_jammer_01_d.dds',
    'textures/props/radio_jammer/radio_jammer_d.dds',
    'textures/props/ratpoison_d.dds',
    'textures/props/robcocoin/robcocoin_d.dds',
    'textures/props/schematicpaper_d.dds',
    'textures/props/shotglass_d.dds',
    'textures/props/stealthboy01_d.dds',
    'textures/props/stealthboy02_d.dds',
    'textures/props/stealthboy03_d.dds',
    'textures/props/stimpack_d.dds',
    'textures/props/stuffedanimals/jangles01_d.dds',
    'textures/props/supermutantcure01_d.dds',
    'textures/props/superstimpack/superstimpak01_d.dds',
    'textures/props/trackerbracelet/trackerbracelet_d.dds',
    'textures/props/trackertube/trackertube_d.dds',
    'textures/props/transceiverobject/transceiverobjectsugargrove_d.dds',
    'textures/props/vacuumtube01_d.dds',
    'textures/props/vacuumtube_rs979/vacuumtube_rs979_d.dds',
    'textures/props/vials/fevviruscanister_d.dds',
    'textures/props/vials/strontium90_d.dds',
    'textures/props/vulturednasample/vulturednasample01_d.dds',
    'textures/setdressing/alarmclock/alarmclock01rare_d.dds',
    'textures/setdressing/backpack/backpack_d.dds',
    'textures/setdressing/bosradardish/bosradardish_d.dds',
    'textures/setdressing/buskiosk/bus_ticket_d.dds',
    'textures/setdressing/cardreader/keycards_d.dds',
    'textures/setdressing/chargen/chargentrophy01_d.dds',
    'textures/setdressing/circuitbreaker01_d.dds',
    'textures/setdressing/creepytoys/clown_d.dds',
    'textures/setdressing/foodandfoodware/deathclawomelette_d.dds',
    'textures/setdressing/foodandfoodware/radscorpionomelette_d.dds',
    'textures/setdressing/foodandfoodware/rottenvegetables01_d.dds',
    'textures/setdressing/foodandfoodware/salisburysteak_clean_d.dds',
    'textures/setdressing/ignitionreactor/ignitionreactorcore01_d.dds',
    'textures/setdressing/metaldeskfan01_d.dds',
    'textures/setdressing/office/folderpapers01_d.dds',
    'textures/setdressing/office/folderpapers02_d.dds',
    'textures/setdressing/office/officeboxpapers01_d.dds',
    'textures/setdressing/oldtimeassets/tincanisters03and04_d.dds',
    'textures/setdressing/playerhouseclutterclean/bottlelabels01_d.dds',
    'textures/setdressing/playerhouseclutterclean/vases/vase01dirty01_d.dds',
    'textures/setdressing/playerhouseclutterclean/vases/vase02dirty01_d.dds',
    'textures/setdressing/porcelaincoffeecup01_d.dds',
    'textures/setdressing/power/powerswitchbox01_d.dds',
    'textures/setdressing/prewaste/prewphotos01_d.dds',
    'textures/setdressing/quest/ms07metal_d.dds',
    'textures/setdressing/signaldecrypter/signaldecrypter01_d.dds',
    'textures/setdressing/storm_lostseveredhand/losthand_d.dds',
    'textures/setdressing/systemupgrademodule/systemupgrademodule_d.dds',
    'textures/setdressing/techbox/tech_box_red_d.dds',
    'textures/setdressing/v96/v96_gencanister/v96_gencanister01_d.dds',
    'textures/setdressing/vaultboybobbleheads/vaultboy_d.dds',
    'textures/setdressing/volatilematerialsbox/volatile_materials_box_d.dds',
    'textures/vehicles/airplane/flight_recorder01_d.dds',
    'textures/weapons/camera/camera_d.dds',
    'textures/weapons/remoteexplosives/remoteexplosives_detonator_d.dds'}

FAMILIES = {
    0: ("bloatfly","honeybeast","molerat","mosquito","radturkey","radpheasant","radroach","radscorpion",
        "radtoad","stingwing","tick","firefly","dlc04/cavecricket","dlc04/radant","dlc04/radrat",
        "dlc03/angler","dlc03/gulper","dlc03/hermit","dlc03/mutatedwolf","dlc03/thedeepone",
        "dlc03/toughmirelurk","dlc03/youguaighoul","dlc03/radstagghoul","dlc03/radchicken","dlc03/radrabbit",
        "mirelurk","mirelurkhunter","mirelurkking","mirelurkqueen","radstag","radhog","viciousdog",
        "fox","frog","opossum","radsquirrel","radbeaver","vulture","yaoguai","megasloth","floater"),
    1: ("alien","bluedevil","deathclaw","flatwoodsmonster","graftonmonster","jerseydevil","mothman",
        "ogua","scorchbeast","sheepsquatch","snallygaster","ultraciteabomination","wanamingo",
        "wendigo","wendigocolossus","zetaninvader","scorchtongue","gutpuker","stormboss"),
    2: ("supermutant","supermutantbehemoth","fevhound","feralghoul","dlc03/feralghoul","moleminer","storm_lost","trogg","scorched"),
    3: ("assaultron","protectron","sentrybot","eyebot","handy","nanny","zetandrone","dlc03/robobrain",
        "dlc04/botcolors","dlc04/misterhandy","turretfreestanding","turretmilitary","turretmounted","antiairturret","createabot","robots","pioneer"),
}
FAMILY_PALETTE = {name: index for index, families in FAMILIES.items() for name in families}

OBJECT_RULES = [
    (5,r"^textures/props/(quest/|genesamples/|deathclawegg/|mirelurkeggs/|bosfluxsensor/|vltatmospheresensor/|modusmemorycell/|frogjar/|militarycircuitboard/|lab/)"),
    (5,r"^textures/props/(keycard|keys_|camera|notelowpoly|noteripped|bosnotebook|radshield|chipboard|fuse_|boardgames76|blastradiusboardgame|soap/|comicsandmagazines/)"),
    (5,r"^textures/props/(clipboard|ducttape|typewriter|deskfan|microscope|magnifyingglass|toy|coffee|beerbottle|nukacola|shoppinglist|prewar|caps|ingredients|bottles|cooking/|foodandfoodware/)"),
    (5,r"^textures/props/(pitt[^/]*|genesample[^/]*|deathclaweggcase|lunchbox|nukadark|nukaorang|nukaquantum|honeycomb|teddybear/(teddy|teddybear))"),
    (5,r"^textures/(setdressing/(rtsv_assets/rtsv_braininjar_brainproject|robobrainquestitems|nukashine/nukashinepotionlabel_note|nukacolacranberry|pitt[^/]+/(union|container|object|supplies))|dlc03/setdressing/quest/fogcondensor/fogcondensor(canister|jug))"),
    (6,r"^textures/setdressing/(quest/(portableradar/|teleporter|libertyprimebomb|vaultsteel|suicidebomb)|enclaveholotapepanel/|burn_assets/burn_bountyboard/|ac_suspicioustrunk/)"),
    (7,r"^textures/(?:dlc03/)?landscape/plants/[^/]*(?:ashrose|bloodleaf|thistle|snaptail|firecracker|sootflower|cranberr|fungus|razorgrain|tato|gourd|strangler|fernflower|woodpile|melons|asterflower|rhododendron|feverblossom|prickeye)"),
]
OBJECT_MATCHERS=[(palette,re.compile(pattern)) for palette,pattern in OBJECT_RULES]
EXCLUDE=re.compile(r"gore|bloodspatter|meatcap|dismember|/corpse|/statue|/atx|_atx|/pet_|_worldpet|/vaulttecvan|operatorblood|_decals?|_fx_|_mask_|_glassmask")

def choose(name):
    if name in MISSION_MODELS:
        return OBJECTS,5,"Model-verified mission pickup"
    if not name.endswith("_d.dds") or EXCLUDE.search(name):
        return None
    parts=name.split("/")
    if len(parts)>=4 and parts[:2]==["textures","actors"]:
        family="/".join(parts[2:4]) if parts[2] in ("dlc03","dlc04") else parts[2]
        if family in FAMILY_PALETTE:
            return ENEMIES,FAMILY_PALETTE[family],family
    if re.match(r"^textures/(?:armor/(?:combatarmor/bloodeagle|trapperarmor_bloodeagle)/|actors/powerarmor/(?:fanaticspa|raider_bloodeagle)/)",name):
        return ENEMIES,4,"Faction equipment"
    if re.match(r"^textures/(?:clothes|armor)/[^/]*(?:mothmancultist|cultistrobe|cultistoutfit|rustraider|pittfanatic)[^/]*/",name):
        return ENEMIES,4,"Faction equipment"
    if name.startswith("textures/actors/brahmin/"):
        return OBJECTS,7,"Mission animal"
    for pal,match in OBJECT_MATCHERS:
        if match.search(name):
            return OBJECTS,pal,("Harvestable plant" if pal==7 else "Quest device" if pal==6 else "Mission pickup")
    return None

def records_for(path,names):
    if not names: return {}
    return read_archive(path,names)

def readexact(pipe,size):
    output=bytearray()
    while len(output)<size:
        buf=pipe.read(size-len(output))
        if not buf: raise RuntimeError("Color processor stopped before returning a texture")
        output.extend(buf)
    return bytes(output)

def sample_image(w,h,fmt,payload):
    size=max(1,(w+3)//4)*max(1,(h+3)//4)*FORMATS[fmt]
    head=bytearray(128)
    struct.pack_into("<4s7I",head,0,b"DDS ",124,0x81007,h,w,size,0,1)
    struct.pack_into("<II4s",head,76,32,4,b"DXT1" if FORMATS[fmt]==8 else b"DXT5" if fmt>=77 else b"DXT3")
    struct.pack_into("<I",head,108,0x1000)
    return Image.open(io.BytesIO(head+payload[:size])).convert("RGBA")

def pack(target,assets,excluded,processor="TextureContrast.exe"):
    result=WORK/target
    records=[]
    observed=collections.Counter()
    preview=Image.new("RGB",(760,184*14),(28,35,34))
    draw=ImageDraw.Draw(preview)
    rawbytes=0
    test_index=0
    process=subprocess.Popen([str(WORK/processor)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        reservation=HEADER.size+sum(ENTRY.size+CHUNK.size*len(record[1]) for _,_,record,_,_ in assets)
        with result.open("wb") as file:
            file.seek(reservation)
            for path,name,(record,chunks),palette,group in assets:
                entries=[]
                with path.open("rb") as source:
                    for offset,length,size,first,last,sentinel in chunks:
                        source.seek(offset)
                        blob=source.read(length or size)
                        original=zlib.decompress(blob) if length else blob
                        assert len(original)==size
                        rawbytes+=size
                        process.stdin.write(struct.pack("<iii",size,record[9],palette)+original)
                        process.stdin.flush()
                        changed=readexact(process.stdout,size)
                        if first==0 and test_index<14 and group not in observed:
                            before=sample_image(record[7],record[6],record[9],original)
                            after=sample_image(record[7],record[6],record[9],changed)
                            assert ImageChops.difference(before.getchannel("A"),after.getchannel("A")).getbbox() is None,name
                            for column,image in enumerate((before,after)):
                                image.thumbnail((282,157))
                                preview.paste(image,(column*300+12,test_index*184+9),image)
                            draw.text((611,test_index*184+66),group,fill="#f3efce")
                            test_index+=1
                        packed=zlib.compress(changed,3)
                        entries.append((file.tell(),len(packed),size,first,last,sentinel))
                        file.write(packed)
                observed[group]+=1
                records.append((record,entries,name))
                if len(records)%100==0: print(target,len(records),"/",len(assets),flush=True)
            names_at=file.tell()
            for _,_,name in records:
                encoded=name.encode("ascii")
                file.write(struct.pack("<H",len(encoded))+encoded)
            file.seek(0)
            file.write(HEADER.pack(b"BTDX",1,b"DX10",len(records),names_at))
            for record,entries,_ in records:
                file.write(ENTRY.pack(*record))
                for entry in entries: file.write(CHUNK.pack(*entry))
            assert file.tell()==reservation
    finally:
        process.stdin.close()
        if process.wait()!=0:
            raise RuntimeError("Texture conversion failed")
    names={x[2] for x in records}
    meta=read_archive(result,names)
    assert not (set(meta)&excluded)
    with result.open("rb") as f:
        for record,chunks in meta.values():
            assert record[9] in FORMATS
            for offset,packed,raw,*_ in chunks:
                f.seek(offset)
                assert len(zlib.decompress(f.read(packed)))==raw
    if test_index: preview.crop((0,0,760,test_index*184)).save(WORK/(target+".preview.jpg"),quality=90)
    print(target,len(meta),"textures",len(observed),"groups",round(result.stat().st_size/1048576,1),"MiB",flush=True)
    return {"textures":len(meta),"families":dict(observed),"uncompressed":rawbytes,
        "sha256":hashlib.file_digest(result.open("rb"),"sha256").hexdigest()}

def build():
    excluded=set()
    for name in ("AppalachiaVisibility.ba2","AppalachiaScorchedVisibility.ba2"):
        excluded |= read_archive(DATA/name)
    sources=sorted(DATA.glob("SeventySix - Textures*.ba2"))
    sources+=sorted(DATA.glob("SeventySix - *UpdateTextures*.ba2"))
    located={}
    for path in sources:
        for name in read_archive(path):
            if name in excluded: continue
            choice=choose(name)
            if choice: located[name]=(path,choice)
    grouped=collections.defaultdict(dict)
    for name,(path,choice) in located.items(): grouped[path][name]=choice
    assets=collections.defaultdict(list)
    skipped=[]
    for path,labels in grouped.items():
        for name,record in sorted(records_for(path,set(labels)).items()):
            target,palette,family=labels[name]
            if record[0][9] not in FORMATS:
                skipped.append((name,record[0][9]))
                continue
            assets[target].append((path,name,record,palette,family))
    print("Selected", {k:len(v) for k,v in assets.items()},"other formats",len(skipped),flush=True)
    for target in (ENEMIES,OBJECTS):
        assert len(assets[target])>=70
    audit=WORK/"mission-contrast-audit.json"
    if "--objects-only" in sys.argv:
        manifest=json.loads(audit.read_text(encoding="utf-8"))
        manifest[OBJECTS]=pack(OBJECTS,assets[OBJECTS],excluded)
    else:
        manifest={target:pack(target,assets[target],excluded) for target in (ENEMIES,OBJECTS)}
    available={name for _,name,_,_,_ in assets[OBJECTS]}
    missing=MISSION_MODELS-available
    manifest["verified_model_textures"]=sorted(MISSION_MODELS-missing)
    manifest["model_textures_not_packed"]=sorted(missing)
    if missing: print("Unpacked verified model textures",sorted(missing),flush=True)
    manifest["other_formats"]=skipped
    (WORK/"mission-contrast-audit.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")

if __name__=="__main__":
    build()
