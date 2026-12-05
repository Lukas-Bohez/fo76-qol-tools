from dataclasses import dataclass
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import zlib

from PIL import Image, ImageDraw

WORKBOOK = Path(__file__).parent
PREVIOUS = WORKBOOK.parent
original_renderer = PREVIOUS / "build_atlas.py"
helpers, _ = original_renderer.read_text(encoding="utf-8-sig").rsplit("\npages=load_pages()", 1)
original_file = __file__
__file__ = str(original_renderer)
exec(compile(helpers,str(original_renderer),"exec"))
__file__ = original_file

BOOKS = (
    ("daily", "Dailies and Weeklies", "ChallengeRoutes.xml", "AppalachiaChallenges.ba2"),
    ("quests", "Quests", "QuestRoutes.xml", "AppalachiaQuests.ba2"),
    ("events", "Events", "EventRoutes.xml", "AppalachiaEvents.ba2"),
    ("weapons", "Weapons", "WeaponRoutes.xml", "AppalachiaWeapons.ba2"),
)
NEW_DIR = "textures/fo76navigation"
SEGMENTS = ((0,0),(1,1),(2,2),(3,13))
RENDER_SOURCES = tuple(DATA / filename for filename in ("AppalachiaFieldGuide.ba2","AppalachiaAtlas.ba2","ClearWorldMaps.ba2"))

@dataclass
class Entry:
    title: str
    texture: str
    image: Page | None

def records(path):
    with path.open("rb") as file:
        magic, version, kind, count, string_offset = struct.unpack("<4sI4sIQ",file.read(24))
        assert (magic,version,kind)==(b"BTDX",1,b"DX10")
        file.seek(string_offset)
        names=[file.read(struct.unpack("<H",file.read(2))[0]).decode("ascii") for i in range(count)]
        file.seek(24)
        entries={}
        for name in names:
            record=struct.unpack("<I4sIBBHHHBBBB",file.read(24))
            assert record[4:10]==(4,24,8192,8192,14,71)
            entries[name]=[struct.unpack("<QIIHHI",file.read(24)) for i in range(4)]
    return entries

def read_specs(new_book, position, previous):
    entries=[]
    missing=[]
    for line in (WORKBOOK / f"{new_book}.pages").read_text(encoding="utf-8-sig").splitlines():
        if not line:
            continue
        if line.startswith("["):
            head=line[1:-1].split("|")
            slug,title=head[:2]
            if ":" in slug:
                category,old_slug=slug.split(":",1)
                name=previous[old_slug][0]
                assert (category=="clear")==name.startswith("textures/fo76clearmaps/")
                entries.append(Entry(title,name,None))
            else:
                entries.append(Entry(title,f"{NEW_DIR}/{slug}.dds",Page(*head,[],[])))
            continue
        page=entries[-1].image
        assert page is not None
        if line.startswith("@"):
            page.notes.append(line[1:])
            continue
        name,detail,*anchor=line.split("|")
        resolved=normalize(anchor[0] if anchor else name)
        if resolved not in position:
            missing.append((page.slug,name,resolved))
            continue
        pin=Pin(name,*position[resolved],detail)
        collision=next((other for other in page.pins if (pin.x,pin.y)==(other.x,other.y)),None)
        if collision:
            old=page.pins.index(collision)
            merged=collision.detail.rstrip(".")+". "+name+" / "+detail
            page.pins[old]=Pin(collision.place,collision.x,collision.y,merged)
        else:
            assert 0< pin.x < WORLD and 0 < pin.y < WORLD
            page.pins.append(pin)
    if missing:
        raise ValueError(f"No map coordinate in {new_book}: {missing}")
    assert len(entries)==20 and len(set(entry.title for entry in entries))==20, (new_book,len(entries))
    return entries

def guide_card(page,base,scale):
    image=base.copy()
    draw=ImageDraw.Draw(image)
    accent=ACCENTS[page.color]
    is_index=page.slug.startswith("index_")
    width_pixels=3150 if is_index else 2800
    if is_index:
        index=[value for line in page.notes if "|" in line for value in line.split("|")]
        footer=[line for line in page.notes if "|" not in line]
        assert len(index)==19
        assert [int(item[:2]) for item in index]==list(range(2,21))
        text_size=62
        assert all(width(item[3:],text_size)<1280 for item in index), page.slug
        height=1520
    else:
        text_size=66
        footer=[]
        height=490+sum(72+82*len(wrap(note,text_size,width_pixels-370)) for note in page.notes)
    x,y=(WORLD-width_pixels)//2,(WORLD-height)//2
    box=(x,y,x+width_pixels,y+height)
    assert y>270
    def scaled(coords):
        return tuple(round(value*scale) for value in coords)
    def label(a,b,caption,size,bold=False,color=WHITE):
        draw.text(scaled((a,b)),caption,font=font(size,bold,scale),fill=color,anchor="lt")
    draw.rounded_rectangle(scaled((x+15,y+16,box[2]+15,box[3]+16)),radius=round(34*scale),fill=(14,19,17))
    draw.rounded_rectangle(scaled(box),radius=round(34*scale),fill=PANEL,outline=accent,width=max(1,round(6*scale)))
    label(x+96,y+72,page.title,127,True,accent)
    label(x+100,y+229,page.subtitle,71,True)
    cursor=y+347
    if is_index:
        for i,item in enumerate(index):
            col,row=divmod(i,10)
            a=x+100+col*1510
            b=cursor+row*83
            label(a,b,item[:2],62,True,accent)
            label(a+146,b,item[3:],text_size)
        a=x+100
        cursor=y+1210
        for line in footer:
            for part in wrap(line,55,width_pixels-200):
                label(a,cursor,part,55,False,MUTED)
                cursor+=67
        assert cursor<y+1415
        label(a,y+1415,"Home / End  Books     PgUp / PgDn  Pages     1-9  Early pages",56,True,accent)
    else:
        for i,note in enumerate(page.notes,1):
            label(x+100,cursor,f"{i:02}",64,True,accent)
            lines=wrap(note,text_size,width_pixels-370)
            for ind,part in enumerate(lines):
                label(x+260,cursor+ind*82,part,text_size)
            cursor+=72+82*len(lines)
        assert cursor<y+height-70
    return image,[(x-1,y-1,box[2]+19,box[3]+19)],[]

