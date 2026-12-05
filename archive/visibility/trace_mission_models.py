import collections
import json
import re
from pathlib import Path
from loot_names import DATA,resources
from mission_contrast import choose,read_archive,OBJECTS
w=Path(__file__).parent
material_pattern=re.compile(rb'[A-Za-z0-9_\\/\-. ]+\.(?:bgsm|bgem)',re.I)
image_pattern=re.compile(rb'[A-Za-z0-9_\\/\-. ]+_d\.dds',re.I)
def norm(path,prefix):
    path=path.decode('ascii').strip().lower().replace('\\','/')
    return path if path.startswith(prefix) else prefix+path

def trace():
    models=json.loads((w/'mission-linked-models.json').read_text(encoding="utf-8"))
    references={}
    hits={}
    mesh_archives=("SeventySix - MeshesExtra.ba2","SeventySix - Meshes.ba2","SeventySix - StaticMeshes.ba2","SeventySix - MiscClient.ba2",
       "SeventySix - 00UpdateMain.ba2","SeventySix - 01UpdateMain.ba2",
       "SeventySix - GeneratedMeshes01.ba2","SeventySix - GeneratedMeshes02.ba2")
    for a in mesh_archives:
        if not (DATA/a).exists(): continue
        for model,b in resources(a,models.__contains__):
            references[model]={norm(x,'materials/') for x in material_pattern.findall(b)}
            hits[model]={norm(x,'textures/') for x in image_pattern.findall(b)}
    material_ids=set().union(*references.values())
    material_textures={}
    for a in ('SeventySix - Materials.ba2','SeventySix - 00UpdateMain.ba2','SeventySix - 01UpdateMain.ba2'):
        for n,b in resources(a,material_ids.__contains__):
            material_textures[n]={norm(x,'textures/') for x in image_pattern.findall(b)}
    known=set((w/'all-visibility-diffuse.txt').read_text(encoding='utf-8').splitlines())
    installed=read_archive(DATA/OBJECTS)|read_archive(DATA/'AppalachiaVisibility.ba2')
    allowed=re.compile(r"^textures/(props/|setdressing/|animobjects/pipboy/|interface/note/|landscape/(grass|plants)/|ammo/camera/|weapons/camera/|clothes/ring/|(?:dlc01|dlc03|dlc04)/(props|setdressing)/)")
    drop=re.compile(r"/(?:atx[^/]*|effects|light|signage|universal|furniture|decals?|architecture)/|/[^/]*(?:default|natwood|tile|matte|noise|frametext|dummy)[^/]*_d.dds")
    additions=collections.defaultdict(list)
    unmatched=[]
    for model,entries in models.items():
        textures=hits.get(model,set()).copy()
        textures.update(*(material_textures.get(mat,set()) for mat in references.get(model,())))
        eligible={n for n in textures&known if allowed.search(n) and not drop.search(n)}
        if not eligible:
            print("REMAIN",model,"materials",sorted(references.get(model,())),"diffuse",sorted(textures))
            unmatched.append((model,len(entries)))
        for n in sorted(eligible-installed):
            additions[n].append(model)
    (w/'mission-item-addon.json').write_text(json.dumps(additions,indent=2),encoding='utf-8')
    (w/'mission-unresolved-models.json').write_text(json.dumps(unmatched,indent=2),encoding='utf-8')
    print("traced",len(hits),"/",len(models),"models; new non-shared resource requests",len(additions))
    for n in sorted(additions): print(n)
    print("preview missing models",unmatched[:18])
if __name__=="__main__":
    trace()
