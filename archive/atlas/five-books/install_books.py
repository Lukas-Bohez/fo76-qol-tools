from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

work=Path(__file__).parent
data=Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"
mygames=Path.home()/'Documents'/'My Games'/'Fallout 76'
ini=mygames/'Fallout76Custom.ini'
config=data/'UniMapConfig.xml'
normal=data/'UniMap_MapBooks'/'Appalachia.xml'
help_name='Fallout 76 Challenge Finder.html'
manifest=json.loads((work/'manifest.json').read_text())
assert len(manifest)==4 and all(len(book['pages'])==20 for book in manifest)
order=['Normal Map','Dailies and Weeklies','Quests','Events','Weapons']
assert [book['title'] for book in manifest]==order[1:]
sources=[work/book['archive'] for book in manifest]
destinations=[data/src.name for src in sources]
book_files=[data/'UniMap_MapBooks'/book['xml'] for book in manifest]
help_bytes=(work/help_name).read_bytes()
assert help_bytes.count(b'scope="row"')==438

def file_hash(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').digest()

def directory_hash(value):
    return zlib.crc32(value,0xffffffff)^0xffffffff

def read_archive(path, load_data=False, sample=()):
    images={}
    with path.open('rb') as file:
        sig,version,kind,count,strings=struct.unpack('<4sI4sIQ',file.read(24))
        assert (sig,version,kind)==(b'BTDX',1,b'DX10')
        assert 24+120*count<strings<path.stat().st_size
        file.seek(strings)
        names=[file.read(struct.unpack('<H',file.read(2))[0]).decode('ascii') for _ in range(count)]
        assert len(set(names))==count and not file.read(1)
        file.seek(24)
        records={}
        for name in names:
            record=struct.unpack('<I4sIBBHHHBBBB',file.read(24))
            assert record[1]==b'dds\0' and record[4:10]==(4,24,8192,8192,14,71)
            folder,stem=name[:-4].rsplit('/',1)
            assert record[0]==directory_hash(stem.encode()) and record[2]==directory_hash(folder.replace('/','\\').encode())
            records[name]=[struct.unpack('<QIIHHI',file.read(24)) for i in range(4)]
            assert [(start,last) for _,_,_,start,last,_ in records[name]]==[(0,0),(1,1),(2,2),(3,13)]
        if load_data:
            next_offset=24+120*count
            for name,chunks in records.items():
                for offset,length,size,first,last,sentinel in chunks:
                    assert offset==next_offset and length>0 and sentinel==0xbaadf00d
                    file.seek(offset)
                    payload=zlib.decompress(file.read(length))
                    assert len(payload)==size==sum(max(1,8192>>i>>2)**2*8 for i in range(first,last+1))
                    next_offset+=length
                    if first==2 and name in sample:
                        images[name]=payload
            assert next_offset==strings
    return set(names),images

def to_xml(root):
    ET.indent(root,space=' ')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)+b'\n'

def key(node):
    directory=node.findtext('Directory')
    assert '\\\\' not in directory and directory.endswith('\\')
    return directory.replace('\\','/')+node.findtext('Texture')

def add_field(root,tag,text):
    ET.SubElement(root,tag).text=text

original={path:path.read_bytes() for path in (ini,config,normal)}
assert all(not path.exists() for path in [*destinations,*book_files,mygames/help_name])
root=ET.fromstring(original[config])
definitions=root.find('MapBooks')
assert [node.get('Book') for node in definitions]==['1','2']
while len(definitions)>1:
    definitions.remove(definitions[-1])
for idx,book_file in enumerate(book_files,2):
    item=ET.SubElement(definitions,'MapBook',{'Book':str(idx)})
    item.text=str(book_file.relative_to(data))
system=root.find('./Settings/System')
system.find('PageMax').text='20'
assert system.findtext('VariableMapPages')=='yes'
normal_tree=ET.fromstring(original[normal])
normal_book=normal_tree.find('MapBook')
normal_book.find('MapBookName').text=order[0]
s_ini=original[ini]
assert s_ini.count(b', AppalachiaFieldGuide.ba2, ')==1
entire_list=', '+', '.join(path.name for path in destinations)+', '
new_ini=s_ini.replace(b', AppalachiaFieldGuide.ba2, ',entire_list.encode())
load_order=[name.strip().decode() for name in re.search(rb'(?m)^sResourceArchive2List=([^\r\n]+)',new_ini)[1].split(b',')]
assert all((data/name).is_file() or (data/name) in destinations for name in load_order)
assert load_order[-3:]==['BetterPipBoyLight.ba2','InventOmaticStash-UO.ba2','HUDModLoader.ba2']
assert re.search(rb'(?m)^uTextureSize=2048\r?$',new_ini)

changes={ini:new_ini,config:to_xml(root),normal:to_xml(normal_tree),mygames/help_name:help_bytes}
for book,file in zip(manifest,book_files):
    tree=ET.Element('UniMap')
    content=ET.SubElement(tree,'MapBook')
    add_field(content,'MapBookName',book['title'])
    add_field(content,'MapBookCreator','TZMap base with researched locations')
    add_field(content,'MapResolution','8K')
    for idx,entry in enumerate(book['pages'],1):
        row=ET.SubElement(content,'Map',{'Page':str(idx)})
        folder,name=entry['texture'].rsplit('/',1)
        add_field(row,'Directory',folder.replace('/','\\')+'\\')
        add_field(row,'Texture',name)
        add_field(row,'MapName',entry['title'])
        add_field(row,'MapModName',book['title'])
        add_field(row,'Creator','TZMap base with researched locations')
    changes[file]=to_xml(tree)

