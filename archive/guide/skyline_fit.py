import json
import re
import statistics
from pathlib import Path
w=Path(__file__).parent
refs=json.loads((w/"skyline-refs.json").read_text(encoding="utf-8"))
landmarks=json.loads((w.parent/"f76-map-locations.json").read_text(encoding="utf-8-sig"))
def key(n):return re.sub(r"[^a-z0-9]","",n.lower()).removeprefix("the")
by={key(x["n"]):(x["x"],x["y"]) for x in landmarks}
dedup={}
for _,name,x,y,z in refs["markers"]:
    if key(name) in by and abs(x)+abs(y)>50:
        dedup.setdefault(key(name),(x,y,name))
p=[]; q=[]; k=[]
for name, (x,y,label) in dedup.items():
    p.append([x,y]); q.append(by[name]); k.append(label)
def fit(pairs):
    x,y=zip(*pairs)
    mx,my=map(statistics.mean,(x,y))
    slope=sum((a-mx)*(b-my) for a,b in pairs)/sum((a-mx)**2 for a in x)
    return slope,my-slope*mx
mask=list(range(len(p)))
for gate in (100,30,18,8):
    pairs=[fit([(p[i][axis],q[i][axis]) for i in mask]) for axis in (0,1)]
    dist=[sum((p[i][a]*s+b-q[i][a])**2 for a,(s,b) in enumerate(pairs))**0.5 for i in range(len(p))]
    mask=[i for i in range(len(p)) if dist[i]<gate]
print("Matched and inliers",len(p),len(mask),"transform",pairs)
print("Median error",statistics.median(dist[i] for i in mask))
print(sorted(zip(dist,k),reverse=True)[:15])
print(refs["jars"][:3])
print([(x["n"],x["x"],x["y"]) for x in landmarks if any(n in x["n"].lower() for n in ("trading post","rapid","south river","slumber"))][:20])
