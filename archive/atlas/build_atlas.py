from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import unicodedata
import zlib

from PIL import Image, ImageDraw, ImageFont

WORK = Path(__file__).parent
DATA = Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"
WORLD = 4096
NATIVE = WORLD * 2
NAMESPACE = "textures/fo76atlas"
FONT_DIR = Path(os.environ["WINDIR"]) / "Fonts"
PANEL = (22, 32, 31)
WHITE = (255, 249, 226)
MUTED = (233, 233, 208)
ACCENTS = {
    "gold": (255, 218, 134), "mint": (160, 237, 220), "red": (255, 171, 151),
    "amber": (255, 202, 145), "blue": (171, 221, 255), "violet": (227, 198, 255),
    "lime": (215, 238, 158), "orange": (255, 185, 133)
}

@dataclass(frozen=True)
class Pin:
    place: str
    x: int
    y: int
    detail: str

@dataclass
class Page:
    slug: str
    title: str
    color: str
    subtitle: str
    notes: list
    pins: list

def normalize(name):
    name = "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if c.isalnum())
    return name.removeprefix("the")

def load_pages():
    rows = json.loads((WORK.parent / "f76-map-locations.json").read_text(encoding="utf-8-sig"))
    positions = {normalize(row["n"]):(row["x"],row["y"]) for row in rows
                 if normalize(row["n"]) != "fissuresite"}
    pages, missing = [], []
    for line in (WORK / "pages.txt").read_text(encoding="utf-8-sig").splitlines():
        if not line:
            continue
        if line.startswith("["):
            header = line[1:-1].split("|")
            if header[0] == "existing":
                pages.append(Page(header[0],header[1],"","",[],[]))
            else:
                pages.append(Page(*header,[],[]))
            continue
        if line.startswith("@"):
            pages[-1].notes.append(line[1:])
            continue
        name, detail, *anchor = line.split("|")
        resolved = normalize(anchor[0] if anchor else name)
        if resolved not in positions:
            missing.append((pages[-1].slug, name))
            continue
        x,y = positions[resolved]
        page = pages[-1]
        duplicate = next((pin for pin in page.pins if (pin.x,pin.y) == (x,y)),None)
        if duplicate:
            page.pins[page.pins.index(duplicate)] = Pin(duplicate.place,x,y,duplicate.detail + ". " + detail)
        else:
            page.pins.append(Pin(name,x,y,detail))
    if missing:
        raise ValueError(f"No map coordinate for {missing}")
    assert len(pages) == 20
    assert len({page.title for page in pages}) == 20
    return pages

@lru_cache(maxsize=60)
def font(size, bold=False, scale=1):
    return ImageFont.truetype(str(FONT_DIR / ("segoeuib.ttf" if bold else "segoeui.ttf")), round(size*scale))

def width(value,size,bold=False):
    return math.ceil(font(size,bold).getlength(value))

def wrap(value,size,limit):
    lines, line = [], ""
    for word in value.split():
        trial = f"{line} {word}".strip()
        if line and width(trial,size)>limit:
            lines.append(line)
            line = word
        else:
            line = trial
    return [*lines,line]

def intersects(a,b,margin=0):
    return a[0]<b[2]+margin and a[2]+margin>b[0] and a[1]<b[3]+margin and a[3]+margin>b[1]

def panel_layout(page):
    index = page.slug=="index"
    w=1910 if index else 1935
    lines = [text for note in ([] if index else page.notes) for text in wrap(note,49,w-100)]
    h=760 if index else 210+68*len(lines)
    if index:
        h=840
    pins=[(pin.x-60,pin.y-60,pin.x+60,pin.y+60) for pin in page.pins]
    candidates = [(120,3660-h),(2045,3660-h),(150,340),(2060,340),
                  (930,270),(170,2815),(2030,2815),(1000,3560-h)]
    for x,y in candidates:
        box=(x,y,x+w,y+h)
        if not any(intersects(box,p,45) for p in pins):
            return box,lines
    x,y=min(candidates,key=lambda item: sum(intersects((item[0],item[1],item[0]+w,item[1]+h),p,45) for p in pins))
    return (x,y,x+w,y+h),lines

