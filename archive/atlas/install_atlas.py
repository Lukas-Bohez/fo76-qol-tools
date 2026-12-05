from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

WORK = Path(__file__).parent
DATA = Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"
CUSTOM = Path.home() / "Documents" / "My Games" / "Fallout 76" / "Fallout76Custom.ini"
CONFIG = DATA / "UniMapConfig.xml"
BASE_BOOK = DATA / "UniMap_MapBooks" / "Appalachia.xml"
ATLAS_BOOK = DATA / "UniMap_MapBooks" / "Mobs.xml"
ARCHIVE = DATA / "AppalachiaAtlas.ba2"
SOURCE = WORK / ARCHIVE.name
EXISTING_MAPS = DATA / "ClearWorldMaps.ba2"
MANIFEST = json.loads((WORK / "book-manifest.json").read_text())
DIRECTORY = "textures\\fo76atlas\\"
REMOVED_MAPPER = "MapperMobsv0.1.ba2"

def file_hash(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").digest()

def read_ba2(path, expected_count, verify_payloads=False):
    result = {}
    with path.open("rb") as file:
        meta = struct.unpack("<4sI4sIQ",file.read(24))
        tag, version, kind, count, names_at = meta
        assert (tag,version,kind,count) == (b"BTDX",1,b"DX10",expected_count), (path,meta)
        assert 24+count*120 < names_at < path.stat().st_size
        file.seek(names_at)
        names=[]
        for _ in range(count):
            length,=struct.unpack("<H",file.read(2))
            names.append(file.read(length).decode("ascii"))
        assert len(set(names))==len(names)
        assert not file.read(1)
        file.seek(24)
        for name in names:
            record=struct.unpack("<I4sIBBHHHBBBB",file.read(24))
            assert record[1]==b"dds\0" and record[4:10]==(4,24,8192,8192,14,71), (name,record)
            directory,filename=name.rsplit("/",1)
            assert record[0]==zlib.crc32(filename[:-4].encode(),0xffffffff)^0xffffffff
            assert record[2]==zlib.crc32(directory.replace("/","\\").encode(),0xffffffff)^0xffffffff
            chunks=[struct.unpack("<QIIHHI",file.read(24)) for _ in range(record[4])]
            assert [(start,end) for _,_,_,start,end,_ in chunks]==[(0,0),(1,1),(2,2),(3,13)]
            result[name]=chunks
        if verify_payloads:
            span_start=24+120*count
            for name,chunks in result.items():
                for offset,length,size,first,last,sentinel in chunks:
                    assert offset==span_start and sentinel==0xbaadf00d
                    assert length>0 and offset+length<=names_at
                    file.seek(offset)
                    assert len(zlib.decompress(file.read(length)))==size
                    assert size==sum(max(1,8192>>i>>2)**2*8 for i in range(first,last+1))
                    span_start+=length
            assert span_start==names_at
    return result

def texture_key(page):
    return (page.findtext("Directory").replace("\\","/")+page.findtext("Texture")).casefold()

def xml_output(root):
    ET.indent(root,space=" ")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)+b"\n"

def archive_names(text):
    match=re.search(r"^sResourceArchive2List=([^\r\n]+)",text,re.M)
    return [name.strip() for name in match[1].split(",")],match

original={path:path.read_bytes() for path in (CONFIG,ATLAS_BOOK,CUSTOM)}
assert not ARCHIVE.exists()
config=ET.fromstring(original[CONFIG])
config_books=config.find("MapBooks")
assert [book.attrib["Book"] for book in config_books]==["1","2","3"]
config_books.remove(config_books[2])
assert [DATA/book.text for book in config_books]==[BASE_BOOK,ATLAS_BOOK]
systems=config.find("./Settings/System")
systems.find("VariableMapPages").text="yes"
systems.find("PageMax").text=str(len(MANIFEST))

root=ET.fromstring(original[ATLAS_BOOK])
book=root.find("MapBook")
book.find("MapBookName").text="Appalachia Atlas"
book.find("MapBookCreator").text="TZMap base with FalloutBuilds and Fallout 76 Challenges locations"
assert book.findtext("MapResolution")=="8K"
old_pages={page.findtext("MapName"):page for page in book.findall("Map")}
assert list(old_pages)==["Mirelurks","Super Mutants"]
for page in old_pages.values():
    book.remove(page)

for number,item in enumerate(MANIFEST,1):
    if item["slug"]=="existing":
        page=old_pages[item["title"]]
        page.set("Page",str(number))
        book.append(page)
    else:
        page=ET.SubElement(book,"Map",{"Page":str(number)})
        contents={"Directory":DIRECTORY,"Texture":f"{item['slug']}.dds","MapName":item["title"],
                  "MapModName":"Appalachia Atlas","Creator":"TZMap base and researched locations"}
        for label,value in contents.items():
            ET.SubElement(page,label).text=value

