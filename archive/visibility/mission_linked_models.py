import collections
import json
import mmap
import re
import struct
import zlib
from pathlib import Path
from loot_names import DATA, localized

WORK=Path(__file__).parent
RECORD=struct.Struct("<4sIIIII")
FIELD=struct.Struct("<4sH")
UINT=struct.Struct("<I")
ITEMS={b"MISC",b"KEYM",b"NOTE",b"BOOK",b"ALCH",b"INGR"}
INTERACTION={b"ACTI",b"CONT",b"TERM",b"DOOR"}
MATCH=re.compile(r"questitem|questobject|quest(?:pickup|collect|ingredient|sample|key|clue)|evidence|samples?|researchdata|"
                 r"accesscard|accesskey|keycard|biometric|transponder|prosnap|holotape|vacuumtube|"
                 r"mirelurkegg|deathclawegg|mothmanegg|bounty(?:poster|clue|token)|braininjar|"
                 r"spookycandy|presents|mutatedpartypack|expedition.*(?:cargo|cache|supplies)",re.I)

def walk(mm,lo,hi,kinds):
    while lo<hi:
        tag,size,flags,form,_,_=RECORD.unpack_from(mm,lo)
        pos=lo+RECORD.size
        if tag==b"GRUP":
            assert lo+size<=hi
            yield from walk(mm,pos,lo+size,kinds)
            lo+=size
        else:
            assert pos+size<=hi
            if tag in kinds:
                yield tag,form,flags,pos,size
            lo=pos+size

def read(mm,flags,pos,size):
    return zlib.decompress(mm[pos+4:pos+size]) if flags&0x40000 else mm[pos:pos+size]

def fields(body):
    pos=0
    extended=None
    while pos+6<=len(body):
        tag,length=FIELD.unpack_from(body,pos)
        pos+=6
        if extended is not None:
            length,extended=extended,None
        if tag==b"XXXX" and length==4:
            extended=UINT.unpack_from(body,pos)[0]
        elif pos+length<=len(body):
            yield tag,body[pos:pos+length]
        pos+=length

def clean(value):
    return value.split(b"\0",1)[0].decode("utf-8","replace")

def collect():
    esm=DATA/"SeventySix.esm"
    languages=localized()
    forced=collections.defaultdict(set)
    direct=collections.defaultdict(set)
    items={}
    quest_count=0
    counts=collections.Counter()
    with esm.open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:
        for tag,form,flags,pos,size in walk(mm,0,len(mm),ITEMS|INTERACTION|{b"QUST"}):
            parts=list(fields(read(mm,flags,pos,size)))
            data=dict(parts)
            edid=clean(data.get(b"EDID",b""))
            full=data.get(b"FULL",b"")
            title=languages.get(UINT.unpack(full)[0],"") if len(full)==4 else ""
            if tag==b"QUST":
                if not edid or re.match(r"zz|test|nw|qa|cut",edid,re.I): continue
                quest_count+=1
                for field,value in parts:
                    if field==b"ALFR" and len(value)==4:
                        forced[UINT.unpack(value)[0]].add(edid)
                    if field==b"ALCO" and len(value)>=4:
                        direct[UINT.unpack_from(value)[0]].add(edid)
            elif b"MODL" in data and edid and not re.match(r"zz|test|cut|atx_|cc0",edid,re.I):
                model=clean(data[b"MODL"]).replace("\\","/").lower()
                if not model.endswith(".nif"):continue
                model=model if model.startswith("meshes/") else "meshes/"+model
                items[form]=(tag,edid,title,model)
        print("Quest records",quest_count,"forced references",len(forced),"created references",len(direct),flush=True)
        for tag,form,flags,pos,size in walk(mm,0,len(mm),{b"REFR"}):
            if form not in forced: continue
            for key,body in fields(read(mm,flags,pos,size)):
                if key==b"NAME" and len(body)==4:
                    formid=UINT.unpack(body)[0]
                    if formid in items: direct[formid].update(forced[form])
                    break
    models=collections.defaultdict(list)
    for form,(tag,edid,title,model) in items.items():
        if re.search(r"/(atx|architecture|effects|sky|terrain|interface)/|[/_]dummy",model): continue
        if tag in INTERACTION:
            if form not in direct or not MATCH.search(edid+title):
                continue
        elif form not in direct and (not (tag==b"KEYM" and title) and not MATCH.search(edid+title)):
            continue
        models[model].append({"id":f"{form:08X}","editor":edid,"name":title,"quests":sorted(direct.get(form,()))})
        counts["linked record" if form in direct else "dedicated object"]+=1
    print(len(models),"item models",dict(counts))
    (WORK/"mission-linked-models.json").write_text(json.dumps(models,indent=2),encoding="utf-8")

if __name__=="__main__":
    collect()