def pin_layout(page,panel):
    reserved=[panel]
    boxes=[(pin.x-27,pin.y-27,pin.x+27,pin.y+27) for pin in page.pins]
    labels=[]
    for pin in sorted(page.pins,key=lambda item: sum((item.x-other.x)**2+(item.y-other.y)**2<420**2 for other in page.pins),reverse=True):
        title=pin.place
        title_size=58 if width(title,58,True)<1130 else 51
        detail=wrap(pin.detail,49,940)
        box_width=max(width(title,title_size,True),*[width(line,49) for line in detail])+72
        box_height=86+64*len(detail)
        x,y=pin.x,pin.y
        candidates=[]
        for radius in (42,87,135,195,275,370,480,610,780,960,1230):
            for side in (1,-1):
                for lift in (0,-1,1,-2,2,-3,3):
                    a=x+radius if side==1 else x-radius-box_width
                    b=round(y-box_height/2+lift*(box_height*0.68+12))
                    candidates.append((a,b,a+box_width,b+box_height))
            for lift in (-1,1):
                for bias in (0,-1,1,-2,2):
                    a=round(x-box_width/2+bias*box_width*0.44)
                    b=y+radius if lift==1 else y-radius-box_height
                    candidates.append((a,b,a+box_width,b+box_height))
        def valid(rect):
            return (42<=rect[0] and 90<=rect[1] and rect[2]<=4052 and rect[3]<=3950
                    and not any(intersects(rect,other,19) for other in reserved)
                    and not any(intersects(rect,pin_box,6) for pin_box in boxes))
        def route(rect):
            dx = x-max(rect[0],min(x,rect[2]))
            dy = y-max(rect[1],min(y,rect[3]))
            return dx*dx+dy*dy
        eligible=[rect for rect in candidates if valid(rect)]
        if not eligible:
            eligible=[(a,b,a+box_width,b+box_height) for b in range(110,3900-box_height,115)
                      for a in range(55,4040-box_width,130) if valid((a,b,a+box_width,b+box_height))]
        if not eligible:
            raise ValueError(f"No readable label placement for {pin.place} on {page.title}")
        rect=min(eligible,key=route)
        reserved.append(rect)
        labels.append((pin,rect,title_size,detail))
    return labels

def dds_image(width,height,bc1):
    header = bytearray(128)
    struct.pack_into("<4s7I",header,0,b"DDS ",124,0x81007,height,width,len(bc1),0,1)
    struct.pack_into("<II4s",header,76,32,4,b"DXT1")
    struct.pack_into("<I",header,108,0x1000)
    return Image.open(io.BytesIO(header+bc1))

