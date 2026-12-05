import hashlib,os,re,shutil,subprocess
from datetime import datetime
from pathlib import Path
from loot_names import DATA
from scorched_visibility import TARGET,TEXTURES,read_archive
w=Path(__file__).parent
custom=Path.home()/"Documents"/"My Games"/"Fallout 76"/"Fallout76Custom.ini"
product=w/TARGET
target=DATA/TARGET
if subprocess.check_output(["tasklist","/NH","/FI","IMAGENAME eq Fallout76.exe"]).lstrip().startswith(b"Fallout76.exe"):
    raise SystemExit("Fallout is open; staged Scorched textures without editing active files.")
old=custom.read_bytes()
m=re.search(rb'(?im)^(sResourceArchive2List[ \t]*=[ \t]*)([^\r\n]+)',old)
assert m
mods=[name.strip().decode("ascii") for name in m[2].split(b",")]
assert "AppalachiaVisibility.ba2" in mods
assert read_archive(product)==TEXTURES
assert all(path.endswith("_d.dds") and "/statue/" not in path and "/clothing/" not in path for path in TEXTURES)
for archive in mods:
    if archive.startswith("SeventySix - ") or archive==TARGET: continue
    assert not (read_archive(DATA/archive) & TEXTURES),archive
if TARGET not in mods:
    mods.insert(mods.index("AppalachiaVisibility.ba2")+1,TARGET)
new=old[:m.start(2)]+", ".join(mods).encode("ascii")+old[m.end(2):]
stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
if new!=old:
    shutil.copy2(custom,custom.with_name(custom.name+".before-scorched-visibility-"+stamp+".bak"))
if target.exists() and target.read_bytes()!=product.read_bytes():
    shutil.copy2(target,target.with_name(target.name+".before-"+stamp+".bak"))
stage=target.with_suffix(".ba2.tmp")
shutil.copy2(product,stage)
os.replace(stage,target)
assert read_archive(target)==TEXTURES and target.read_bytes()==product.read_bytes()
if new!=old:
    stage=custom.with_suffix(".ini.tmp")
    stage.write_bytes(new)
    os.replace(stage,custom)
assert custom.read_bytes()==new
print("Verified active Scorched recolor, with no overlapping resources:",len(TEXTURES),hashlib.sha256(target.read_bytes()).hexdigest())