custom_text=original[CUSTOM].decode("utf-8")
archives,archive_match=archive_names(custom_text)
assert archives.count(REMOVED_MAPPER)==1 and ARCHIVE.name not in archives
archives.remove(REMOVED_MAPPER)
archives.insert(archives.index(EXISTING_MAPS.name)+1,ARCHIVE.name)
assert archives[-4:]==[EXISTING_MAPS.name,ARCHIVE.name,"BetterPipBoyLight.ba2","HUDModLoader.ba2"]
new_custom=custom_text[:archive_match.start(1)]+", ".join(archives)+custom_text[archive_match.end(1):]
changes={CONFIG:xml_output(config), ATLAS_BOOK:xml_output(root), CUSTOM:new_custom.encode("utf-8")}

def verify_books(new_config,new_atlas,valid_textures):
    books = ET.fromstring(new_config).findall("./MapBooks/MapBook")
    assert [entry.get("Book") for entry in books]==["1","2"]
    assert [DATA/entry.text for entry in books]==[BASE_BOOK,ATLAS_BOOK]
    assert all("\\\\" not in entry.text for entry in books)
    assert ET.fromstring(new_config).findtext("./Settings/System/VariableMapPages")=="yes"
    assert ET.fromstring(new_config).findtext("./Settings/System/PageMax")=="20"
    atlas=ET.fromstring(new_atlas).find("MapBook")
    normal=ET.parse(BASE_BOOK).find("MapBook")
    assert atlas.findtext("MapResolution")==normal.findtext("MapResolution")=="8K"
    assert atlas.findtext("MapBookName")=="Appalachia Atlas"
    assert normal.findtext("MapBookName")=="Appalachia"
    pages=atlas.findall("Map")
    assert [page.get("Page") for page in pages]==[str(i) for i in range(1,len(MANIFEST)+1)]
    assert [page.findtext("MapName") for page in pages]==[item["title"] for item in MANIFEST]
    all_pages=[*normal.findall("Map"),*pages]
    assert all("\\\\" not in page.findtext("Directory") for page in all_pages)
    names=[texture_key(page) for page in all_pages]
    assert len(names)==len(set(names))==21
    assert set(names)==valid_textures

extra_textures={f"textures/fo76atlas/{page['slug']}.dds" for page in MANIFEST if page["slug"]!="existing"}
original_textures=set(read_ba2(EXISTING_MAPS,3))
assert len(extra_textures)==18
verify_books(changes[CONFIG],changes[ATLAS_BOOK],extra_textures|original_textures)
assert re.search(r"(?m)^uTextureSize=2048\r?$",new_custom)
assert all((DATA/name).is_file() for name in archives if name!=ARCHIVE.name)
assert REMOVED_MAPPER not in archives
if "--install" not in sys.argv:
    print("Preflight passed for 2 books and 21 total maps")
    sys.exit()

assert set(read_ba2(SOURCE,len(extra_textures),verify_payloads=True))==extra_textures
digest=file_hash(SOURCE)
stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
temporary={path:path.with_name(f"{path.name}.{stamp}.tmp") for path in (*changes,ARCHIVE)}
for path,data in original.items():
    assert path.read_bytes()==data
    backup=path.with_name(f"{path.name}.before-atlas-{stamp}.bak")
    with backup.open("xb") as file:
        file.write(data)
    print(f"Backup {backup}")
written=[]
try:
    shutil.copyfile(SOURCE,temporary[ARCHIVE])
    assert file_hash(temporary[ARCHIVE])==digest
    for path,new_bytes in changes.items():
        temporary[path].write_bytes(new_bytes)
    os.replace(temporary[ARCHIVE],ARCHIVE)
    written.append(ARCHIVE)
    for path in changes:
        os.replace(temporary[path],path)
        written.append(path)
    assert all(path.read_bytes()==payload for path,payload in changes.items())
    assert all((DATA/name).is_file() for name in archives)
    verify_books(CONFIG.read_bytes(),ATLAS_BOOK.read_bytes(),set(read_ba2(ARCHIVE,18))|original_textures)
    print(f"Installed {ARCHIVE.name}. SHA256 {digest.hex()}")
    print(f"Verified 2 books, 20 atlas pages and {sum(item['pins'] for item in MANIFEST)+16} annotated pins across the atlas.")
except BaseException:
    for path in reversed(written):
        if path in original:
            path.write_bytes(original[path])
        else:
            path.unlink()
    raise
finally:
    for path in temporary.values():
        path.unlink(missing_ok=True)
