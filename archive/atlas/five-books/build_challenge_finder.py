from collections import Counter
import html
import json
from pathlib import Path
import re

work=Path(__file__).parent
manifest=json.loads((work/'manifest.json').read_text())
daily=manifest[0]['pages']
catalog=json.loads((work/'challenge-index.json').read_text())

def has(slug,*terms):
    return any(re.search(r'(?:^|-)'+re.escape(word)+r'(?:-|$)',slug) for word in terms)

def route(slug):
    family=slug.split('-')[0]
    if slug=='complete-mutated-event':
        return 3,'Events 03'
    if has(slug,'mutated-enemy'):
        return 2,'Events 03 or 17'
    if has(slug,'mirelurk-eggs'):
        return 6,''
    if family in ('kill','cripple','critical','destroy','photo','deal'):
        if has(slug,'in-region','at-location'):
            return 13,''
        if has(slug,'during-daily-op'):
            return 20,'Events 17'
        if has(slug,'during-infestation','uninvited','infestation','pint-sized-phantom','reborn-pint-sized-slasher'):
            return 20,'Events 16 / Quests 08'
        if has(slug,'disturbed-grave'):
            return 20,'Quests 08'
        if has(slug,'during-event','head-hunt','grunt-hunt','alien-enemy','alien-invader','alien-drone'):
            return 20,'Events 12 or 15'
        if has(slug,'fanatic','overgrown'):
            return 20,'Events 17'
        if has(slug,'rust-raider','rusted-deathclaw','burning-deathclaw','burning-radscorpion','corrosive-stingwing','radhog'):
            return 13,'Quests 20'
        if has(slug,'super-mutant','super-mutants'):
            return 4,''
        if has(slug,'mirelurk','mirelurk-hunter'):
            return 5,'Quests 17'
        if has(slug,'scorched'):
            return 7,'Events 15 for seasonal variants'
        if has(slug,'ghoul','feral-ghoul','mole-miner','mole-miners','lost','glowing-creature'):
            return 8,''
        if has(slug,'blood-eagle','cultist','human','mutant-hound'):
            return 9,''
        if has(slug,'robot','robots','assaultron','protectron','robobrain','sentry-bot','eyebot','turret'):
            return 10,''
        if has(slug,'cryptid','deathclaw','wendigo','snallygaster','yao-guai','grafton-monster','mega-sloth','sheepsquatch','floater'):
            return 11,'Quests 16 for large creatures'
        if has(slug,'angler','gulper','insect','honey-beast','mole-rat','radscorpion','radstag','stingwing','canine','brahmin','chicken','thrasher','animals','radtoad'):
            return 12,'Quests 17-19 for more spawns'
        if has(slug,'legendary','3-star'):
            return 20,'Events 04 or 16'
        return 20,'Dailies 07 for a general enemy route'
    if family=='collect':
        if has(slug,'ore','ultracite','coal','or-scrap-item-coal'):
            return 17,'Weapons 13'
        if slug.startswith('collect-or-scrap') or has(slug,'ballistic-ammo','energy-ammo'):
            return 18,'Weapons 10-13'
        if has(slug,'brain-fungus'):
            return 14,''
        if has(slug,'wood'):
            return 17,''
        if has(slug,'raw-flux'):
            return 16,'Events 13 for blast zones'
        if has(slug,'caps','bullion','scrip','legendary-module'):
            return 16,'Weapons 18-19'
        return 16,''
    if family=='scrap':
        if has(slug,'specific-object'):
            return 17,'Dailies 16 for named items'
        return 17,''
    if family=='harvest':
        return 14,''
    if family=='catch':
        return 15,'Quests 10'
    if family in ('consume','cook','ferment'):
        return 15,''
    if family=='sell':
        if has(slug,'black-powder-pistol','missile-launcher','shotgun','ski-sword','tesla-rifle','weapon'):
            return 20,'Weapons 02-08 or 19'
        return 15,''
    if family in ('craft','mod','repair'):
        if has(slug,'fish-bits'):
            return 15,'Quests 10'
        if has(slug,'flower-crown'):
            return 18,'Events 15'
        if has(slug,'ballistic-ammo','energy-ammo','grenade','throwable'):
            return 18,'Weapons 10-13'
        return 18,''
    if family in ('build','plant','claim','simultaneously'):
        if family=='plant':
            return 19,'Dailies 14 for crops'
        return 19,'Events 15 for seasonal candy tasks' if has(slug,'candy') else ''
    if family=='complete':
        if has(slug,'daily-quest'):
            return 20,'Quests 12-13'
        if has(slug,'daily-op'):
            return 20,'Events 17'
        if has(slug,'infestation'):
            return 20,'Events 16'
        if has(slug,'grunt-hunt','head-hunt'):
            return 20,'Events 12 / Quests 07'
        if has(slug,'disturbed-grave'):
            return 20,'Quests 08'
        if has(slug,'event-in-region'):
            return 20,'Events 05-12 by region'
        if has(slug,'candy','trick-or-treat','mothman','invaders','big-bloom','meat-cook','primal-cuts','fasnacht','mischief'):
            return 20,'Events 15'
        return 20,'Events 02 or 18'
    if family=='use' and has(slug,'at-named-location','at-location'):
        return 13,''
    if family in ('use','visit') and has(slug,'camp','shelter','c-a-m-p'):
        return 19,''
    if family=='launch':
        return 20,'Quests 04 / Events 13'
    if family=='trick':
        return 20,'Events 15'
    if family in ('purchase','player'):
        return 20,'Weapons 19'
    if family in ('level','gain','rank','repeatable'):
        return 20,'Events 04 / Weapons 20'
    if family in ('join','gold','hack','pick','travel','visit','world','use'):
        return 20,''
    raise ValueError(f'Unmapped challenge family: {slug}')

