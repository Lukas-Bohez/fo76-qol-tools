assert.equal(select("Glowing Bog Lurker")[5],"Quarry X3");
assert.match(published()[6],/radstorm/i);
assert.equal(select("Epic - Catch a Fish in the Skyline Valley Region")[5],"Three Ponds");
assert.equal(select("Complete EN06 Guardian Encounter")[5],"Gleaming Depths");
assert.equal(select("Smelt Aluminum Ore")[5],"The Whitespring North Entrance");
assert.match(published()[6],/chemistry/i);
const catalog = require("./installed-challenge-catalog.json");
const titles = [...new Set(catalog.map(row=>row.title).filter(Boolean))];
let pins=0, instructions=0, general=0; const generalTitles=[];
for (const title of titles) {
  const result = select(title);
  assert.equal(result.length,8,title);
  assert.ok(result[4].length && result[5].length && result[6].length,title);
  if (result[5] !== "Next step (no new map pin)") pins++;
  else if (result[6].startsWith("Open Challenges to expand this task")) { general++; generalTitles.push(title); }
  else instructions++;
}
console.log("Catalog route sweep", JSON.stringify({titles:titles.length,pins,instructions,general}));


require("node:fs").writeFileSync(require("node:path").join(__dirname,"actual-coverage-general.txt"), generalTitles.sort().join("\n"));