def show(entry,base,scale):
    page=entry.image
    if not page.pins:
        return guide_card(page,base,scale)
    return draw_page(page,base,scale)

def preview(books,native):
    tile=490
    preview_base=native.resize((tile,tile),Image.Resampling.LANCZOS)
    output=Image.new("RGB",(tile*4,tile*2),PANEL)
    for i,(_,entries) in enumerate(books):
        sample=next(entry for entry in entries[1:] if entry.image and entry.image.pins)
        for row,entry in enumerate((entries[0],sample)):
            image,_,_=show(entry,preview_base,tile/WORLD)
            output.paste(image,(i*tile,row*tile))
    output.save(WORKBOOK/"five-books-review.jpg",quality=89)

def source_registry():
    previous={}
    for path in reversed(RENDER_SOURCES):
        for name,chunks in records(path).items():
            slug=name.rsplit("/",1)[1][:-4]
            previous[slug]=(name,path,chunks)
    return previous

def pack(entries,archive_name,native,base_mips,previous,complete):
    final=WORKBOOK/archive_name
    temp=final.with_name(final.name+".building")
    selected=[]
    for entry in entries:
        if entry.texture in complete:
            continue
        selected.append(entry)
        complete.add(entry.texture)
    assert selected
    output_records=[]
    with temp.open("wb") as file:
        file.write(b"\0"*(24+len(selected)*120))
        for entry in selected:
            started=time.monotonic()
            chunks=[]
            if entry.image is None:
                slug=entry.texture.rsplit("/",1)[1][:-4]
                name,path,old_chunks=previous[slug]
                assert name==entry.texture
                with path.open("rb") as prior:
                    for offset,length,size,first,last,sentinel in old_chunks:
                        prior.seek(offset)
                        packed=prior.read(length)
                        assert len(packed)==length and length>0
                        chunks.append((file.tell(),length,size,first,last,sentinel))
                        file.write(packed)
            else:
                image,dirty,_=show(entry,native,2)
                payloads=encode_overlay(image,dirty,base_mips)
                del image
                for first,last in SEGMENTS:
                    raw=b"".join(payloads[first:last+1])
                    packed=zlib.compress(raw,3)
                    chunks.append((file.tell(),len(packed),len(raw),first,last,0xbaadf00d))
                    file.write(packed)
            output_records.append((entry.texture.encode("ascii"),chunks))
            print(f"{archive_name} | {entry.title} | {time.monotonic()-started:.1f}s",flush=True)
        started_names=file.tell()
        for name,_ in output_records:
            file.write(struct.pack("<H",len(name)))
            file.write(name)
        file.seek(0)
        file.write(struct.pack("<4sI4sIQ",b"BTDX",1,b"DX10",len(output_records),started_names))
        for name,chunks in output_records:
            directory,filename=name.rsplit(b"/",1)
            file.write(struct.pack("<I4sIBBHHHBBBB",ba2_hash(filename[:-4]),b"dds",ba2_hash(directory.replace(b"/",b"\\")),0,4,24,NATIVE,NATIVE,14,71,0,8))
            for chunk in chunks:
                file.write(struct.pack("<QIIHHI",*chunk))
    os.replace(temp,final)
    assert set(records(final))=={entry.texture for entry in selected}
    print(f"Finished {final.name} ({final.stat().st_size:,} bytes)",flush=True)

def main():
    loc_path=PREVIOUS.parent/"f76-map-locations.json"
    location_rows=json.loads(loc_path.read_text(encoding="utf-8-sig"))
    pos={normalize(row["n"]):(row["x"],row["y"]) for row in location_rows
         if normalize(row["n"])!="fissuresite"}
    previous=source_registry()
    books=[(meta,read_specs(meta[0],pos,previous)) for meta in BOOKS]
    unique={entry.texture for _,entries in books for entry in entries}
    print(f"Four guide books validated with 20 pages each and {len(unique)} distinct page textures.",flush=True)
    for _,entries in books:
        for entry in entries:
            if entry.image and entry.image.pins:
                box,_=panel_layout(entry.image)
                labels=pin_layout(entry.image,box)
                assert len(labels)==len(entry.image.pins)
    native,base_mips=get_installed_world_map()
    preview(books,native)
    manifest=[{"key":meta[0],"title":meta[1],"xml":meta[2],"archive":meta[3],
               "pages":[{"title":entry.title,"texture":entry.texture,"new":entry.image is not None} for entry in entries]}
              for meta,entries in books]
    (WORKBOOK/"manifest.json").write_text(json.dumps(manifest,indent=2))
    if "--preview" not in sys.argv:
        installed=set(records(DATA/"ClearWorldMaps.ba2"))
        for meta,entries in books:
            pack(entries,meta[3],native,base_mips,previous,installed)

if __name__=="__main__":
    main()