def group_for(page):
    if page<=3:
        return 'Mutations'
    if page in (4,5,7,8,9,10,11,12,13):
        return 'Enemies and photos'
    if page in (6,14,16):
        return 'Gather and collect'
    if page==15:
        return 'Food and fishing'
    if page in (17,18):
        return 'Scrap and craft'
    if page==19:
        return 'C.A.M.P. and workshops'
    return 'Events and other tasks'

rows=[]
counts=Counter()
esc=lambda value:html.escape(value,quote=True)
for slug,title in catalog.items():
    page,extra=route(slug)
    assert 2<=page<=20
    counts[page]+=1
    group=group_for(page)
    page_name=daily[page-1]['title']
    link='https://fo76challenges.com/challenge/'+slug
    rows.append(f'<tr data-group="{esc(group)}" data-search="{esc(slug.replace("-"," "))}"><th scope="row">{esc(title)}</th><td><strong>Book 2, page {page:02d}</strong><span>{esc(page_name)}</span></td><td>{esc(extra) if extra else "—"}</td><td><a href="{esc(link)}" target="_blank" rel="noopener noreferrer">Challenge guide</a></td></tr>')
assert len(rows)==len(catalog)==438 and set(counts)==set(range(2,21))
def page_list(book,number):
    cells=''.join(f'<li value="{n}">{esc(entry["title"])}</li>' for n,entry in enumerate(book['pages'],1))
    return f'<details><summary>Book {number} · {esc(book["title"])}</summary><ol>{cells}</ol></details>'

