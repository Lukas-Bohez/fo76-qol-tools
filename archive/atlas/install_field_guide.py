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

work=Path(__file__).parent
data=Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"
config=data/'UniMapConfig.xml'
atlas=data/'UniMap_MapBooks'/'Mobs.xml'
base=data/'UniMap_MapBooks'/'Appalachia.xml'
existing=data/'ClearWorldMaps.ba2'
ini=Path.home()/'Documents'/'My Games'/'Fallout 76'/'Fallout76Custom.ini'
source=work/'AppalachiaFieldGuide.ba2'
dest=data/source.name
manifest=json.loads((work/'field-guide-manifest.json').read_text())
assert len(manifest)==32

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').digest()

def verify_ba2(path,n,validate_data=False,capture_previews=False):
    previews={}
    with path.open('rb') as f:
        signature,version,form,count,names_at=struct.unpack('<4sI4sIQ',f.read(24))
        assert (signature,version,form,count)==(b'BTDX',1,b'DX10',n)
        assert 24+120*n<names_at<path.stat().st_size
        f.seek(names_at)
        names=[f.read(struct.unpack('<H',f.read(2))[0]).decode('ascii') for i in range(count)]
        assert len(set(names))==n and not f.read(1)
        f.seek(24)
        records={}
        for name in names:
            record=struct.unpack('<I4sIBBHHHBBBB',f.read(24))
            directory,file=name.rsplit('/',1)
            assert record[0]==zlib.crc32(file[:-4].encode(),0xffffffff)^0xffffffff
            assert record[2]==zlib.crc32(directory.replace('/','\\').encode(),0xffffffff)^0xffffffff
            assert record[1]==b'dds\0' and record[4:10]==(4,24,8192,8192,14,71)
            records[name]=[struct.unpack('<QIIHHI',f.read(24)) for i in range(4)]
            assert [(start,last) for _,_,_,start,last,_ in records[name]]==[(0,0),(1,1),(2,2),(3,13)]
        if validate_data:
            next_offset=24+120*n
            for name,chunks in records.items():
                for offset,length,size,first,last,sentinel in chunks:
                    assert offset==next_offset and length>0 and sentinel==0xbaadf00d
                    f.seek(offset)
                    payload=zlib.decompress(f.read(length))
                    assert len(payload)==size==sum(max(1,8192>>i>>2)**2*8 for i in range(first,last+1))
                    next_offset+=length
                    if capture_previews and first==2 and name.endswith(('/index.dds','/world_best.dds','/mutated_kills.dds')):
                        previews[name.split('/')[-1]]=payload
            assert next_offset==names_at
    if previews:
        import io
        from PIL import Image
        preview=Image.new('RGB',(1400,470))
        for idx,key in enumerate(('index.dds','mutated_kills.dds','world_best.dds')):
            bc=previews[key]
            header=bytearray(128)
            struct.pack_into('<4s7I',header,0,b'DDS ',124,0x81007,2048,2048,len(bc),0,1)
            struct.pack_into('<II4s',header,76,32,4,b'DXT1')
            struct.pack_into('<I',header,108,0x1000)
            im=Image.open(io.BytesIO(header+bc)).convert('RGB').resize((466,466),Image.Resampling.LANCZOS)
            preview.paste(im,(466*idx,0))
        preview.save(work/'field-guide-installed-preview.jpg',quality=90)
    return set(names)

def write_xml(root):
    ET.indent(root,space=' ')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)+b'\n'

def key(node):
    directory=node.findtext('Directory')
    assert '\\\\' not in directory and directory.endswith('\\')
    return directory.replace('\\','/')+node.findtext('Texture')

