from pathlib import Path
import io
import json
import os
import re
import struct
import sys
import time
import zlib
from PIL import Image, ImageDraw

sys.dont_write_bytecode=True
root=Path(__file__).parent
renderer=root/"build_atlas.py"
source_code=renderer.read_text(encoding="utf-8-sig")
helpers,main=source_code.rsplit("\npages=load_pages()",1)
assert "package(extras,native,base_mips)" in main
exec(compile(helpers,str(renderer),"exec"))

ARCHIVE_NAME="AppalachiaFieldGuide.ba2"
PREVIOUS=DATA/"AppalachiaAtlas.ba2"
OLD_MAPS=DATA/"ClearWorldMaps.ba2"
NEW_DIR="textures/fo76fieldguide"
PACKED_DIR="textures/fo76atlas"

def get_registry(path):
    with path.open("rb") as file:
        magic, version, kind, count, string_offset = struct.unpack("<4sI4sIQ",file.read(24))
        assert (magic,version,kind)==(b"BTDX",1,b"DX10")
        file.seek(string_offset)
        names=[]
        for _ in range(count):
            length=struct.unpack("<H",file.read(2))[0]
            names.append(file.read(length).decode("ascii"))
        file.seek(24)
        registry={}
        for name in names:
            record=struct.unpack("<I4sIBBHHHBBBB",file.read(24))
            assert record[4:10]==(4,24,8192,8192,14,71)
            chunks=[struct.unpack("<QIIHHI",file.read(24)) for i in range(4)]
            registry[name]=chunks
    return registry

def plan():
    rows=json.loads((root.parent/"f76-map-locations.json").read_text(encoding="utf-8-sig"))
    pos={normalize(row["n"]):(row["x"],row["y"]) for row in rows
         if normalize(row["n"])!="fissuresite"}
    specs=[]
    missing=[]
    for line in (root/"field-guide-pages.txt").read_text(encoding="utf-8-sig").splitlines():
        if not line:
            continue
        if line.startswith("["):
            head=line[1:-1].split("|")
            slug,title=head[:2]
            if ":" in slug:
                category,old_slug=slug.split(":",1)
                name=({"reuse":PACKED_DIR,"clear":"textures/fo76clearmaps"}[category]+f"/{old_slug}.dds")
                specs.append((title,name,None))
            else:
                specs.append((title,f"{NEW_DIR}/{slug}.dds",Page(*head,[],[])))
            continue
        page=specs[-1][2]
        assert page is not None
        if line.startswith("@"):
            page.notes.append(line[1:])
            continue
        label,detail,*anchor=line.split("|")
        resolved=normalize(anchor[0] if anchor else label)
        if resolved not in pos:
            missing.append((page.slug,label,resolved))
            continue
        page.pins.append(Pin(label,*pos[resolved],detail))
    if missing:
        raise ValueError(f"No map coordinate for {missing}")
    assert len(specs)==32 and len(set(entry[0] for entry in specs))==len(specs)
    return specs

def draw_guidance(page,base,scale):
    image=base.copy()
    draw=ImageDraw.Draw(image)
    accent=ACCENTS[page.color]
    is_index=page.slug=="index"
    w=3020 if is_index else 2800
    h=1860 if is_index else 1160
    a,b=(WORLD-w)//2,(WORLD-h)//2
    box=(a,b,a+w,b+h)
    def scaled(rect):
        return tuple(round(v*scale) for v in rect)
    def text_at(x,y,value,size,bold=False,color=WHITE):
        draw.text(scaled((x,y)),value,font=font(size,bold,scale),fill=color,anchor="lt")
    draw.rounded_rectangle(scaled((a+17,b+22,a+w+17,b+h+22)),radius=round(34*scale),fill=(11,17,15))
    draw.rounded_rectangle(scaled(box),radius=round(34*scale),fill=PANEL,outline=accent,width=max(1,round(6*scale)))
    text_at(a+96,b+77,page.title,127,True,accent)
    text_at(a+100,b+232,page.subtitle,69,True)
    if is_index:
        columns=(a+100,a+1590)
        rows=[note.split("|") for note in page.notes]
        assert len(rows)==5
        for items,(column,y) in zip(rows,[(0,370),(0,920),(1,370),(1,697),(1,1024)]):
            x=columns[column]
            text_at(x,b+y,items[0],57,True,accent)
            for i,text in enumerate(items[1:]):
                number,value=text.split(" ",1)
                item_y=b+y+88+i*71
                text_at(x,item_y,number,54,True,accent)
                text_at(x+218,item_y,value,55)
        text_at(a+100,b+1730,"1-9  Jump to early pages     PgUp / PgDn  Browse     End  Normal map",58,True,MUTED)
    else:
        y=b+365
        for number,line in enumerate(page.notes,1):
            text_at(a+100,y,f"0{number}",66,True,accent)
            for i,part in enumerate(wrap(line,63,w-360)):
                text_at(a+250,y+i*88,part,63)
            y+=max(110,88*len(wrap(line,63,w-360))+48)
        assert y<=b+h-25
    return image,[(a-1,b-1,a+w+22,b+h+25)],[]

