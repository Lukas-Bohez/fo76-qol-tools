from datetime import datetime
import hashlib
import io
import os
from pathlib import Path
import struct
import sys
import zlib

from PIL import Image,ImageChops,ImageDraw,ImageOps

DATA=Path(os.environ.get("FO76_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout76")) / "Data"
WORK=Path(__file__).parent
TARGET="AppalachiaVisibility.ba2"
CUSTOM=Path.home()/'Documents'/'My Games'/'Fallout 76'/'Fallout76Custom.ini'
EGG="textures/props/mirelurkeggs/mirelurkeggs01_d.dds"
BENCH="textures/furniture/workbenchtinkers/tinkers_bench_d.dds"
TOOLS="textures/furniture/workbenchtinkers/tinkers_tools_d.dds"
REQUESTS={
    DATA/"SeventySix - Textures03.ba2":{EGG},
    DATA/"SeventySix - Textures01.ba2":{BENCH,TOOLS}
}

def read_archive(path,keep=None):
    results={}
    with path.open('rb') as f:
        signature,version,kind,count,names_at=struct.unpack('<4sI4sIQ',f.read(24))
        assert signature==b'BTDX'
        f.seek(names_at)
        names=[f.read(struct.unpack('<H',f.read(2))[0]).decode('ascii').lower().replace('\\','/') for i in range(count)]
        if keep is None:
            return set(names)
        assert keep<=set(names) and (version,kind)==(1,b'DX10')
        f.seek(24)
        for name in names:
            record=struct.unpack('<I4sIBBHHHBBBB',f.read(24))
            chunks=[struct.unpack('<QIIHHI',f.read(24)) for i in range(record[4])]
            if name in keep:
                results[name]=(record,chunks)
        return results

def dds_image(width,height,bc1):
    header=bytearray(128)
    struct.pack_into('<4s7I',header,0,b'DDS ',124,0x81007,height,width,len(bc1),0,1)
    struct.pack_into('<II4s',header,76,32,4,b'DXT1')
    struct.pack_into('<I',header,108,0x1000)
    return Image.open(io.BytesIO(header+bc1)).convert('RGBA')

def dxt1(image):
    if image.width<4 or image.height<4:
        image=image.resize((max(4,image.width),max(4,image.height)),Image.Resampling.NEAREST)
    output=io.BytesIO()
    image.save(output,format='DDS',pixel_format='DXT1')
    bits=output.getvalue()
    assert bits[84:88]==b'DXT1'
    return bits[128:]

def tint(image,name):
    rgb=image.convert('RGB')
    light=ImageOps.autocontrast(ImageOps.grayscale(rgb),cutoff=1)
    if name==EGG:
        colored=ImageOps.colorize(light,'#16544c','#ecffc2',mid='#82dc77',midpoint=125)
        changed=Image.blend(rgb,colored,0.89)
    else:
        colored=ImageOps.colorize(light,'#16484e','#d1fff1',mid='#2da9a2',midpoint=123)
        changed=Image.blend(rgb,colored,0.53 if name==BENCH else 0.68)
    changed.putalpha(image.getchannel('A'))
    return changed