template='''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fallout 76 challenge finder</title>
<style>
:root {color-scheme:dark;--bg:#141c18;--panel:#1d2b23;--gold:#ffdf91;--text:#f7f0db;--muted:#c0cdbb;--line:#45594d}
* {box-sizing:border-box}
body {margin:0 auto;padding:clamp(16px,5vw,56px);max-width:1280px;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}
header {display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:16px}
h1 {color:var(--gold);font-size:clamp(28px,5vw,48px);line-height:1.04;margin:0 0 12px}
p {margin:0 0 14px;color:var(--muted)}
a {color:var(--gold);text-underline-offset:3px}
.controls {display:grid;grid-template-columns: minmax(0,1.8fr) minmax(180px,1fr);gap:14px;margin:20px 0 12px}
label,summary {font-weight:650}
input,select {display:block;width:100%;margin-top:5px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--text);padding:11px 12px;font:inherit}
input:focus,select:focus {outline:2px solid var(--gold);outline-offset:2px}
.books {display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-bottom:24px}
details {border:1px solid var(--line);border-radius:8px;padding:8px 12px;background:var(--panel)}
summary {cursor:pointer;color:var(--gold)}
ol {padding-left:22px}
li {padding:2px 0}
.tablebox {border-radius:10px;border:1px solid var(--line);overflow:auto}
table {border-collapse:collapse;width:100%;min-width:630px}
thead {background:var(--panel);color:var(--gold)}
th,td {padding:10px 12px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
tbody th {font-weight:650}
td span {display:block;color:var(--muted)}
tbody tr:nth-child(even) {background:#19251d}
footer {margin-top:18px;color:var(--muted)}
@media(max-width:600px){.controls{grid-template-columns:1fr}}
</style>
<body>
<header><div><h1>Fallout 76 challenge finder</h1><p>Search 438 published task names and find the corresponding in-game page.</p></div>
<a href="https://fo76challenges.com/" target="_blank" rel="noopener noreferrer">See the live daily and weekly board</a></header>
<p>In Fallout 76, open the map with <strong>M</strong>. Use <strong>Home</strong> and <strong>End</strong> to change books, then <strong>PgUp</strong> and <strong>PgDn</strong> to browse pages. The challenge itself sets the current target, count, gear and team conditions.</p>
<div class="books">%%BOOKS%%</div>
<div class="controls"><label>Search exact words<input id="search" type="search" placeholder="Mirelurk eggs, fire damage, screws…" autofocus></label>
<label>Task group<select id="group"><option value="">All task groups</option>%%OPTIONS%%</select></label></div>
<p id="count" aria-live="polite">438 results</p>
<div class="tablebox"><table><thead><tr><th>Challenge</th><th>Start in Dailies and Weeklies</th><th>Also see</th><th>Details</th></tr></thead>
<tbody id="results">%%ROWS%%</tbody></table></div>
<footer>Catalogue from <a href="https://fo76challenges.com/challenges" target="_blank" rel="noopener noreferrer">Fallout 76 Challenges</a>, captured 30 November 2026. Challenge rotations and event schedules change over time.</footer>
<script>
const search = document.querySelector('#search');
const group = document.querySelector('#group');
const count = document.querySelector('#count');
const rows = [...document.querySelectorAll('#results tr')];
const normalize = text => text.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
const haystacks = rows.map(row => normalize(row.cells[0].textContent + ' ' + row.dataset.search));
function update() {
  const words = normalize(search.value).split(' ').filter(Boolean);
  let total = 0;
  rows.forEach((row, i) => {
    const visible = (!group.value || group.value === row.dataset.group) && words.every(word => haystacks[i].includes(word));
    row.hidden = !visible;
    total += Number(visible);
  });
  count.textContent = total + (total === 1 ? ' result' : ' results');
}
search.addEventListener('input', update);
group.addEventListener('change', update);
</script>
</body></html>'''
options=''.join(f'<option>{esc(name)}</option>' for name in ('Mutations','Enemies and photos','Gather and collect','Food and fishing','Scrap and craft','C.A.M.P. and workshops','Events and other tasks'))
data=template.replace('%%ROWS%%','\n'.join(rows)).replace('%%OPTIONS%%',options).replace('%%BOOKS%%',''.join(page_list(book,n) for n,book in enumerate(manifest,2)))
assert data.count('scope="row"')==438 and len(set(re.findall(r'href="https://fo76challenges.com/challenge/([^"]+)',data)))==438
(work/'Fallout 76 Challenge Finder.html').write_text(data,encoding='utf-8')
print(f"Verified {len(rows)} exact titles mapped to all 19 challenge lookup pages.")
for p,n in sorted(counts.items()):
    print(f"{p:02d} {n:3d} {daily[p-1]['title']}")