def show_page(page,base,scale):
    if page.slug in ("index","mutated_kills"):
        return draw_guidance(page,base,scale)
    return draw_page(page,base,scale)

def previews(specs,native):
    wanted=("index","mutated_kills","world_best","quest_best","event_best","ammo_by_weapon")
    width=540
    base=native.resize((width,width),Image.Resampling.LANCZOS)
    output=Image.new("RGB",(width*3,width*2),PANEL)
    for i,slug in enumerate(wanted):
        page=next(page for _,_,page in specs if page is not None and page.slug==slug)
        bitmap,_,_=show_page(page,base,width/WORLD)
        output.paste(bitmap,(i%3*width,i//3*width))
    output.save(root/"field-guide-preview.jpg",quality=88)

def pack(specs,native,base_mips,previous_maps):
    entries=[entry for entry in specs if not entry[1].startswith("textures/fo76clearmaps/")]
    target=root/f"{ARCHIVE_NAME}.in-progress"
    result=root/ARCHIVE_NAME
    segments=((0,0),(1,1),(2,2),(3,13))
    results=[]
    with target.open("wb") as file, PREVIOUS.open("rb") as previous:
        file.write(b"\0"*(24+len(entries)*120))
        for title,name,page in entries:
            started=time.monotonic()
            chunks=[]
            if page is None:
                for offset,length,size,first,last,sentinel in previous_maps[name]:
                    previous.seek(offset)
                    blocks=previous.read(length)
                    assert length>0 and len(blocks)==length
                    chunks.append((file.tell(),length,size,first,last,sentinel))
                    file.write(blocks)
            else:
                image,dirty,_=show_page(page,native,2)
                payloads=encode_overlay(image,dirty,base_mips)
                del image
                for first,last in segments:
                    data=b"".join(payloads[first:last+1])
                    compressed=zlib.compress(data,3)
                    chunks.append((file.tell(),len(compressed),len(data),first,last,0xbaadf00d))
                    file.write(compressed)
            results.append((name.encode("ascii"),chunks))
            print(f"{title} {'reused' if page is None else 'rendered'} ({time.monotonic()-started:.1f}s)",flush=True)
        started_names=file.tell()
        for name,_ in results:
            file.write(struct.pack("<H",len(name)))
            file.write(name)
        file.seek(0)
        file.write(struct.pack("<4sI4sIQ",b"BTDX",1,b"DX10",len(results),started_names))
        for name,chunks in results:
            directory,filename=name.rsplit(b"/",1)
            file.write(struct.pack("<I4sIBBHHHBBBB",ba2_hash(filename[:-4]),b"dds",ba2_hash(directory.replace(b"/",b"\\")),0,4,24,NATIVE,NATIVE,14,71,0,8))
            for chunk in chunks:
                file.write(struct.pack("<QIIHHI",*chunk))
    os.replace(target,result)
    assert len(get_registry(result))==len(entries)
    print(f"{result} {result.stat().st_size:,} bytes",flush=True)

specs=plan()
previous=get_registry(PREVIOUS)
clear=get_registry(OLD_MAPS)
for title,name,page in specs:
    if page is None:
        assert name in (clear if name.startswith("textures/fo76clearmaps/") else previous)
    elif page.slug not in ("index","mutated_kills"):
        box,_=panel_layout(page)
        labels=pin_layout(page,box)
        assert len(labels)==len(page.pins)
        assert len({(pin.x,pin.y) for pin in page.pins})==len(page.pins)
native,base_mips=get_installed_world_map()
previews(specs,native)
(root/"field-guide-manifest.json").write_text(json.dumps([{"title":title,"texture":name,"new":page is not None}
                                                          for title,name,page in specs],indent=2))
if "--preview" not in sys.argv:
    pack(specs,native,base_mips,previous)
else:
    print("Validated the layout for 32 field guide pages.")