def get_installed_world_map():
    path=DATA/"ClearWorldMaps.ba2"
    with path.open("rb") as f:
        tag,version,kind,count,names_at=struct.unpack("<4sI4sIQ",f.read(24))
        assert (tag,version,kind)==(b"BTDX",1,b"DX10")
        f.seek(names_at)
        names=[]
        for _ in range(count):
            n,=struct.unpack("<H",f.read(2))
            names.append(f.read(n).decode())
        f.seek(24)
        for name in names:
            values=struct.unpack("<I4sIBBHHHBBBB",f.read(24))
            segments=[struct.unpack("<QIIHHI",f.read(24)) for _ in range(values[4])]
            if name.endswith("/appalachia.dds"):
                assert values[6:10] == (NATIVE,NATIVE,14,71)
                pixels=[]
                for offset,packed,size,start,end,_ in segments:
                    f.seek(offset)
                    content=zlib.decompress(f.read(packed)) if packed else f.read(size)
                    assert len(content)==size
                    current=0
                    for mip in range(start,end+1):
                        edge=max(1,NATIVE>>mip)
                        length=max(1,edge//4)**2*8
                        pixels.append(content[current:current+length])
                        current+=length
                    assert current==size
                return dds_image(NATIVE,NATIVE,pixels[0]).convert("RGB"),pixels
    raise ValueError("Missing installed Appalachia texture")

def draw_page(page,base,scale):
    image=base.copy()
    draw=ImageDraw.Draw(image)
    accent=ACCENTS[page.color]
    panel,lines=panel_layout(page)
    labels=pin_layout(page,panel)
    dirty=[]
    def scaled(rect):
        return tuple(round(value*scale) for value in rect)
    def rounded(rect,color,outline=None,edge=3,radius=18):
        draw.rounded_rectangle(scaled(rect),radius=max(1,round(radius*scale)),fill=color,outline=outline,width=max(1,round(edge*scale)))
    def label(x,y,value,size,bold=False,color=WHITE):
        draw.text(scaled((x,y)),value,font=font(size,bold,scale),fill=color,anchor="lt")
    for pin,rect,_,_ in labels:
        a,b,c,d=rect
        end=(max(a,min(pin.x,c)),max(b,min(pin.y,d)))
        points=scaled((pin.x,pin.y,*end))
        draw.line(points,fill=(16,25,22),width=max(1,round(16*scale)))
        draw.line(points,fill=accent,width=max(1,round(7*scale)))
        dirty.append((min(pin.x,end[0])-34,min(pin.y,end[1])-34,max(pin.x,end[0])+34,max(pin.y,end[1])+34))
    for pin,rect,title_size,detail in labels:
        x,y=pin.x,pin.y
        draw.ellipse(scaled((x-25,y-25,x+25,y+25)),fill=(16,25,22),outline=accent,width=max(1,round(8*scale)))
        draw.ellipse(scaled((x-6,y-6,x+6,y+6)),fill=WHITE)
        a,b,c,d=rect
        rounded((a+7,b+8,c+7,d+8),(13,19,17),radius=18)
        rounded(rect,PANEL,accent,3)
        label(a+36,b+16,pin.place,title_size,True)
        for i,line in enumerate(detail):
            label(a+36,b+86+i*64,line,49,False,accent)
        dirty.append((a-1,b-1,c+10,d+12))
    a,b,c,d=panel
    rounded((a+9,b+10,c+9,d+10),(15,22,20),radius=25)
    rounded(panel,PANEL,accent,5,25)
    label(a+48,b+29,page.title,87,True,accent)
    label(a+50,b+136,page.subtitle,59,True)
    if page.slug=="index":
        entries=[entry for row in page.notes for entry in row.split("|")]
        assert len(entries)==20
        for i,entry in enumerate(entries):
            column=i//10
            x=a+50+column*930
            y=b+232+(i%10)*55
            label(x,y,entry[:2],47,True,accent)
            label(x+86,y,entry[4:],47)
    else:
        for i,line in enumerate(lines):
            label(a+50,b+215+i*68,line,49,False,MUTED)
    dirty.append((a-1,b-1,c+12,d+13))
    return image,dirty,labels

def texture_blocks(pixels):
    output=io.BytesIO()
    pixels.save(output,format="DDS",pixel_format="DXT1")
    data=output.getvalue()
    assert data[84:88] == b"DXT1"
    return data[128:]

def encode_overlay(image,dirty,base_mips):
    mips=[]
    tile=512
    native_dirty={ (x,y) for a,b,c,d in dirty for x in range(max(0,a*2)//tile,min(NATIVE-1,c*2)//tile+1)
                  for y in range(max(0,b*2)//tile,min(NATIVE-1,d*2)//tile+1)}
    for index,original in enumerate(base_mips):
        edge=max(1,NATIVE>>index)
        if edge<128 or index>=6:
            scaled=image.resize((edge,edge),Image.Resampling.BOX)
            mips.append(texture_blocks(scaled) if edge>=4 else texture_blocks(scaled.resize((4,4),Image.Resampling.NEAREST)))
            continue
        subdivision=tile>>index
        height_in_blocks=subdivision//4
        stride=edge//4*8
        changed=bytearray(original)
        for tile_x,tile_y in native_dirty:
            a,b=tile_x*tile,tile_y*tile
            patch=image.crop((a,b,a+tile,b+tile))
            if index:
                patch=patch.resize((subdivision,subdivision),Image.Resampling.BOX)
            blocks=texture_blocks(patch)
            row_bytes=subdivision//4*8
            assert len(blocks)==row_bytes*height_in_blocks
            for row in range(height_in_blocks):
                source=row*row_bytes
                start=(tile_y*height_in_blocks+row)*stride+tile_x*row_bytes
                changed[start:start+row_bytes]=blocks[source:source+row_bytes]
        mips.append(changed)
    assert [len(mip) for mip in mips]==[len(mip) for mip in base_mips]
    return mips

def ba2_hash(value):
    return zlib.crc32(value,0xffffffff)^0xffffffff

def package(pages,native,base_mips):
    destination=WORK/"AppalachiaAtlas.ba2"
    segments=[(0,0),(1,1),(2,2),(3,13)]
    records=[]
    with destination.open("w+b") as output:
        output.write(b"\0"*(24+len(pages)*120))
        for page in pages:
            start_time=time.monotonic()
            image,dirty,_=draw_page(page,native,2)
            payloads=encode_overlay(image,dirty,base_mips)
            del image
            chunks=[]
            for first,last in segments:
                unpacked=b"".join(payloads[first:last+1])
                compressed=zlib.compress(unpacked,3)
                offset=output.tell()
                output.write(compressed)
                chunks.append((offset,len(compressed),len(unpacked),first,last,0xbaadf00d))
            records.append((f"{NAMESPACE}/{page.slug}.dds".encode("ascii"),chunks))
            print(f"{page.title} | {len(page.pins)} pins | {time.monotonic()-start_time:.1f}s",flush=True)
        started_names=output.tell()
        for name,_ in records:
            output.write(struct.pack("<H",len(name)))
            output.write(name)
        output.seek(0)
        output.write(struct.pack("<4sI4sIQ",b"BTDX",1,b"DX10",len(records),started_names))
        for name,chunks in records:
            path,filename=name.rsplit(b"/",1)
            output.write(struct.pack("<I4sIBBHHHBBBB",ba2_hash(filename[:-4]),b"dds",ba2_hash(path.replace(b"/",b"\\")),0,4,24,NATIVE,NATIVE,14,71,0,8))
            for chunk in chunks:
                output.write(struct.pack("<QIIHHI",*chunk))
    print(f"{destination}: {destination.stat().st_size:,} bytes",flush=True)

def contact_sheet(pages,base):
    chosen=[p for p in pages if p.slug in ("index","eggs","factions","bugs","weapons","ammo")]
    size=620
    contact=Image.new("RGB",(size*3,size*2),PANEL)
    for i,page in enumerate(chosen):
        preview,_,labels=draw_page(page,base,size/WORLD)
        assert len(labels)==len(page.pins)
        contact.paste(preview,(i%3*size,i//3*size))
    contact.save(WORK/"atlas-contact.jpg",quality=89)

pages=load_pages()
native, base_mips=get_installed_world_map()
extras=[page for page in pages if page.slug!="existing"]
for page in extras:
    box,_=panel_layout(page)
    labels=pin_layout(page,box)
    assert len(labels)==len(page.pins)
    print(f"Layout checked: {page.title} ({len(labels)})",flush=True)
contact_sheet(extras,native.resize((620,620),Image.Resampling.LANCZOS))
(WORK/"book-manifest.json").write_text(json.dumps([{"slug":p.slug,"title":p.title,"pins":len(p.pins)}
                                                  for p in pages],indent=2))
if "--preview" not in sys.argv:
    package(extras,native,base_mips)
