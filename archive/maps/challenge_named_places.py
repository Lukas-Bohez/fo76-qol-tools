import json,re
from pathlib import Path
w=Path(__file__).parent
doc=json.loads((w/'guide-data.json').read_text(encoding="utf-8-sig"))
def key(text):
    return ' '.join(re.sub('[^a-z0-9 ]',' ',text.lower()).split())
known = {}
for poi in doc['Landmarks']:
    name=key(re.sub(r'^The ','',poi['Name']))
    if len(name)<8 or not re.search(r'[a-z]',name): continue
    known[name]=[poi['Name'],poi['X'],poi['Y']]
known.update({'whitespring mall':known['whitespring north entrance'],
              'harpers ferry armory':known['harpers ferry'],
              'berkeley springs castle':known['berkeley springs']})
catalog=json.loads((w/'installed-challenge-catalog.json').read_text(encoding="utf-8"))
links={}
for title in {key(x['title']) for x in catalog if x['title']}:
    if re.search(r'\b(at|near|in|around|of|visit|discover|between|from)\b',title):
        choices=[name for name in known if f' {name} ' in f' {title} ']
        if choices:
            links[title]=known[max(choices,key=len)]
(w/'challenge-named-landmarks.json').write_text(json.dumps(links,ensure_ascii=True,separators=(',',':')),encoding='ascii')
print(f'{len(links)} exact catalog titles linked to named landmarks')