def book_objects(config_xml,atlas_xml):
    settings=ET.fromstring(config_xml)
    books=settings.findall('./MapBooks/MapBook')
    assert [entry.get('Book') for entry in books]==['1','2']
    assert [data/entry.text for entry in books]==[base,atlas]
    assert settings.findtext('./Settings/System/VariableMapPages')=='yes'
    assert settings.findtext('./Settings/System/PageMax')==str(len(manifest))
    base_maps=ET.parse(base).find('MapBook')
    atlas_map=ET.fromstring(atlas_xml).find('MapBook')
    assert base_maps.findtext('MapResolution')==atlas_map.findtext('MapResolution')=='8K'
    assert atlas_map.findtext('MapBookName')=='Appalachia Field Guide'
    chosen=atlas_map.findall('Map')
    assert [page.get('Page') for page in chosen]==[str(i) for i in range(1,len(manifest)+1)]
    assert [page.findtext('MapName') for page in chosen]==[item['title'] for item in manifest]
    assert [key(page) for page in chosen]==[item['texture'] for item in manifest]
    return {key(page) for page in base_maps.findall('Map')+chosen}

assert not dest.exists()
original={path:path.read_bytes() for path in (ini,config,atlas)}
main=ET.fromstring(original[config])
main.find('./Settings/System/PageMax').text=str(len(manifest))
book_root=ET.fromstring(original[atlas])
book=book_root.find('MapBook')
assert book.findtext('MapBookName')=='Appalachia Atlas'
book.find('MapBookName').text='Appalachia Field Guide'
for old in book.findall('Map'):
    book.remove(old)
for index,entry in enumerate(manifest,1):
    page=ET.SubElement(book,'Map',{'Page':str(index)})
    directory,file=entry['texture'].rsplit('/',1)
    for k,v in {'Directory':directory.replace('/','\\')+'\\',
                'Texture':file,'MapName':entry['title'],
                'MapModName':'Appalachia Field Guide',
                'Creator':'TZMap base with researched locations'}.items():
        ET.SubElement(page,k).text=v

assert original[ini].count(b', AppalachiaAtlas.ba2, ')==1
ini_bytes=original[ini].replace(b', AppalachiaAtlas.ba2, ',f', {dest.name}, '.encode())
archives=[name.strip().decode() for name in re.search(rb'(?m)^sResourceArchive2List=([^\r\n]+)',ini_bytes)[1].split(b',')]
assert all((data/name).is_file() for name in archives if name!=source.name)
assert archives[-2:]==['InventOmaticStash-UO.ba2','HUDModLoader.ba2']
assert re.search(rb'(?m)^uTextureSize=2048\r?$',ini_bytes)
changes={ini:ini_bytes,config:write_xml(main),atlas:write_xml(book_root)}
required=book_objects(changes[config],changes[atlas])
base_texture_names=verify_ba2(existing,3)
assert len(required)==33 and len(required-base_texture_names)==30
if '--install' not in sys.argv:
    print('Preflight passed for 2 books and 32 Field Guide pages.')
    sys.exit()

assert verify_ba2(source,30,validate_data=True,capture_previews=True)|base_texture_names==required
source_hash=digest(source)
stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
temporary={path:path.with_name(f'{path.name}.{stamp}.tmp') for path in (*changes,dest)}
for path,contents in original.items():
    assert path.read_bytes()==contents
    backup=path.with_name(f'{path.name}.before-field-guide-{stamp}.bak')
    with backup.open('xb') as f:
        f.write(contents)

written=[]
try:
    shutil.copyfile(source,temporary[dest])
    assert digest(temporary[dest])==source_hash
    for path,new in changes.items():
        temporary[path].write_bytes(new)
    assert all(path.read_bytes()==before for path,before in original.items())
    os.replace(temporary[dest],dest)
    written.append(dest)
    for path in changes:
        os.replace(temporary[path],path)
        written.append(path)
    assert all((data/name).is_file() for name in archives)
    assert all(path.read_bytes()==new for path,new in changes.items())
    assert verify_ba2(dest,30)|base_texture_names==book_objects(config.read_bytes(),atlas.read_bytes())
    print('Installed Appalachia Field Guide and verified all 32 pages plus the normal map.')
    print('Verified, among others, Daily Mutated kills, Weekly Mutated events, three acquisition routes and six weapon pages.')
except BaseException:
    for path in reversed(written):
        if path in original:
            path.write_bytes(original[path])
        else:
            path.unlink()
    raise
finally:
    for temp in temporary.values():
        temp.unlink(missing_ok=True)