def configured(lookup):
    main=ET.fromstring(lookup(config))
    definitions=main.findall('./MapBooks/MapBook')
    assert [int(node.attrib['Book']) for node in definitions]==list(range(1,6))
    assert [data/node.text for node in definitions]==[normal,*book_files]
    assert all('\\\\' not in node.text for node in definitions)
    assert main.findtext('./Settings/System/VariableMapPages')=='yes'
    assert main.findtext('./Settings/MapBook/ForwardKeyCode')=='36'
    assert main.findtext('./Settings/MapBook/BackwardKeyCode')=='35'
    cap=int(main.findtext('./Settings/System/PageMax'))
    assert cap==20 and 100//cap>=len(definitions)
    all_keys=[]
    for i,node in enumerate(definitions):
        book=ET.fromstring(lookup(data/node.text)).find('MapBook')
        assert book.findtext('MapBookName')==order[i]
        assert book.findtext('MapResolution')=='8K'
        pages=book.findall('Map')
        assert len(pages)==(1 if i==0 else 20)
        assert [int(page.get('Page')) for page in pages]==list(range(1,len(pages)+1))
        if i:
            assert [page.findtext('MapName') for page in pages]==[item['title'] for item in manifest[i-1]['pages']]
            assert [key(page) for page in pages]==[item['texture'] for item in manifest[i-1]['pages']]
        all_keys.extend(map(key,pages))
    assert len(all_keys)==81
    return set(all_keys)

paths=configured(changes.__getitem__)
normal_keys,_=read_archive(data/'ClearWorldMaps.ba2')
wanted=paths-normal_keys
assert len(wanted)==77
if '--install' not in sys.argv:
    print('Configuration preflight verified 5 books, 81 pages and the challenge lookup HTML.')
    sys.exit()

targets=[book['pages'][0]['texture'] for book in manifest]
with ThreadPoolExecutor(max_workers=2) as pool:
    results=list(pool.map(lambda p:read_archive(p,True,targets),sources))
all_names=set()
all_images={}
for keys,mips in results:
    assert not all_names&keys
    all_names.update(keys)
    all_images.update(mips)
assert all_names==wanted and set(all_images)==set(targets)

from PIL import Image
contact=Image.new('RGB',(1400,700))
for idx,name in enumerate(targets):
    payload=all_images[name]
    header=bytearray(128)
    struct.pack_into('<4s7I',header,0,b'DDS ',124,0x81007,2048,2048,len(payload),0,1)
    struct.pack_into('<II4s',header,76,32,4,b'DXT1')
    struct.pack_into('<I',header,108,0x1000)
    image=Image.open(io.BytesIO(header+payload)).convert('RGB').resize((350,350),Image.Resampling.LANCZOS)
    contact.paste(image,(350*idx,0))
    crop=Image.open(io.BytesIO(header+payload)).convert('RGB').crop((205,600,1842,1450))
    crop.thumbnail((350,200),Image.Resampling.LANCZOS)
    contact.paste(crop,(350*idx,360))
contact.crop((0,0,1400,560)).save(work/'five-books-packed-indexes.jpg',quality=90)
print('Verified all archived 8K texture mips and decoded each book index.',flush=True)

stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
temporary={path:path.with_name(f'{path.name}.{stamp}.tmp') for path in (*changes,*destinations)}
for path,before in original.items():
    assert path.read_bytes()==before
    saved=path.with_name(f'{path.name}.before-five-books-{stamp}.bak')
    with saved.open('xb') as f:f.write(before)

written=[]
try:
    for source,dest in zip(sources,destinations):
        shutil.copyfile(source,temporary[dest])
        assert file_hash(temporary[dest])==file_hash(source)
    for path,new in changes.items():
        temporary[path].write_bytes(new)
    assert all(path.read_bytes()==before for path,before in original.items())
    # Make the referenced files available before changing the load list and navigation.
    for path in (*destinations,*book_files,mygames/help_name,normal,ini,config):
        os.replace(temporary[path],path)
        written.append(path)
    assert all(path.read_bytes()==new for path,new in changes.items())
    installed_names=set().union(*(read_archive(path)[0] for path in destinations),normal_keys)
    assert configured(Path.read_bytes)==installed_names
    assert all((data/name).is_file() for name in load_order)
    loot=json.loads((data/'inventOmaticStashConfig.json').read_text(encoding='utf-8-sig'))['lootConfig']
    assert loot['matchMode']=='EXACT' and loot['hotkey']=='F' and loot['autoExecute'] is False
    assert 'Frag Grenade' in loot['itemNames']
    assert not any('core' in item.casefold() or 'harpoon' in item.casefold() for item in loot['itemNames'])
    print('Installed five books: Normal Map, Dailies and Weeklies, Quests, Events, Weapons.',flush=True)
    print(f'Verified 81 pages and {len(installed_names)} referenced textures from the active game installation.',flush=True)
    print(f'Installed searchable challenge finder: {mygames/help_name}',flush=True)
except BaseException:
    for path in reversed(written):
        if path in original:
            path.write_bytes(original[path])
        else:
            path.unlink()
    raise
finally:
    for temporary_path in temporary.values():
        temporary_path.unlink(missing_ok=True)
