import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from mission_contrast import DATA, ENEMIES, OBJECTS, WORK, read_archive

config=Path.home()/"Documents"/"My Games"/"Fallout 76"/"Fallout76Custom.ini"

def hash_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()

def validate_closed():
    result=subprocess.check_output(["tasklist","/NH","/FI","IMAGENAME eq Fallout76.exe"])
    if result.lstrip().startswith(b"Fallout76.exe"):
        raise SystemExit("Fallout is open. Leave the game running and do not replace active archives.")

def install():
    validate_closed()
    source=json.loads((WORK/"mission-contrast-audit.json").read_text(encoding="utf-8"))
    before=config.read_bytes()
    active=re.search(rb'(?im)^(sResourceArchive2List[ \t]*=[ \t]*)([^\r\n]+)',before)
    assert active
    archives=[name.strip().decode("ascii") for name in active[2].split(b",")]
    added=[ENEMIES,OBJECTS]
    assert all(name in archives for name in ("AppalachiaChallengeWaypoints.ba2","AppalachiaVisibility.ba2","AppalachiaScorchedVisibility.ba2"))
    known={}
    for n in added:
        known[n]=read_archive(WORK/n)
        assert len(known[n])==source[n]["textures"]
        assert hash_file(WORK/n)==source[n]["sha256"]
    assert not (known[ENEMIES]&known[OBJECTS])
    additions=known[ENEMIES]|known[OBJECTS]
    for n in archives:
        if n.startswith("SeventySix - ") or n in added:
            continue
        overlap=read_archive(DATA/n)&additions
        assert not overlap,(n,sorted(overlap)[:10])
    archives=[n for n in archives if n not in added]
    archives.extend(added)
    after=before[:active.start(2)]+", ".join(archives).encode("ascii")+before[active.end(2):]
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
    rollback={}
    staged={}
    done=[]
    for n in added:
        dest=DATA/n
        if dest.exists() and hash_file(dest)==source[n]["sha256"]:
            continue
        temp=dest.with_name(dest.name+".contrast-stage")
        shutil.copyfile(WORK/n,temp)
        assert hash_file(temp)==source[n]["sha256"]
        if dest.exists() and hash_file(dest)!=source[n]["sha256"]:
            saved=dest.with_name(dest.name+".before-contrast-"+stamp+".bak")
            shutil.copy2(dest,saved)
            rollback[dest]=saved
        staged[dest]=temp
    if after!=before:
        saved=config.with_name(config.name+".before-mission-contrast-"+stamp+".bak")
        shutil.copy2(config,saved)
        rollback[config]=saved
        staged[config]=config.with_suffix(".mission-contrast-stage")
        staged[config].write_bytes(after)
    validate_closed()
    assert config.read_bytes()==before
    try:
        for path,temp in staged.items():
            os.replace(temp,path)
            done.append(path)
        assert config.read_bytes()==after
        for n in added:
            assert hash_file(DATA/n)==source[n]["sha256"] and read_archive(DATA/n)==known[n]
    except BaseException:
        for path in reversed(done):
            if path in rollback:
                shutil.copyfile(rollback[path],path)
            elif path!=config:
                # Any installed archive without a previous active entry is left inert.
                pass
        raise
    print("Both contrast packs are installed and active. Archive conflicts: 0.")
    for n in added:
        print(n,source[n]["textures"],"textures",source[n]["sha256"])

if __name__=="__main__":
    install()