def build():
    payloads=[]
    sheet=Image.new("RGB",(960,696),(25,33,30))
    draw=ImageDraw.Draw(sheet)
    for i,(path,archive) in enumerate(REQUESTS.items()):
        meta=read_archive(path,archive)
        with path.open('rb') as source:
            for name in sorted(archive):
                record,chunks=meta[name]
                assert record[9]==72
                pixels=[]
                for offset,length,size,first,last,sentinel in chunks:
                    source.seek(offset)
                    original=zlib.decompress(source.read(length)) if length else source.read(size)
                    assert len(original)==size
                    position=0
                    for mip in range(first,last+1):
                        w,h=max(1,record[7]>>mip),max(1,record[6]>>mip)
                        length=max(1,(w+3)//4)*max(1,(h+3)//4)*8
                        pixels.append((w,h,original[position:position+length]))
                        position+=length
                    assert position==size
                result=[]
                for mip,(w,h,bits) in enumerate(pixels):
                    image=dds_image(w,h,bits)
                    changed=tint(image,name)
                    replacement=dxt1(changed)
                    assert len(bits)==len(replacement)
                    new_alpha=dds_image(w,h,replacement).getchannel('A')
                    old_alpha=image.getchannel('A')
                    assert ImageChops.difference(old_alpha,new_alpha).getbbox() is None,(name,mip)
                    result.append(replacement)
                    if mip==0:
                        row=len(payloads)
                        for col,texture in enumerate((image,changed)):
                            thumb=texture.convert('RGB').resize((288,203),Image.Resampling.LANCZOS)
                            sheet.paste(thumb,(col*316+20,row*230+20))
                        draw.text((648,row*230+100),Path(name).stem,fill="#ecffc2")
                payloads.append((record,chunks,name,result))
    sheet.save(WORK/"visibility-preview.jpg",quality=90)
    result=WORK/TARGET
    with result.open('wb') as f:
        first_payload=24+sum(24+24*len(chunks) for _,chunks,_,_ in payloads)
        f.write(b'\0'*first_payload)
        records=[]
        for record,sample,name,parts in payloads:
            spans=[]
            for _,_,length,first,last,sentinel in sample:
                blocks=b''.join(parts[first:last+1])
                assert len(blocks)==length
                packed=zlib.compress(blocks,5)
                spans.append((f.tell(),len(packed),length,first,last,sentinel))
                f.write(packed)
            records.append((record,spans,name))
        names_at=f.tell()
        for _,_,name in records:
            name=name.encode('ascii')
            f.write(struct.pack('<H',len(name)))
            f.write(name)
        f.seek(0)
        f.write(struct.pack('<4sI4sIQ',b'BTDX',1,b'DX10',len(records),names_at))
        for record,spans,_ in records:
            f.write(struct.pack('<I4sIBBHHHBBBB',*record))
            for span in spans:
                f.write(struct.pack('<QIIHHI',*span))
    computed=read_archive(result,{EGG,BENCH,TOOLS})
    with result.open('rb') as f:
        for record,spans in computed.values():
            assert record[9]==72
            for offset,packed,raw,*_ in spans:
                f.seek(offset)
                assert len(zlib.decompress(f.read(packed)))==raw
    print(f'Validated diffuse-only visibility BA2 with three textures: {result.stat().st_size:,} bytes.')

def install():
    result=WORK/TARGET
    content=result.read_bytes()
    names=read_archive(result)
    old=CUSTOM.read_bytes()
    active=old.split(b'sResourceArchive2List=',1)[1].splitlines()[0].decode().split(', ')
    for file in active:
        if not file.startswith('SeventySix -'):
            assert not (read_archive(DATA/file)&names), file
    assert old.count(b', HUDModLoader.ba2')==1
    updated=old.replace(b', HUDModLoader.ba2',f', {TARGET}, HUDModLoader.ba2'.encode())
    assert b'[MapMenu]' in updated and b'uTextureSize=2048' in updated
    destination=DATA/TARGET
    assert not destination.exists()
    tag=datetime.now().strftime('%Y%m%d-%H%M%S')
    with CUSTOM.with_name(f'{CUSTOM.name}.before-visibility-{tag}.bak').open('xb') as f:
        f.write(old)
    temps={p:p.with_name(f'{p.name}.{tag}.tmp') for p in (CUSTOM,destination)}
    installed=[]
    try:
        temps[destination].write_bytes(content)
        temps[CUSTOM].write_bytes(updated)
        assert CUSTOM.read_bytes()==old
        for path in (destination,CUSTOM):
            os.replace(temps[path],path)
            installed.append(path)
        assert destination.read_bytes()==content and CUSTOM.read_bytes()==updated
        assert read_archive(destination)=={EGG,BENCH,TOOLS}
        print('Installed World Visibility. Existing five map books and archives are still active.')
    except BaseException:
        for path in reversed(installed):
            if path==CUSTOM:
                path.write_bytes(old)
            else:
                path.unlink()
        raise
    finally:
        for temp in temps.values():temp.unlink(missing_ok=True)

if "--install" in sys.argv:
    install()
else:
    build()
