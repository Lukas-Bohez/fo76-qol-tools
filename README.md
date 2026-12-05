# Fallout 76 quality-of-life tools

Add-ons I put together for my own Fallout 76 setup, built on top of existing community
mods and the game's own data files.

## What it does

**Filtered quick loot** (extends Invent-O-Matic Stash)

- Loots caps, 5.56 rounds, Stimpaks, bobby pins and the junk needed to craft Handmade
  Rifles and their ammo, from corpses and containers.
- The optional carry-weight check can stop junk at 90% of carry capacity. The final
  setup switched it off, kept the manual loot list on **F**, and limited automatic
  loot to supplies.
- The junk list is generated from the game's records (which item scraps into which
  component), with weight limits per component, not typed by hand.

**Appalachia Guide** (Windows companion app, C# / WPF)

- "Where do I buy this?": vendors per item with the chance they stock it, and floor-plan
  routes from the Whitespring fast travel point.
- "Where do I pick this up?": placed spots for gatherable items with north-up floor plans.
- Daily and weekly challenge list: add yours from the game's own challenge records (you
  copy what your game shows; the active set is chosen by the server), tick them off, and
  jump to the matching enemy route or item finder ("Kill Insects" leads to fixed bloodbug
  spawns).
- "This is unclear" notes, saved locally and shown again at the same route stop.
- Always-on-top minimap (Ctrl+Alt+N) with place names, target, distance and direction.
  You click where you are: it deliberately does not read the game's memory, so it does
  not follow you.
- "Show on map": a finder result or route stop appears on the Guide's map (indoor places
  at their outside entrance), and the in-game map places your waypoint there the next
  time it is open. The Guide only writes a small file that expires after ten minutes; the
  map mod reads it.

**In-game challenge list** (map screen)

- Press K on the map to list your unfinished daily, weekly and tracked challenges, as the
  game reports them, with progress and the suggested spot.
- Click one, or use the arrow keys and Enter, to place the waypoint. Nothing is chosen
  for you.

The newest map features (this list and "Show on map") compile and pass the script
comparison checks, but have not been verified in game yet.

**Appalachia target contrast** (in-game textures)

- Gives visible enemies and shared faction outfits more contrast. Uses brighter colors
  for quest objects, challenge pickups, harvestables, and interactable devices.
- Follows enemy outfits, quest aliases, and challenge records to their models and
  textures in the local game files. The audit identifies which resources were selected
  and which targets could not be resolved.
- Colors follow the model's texture. Anything sharing a texture receives the same color.
  The original texture sizes, transparency, and mip levels are preserved.
- The tested World Pets build produced 831 additional textures on my existing
  mod profile. The archive and load order passed offline checks. The appearance in game
  is still unverified.

## Technical notes

- `esm.py` is a small read-only parser for the game's `SeventySix.esm` records and BA2
  archives, including compressed records and localized strings.
- `build_shops.py` computes walking routes over the game's navigation meshes and stock
  probabilities from leveled lists.
- `build_challenges.py` extracts daily, weekly and other challenges with their counts, places fixed insect spawns on the map by
  fitting world coordinates to known landmarks, and builds the minimap image.
- `build_places.py` resolves interiors to the door outside, also through other interiors.
- `patch_pin.py` adds the waypoint reader to the map script. It sits on top of my
  challenge-waypoint map mod, which is not included because it is built from a
  decompiled third-party script; the added code is all in this file.
- `patch_picker.py` adds the challenge list on top of that, drawn in ActionScript. It
  blocks map input while open and refuses to install if anything outside the intended
  lines changed.
- `patch_weight.py` adds the weight limit by changing the AVM2 bytecode of **one method**
  in the loot mod's SWF. It refuses to run while the game is open or if already applied,
  checks that the bytecode diff contains only its own additions, writes nothing without
  `--install`, and backs up the archive first.

## Working within existing projects

The loot features extend **Invent-O-Matic Stash** by
[manson_ew2](https://www.nexusmods.com/fallout76/mods/698), in its
[unofficial version by MsZelia](https://www.nexusmods.com/fallout76/mods/2335). The goal
was to change as little of it as possible: configuration where that was enough, and a
single targeted patch where it was not. All credit for the mod itself goes to its authors.

**No third-party mod files, decompiled code or game assets are included here.** You need
your own copy of the game and the mod.

## Usage

Requirements: Windows, Fallout 76, Python 3 (Pillow for the `build_*` scripts). The
weight patch also needs Java and [JPEXS FFDec](https://github.com/jindrapetrik/jpexs-decompiler).
Close the game first.

```powershell
$env:FO76_DIR = "C:\Program Files (x86)\Steam\steamapps\common\Fallout76"
$env:FFDEC_JAR = "C:\path\to\ffdec-cli.jar"
cd src
python loot_junk.py            # preview the junk list
python loot_junk.py --install  # write it to the mod's config (with backup)
python patch_weight.py         # dry run of the weight limit patch
python patch_weight.py --install
```

### Build the contrast archive

Use Windows, Python 3.11 or later with Pillow, and the .NET Framework C# compiler.
Set `FO76_DIR` as above. If the game stores `Fallout76Custom.ini` outside the usual
Documents folder, set `FO76_CONFIG` to the full path of that INI.

Run these commands from `src` with Fallout 76 closed.

```powershell
python -m pip install Pillow
New-Item -ItemType Directory -Force contrast-build | Out-Null
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /optimize+ /out:contrast-build/TargetTextureContrast.exe TargetTextureContrast.cs
python build_contrast.py --pack
python verify_contrast.py
python install_contrast.py --install
python install_contrast.py --check
```

The build reads your game files and writes the BA2, a preview, and a coverage report
to `contrast-build`. Run `python build_contrast.py` to generate a scan report without
building a BA2. Run `python install_contrast.py` to preview installation without
writing to the game. The installer checks for overlaps with the active custom archive
list and backs up each existing file it replaces. To remove the overlay, remove
`AppalachiaTargetContrast.ba2` from `sResourceArchive2List` while the game is closed.

### Restore the final loot settings

Run the storage-recovery profile against an existing Invent-O-Matic configuration.
It requires the JSON configuration and can run after Fallout has been uninstalled.

```powershell
python loot_junk.py --config "C:\path\to\inventOmaticStashConfig.json" --storage-recovery
python loot_junk.py --config "C:\path\to\inventOmaticStashConfig.json" --storage-recovery --install
```

The change applies to loot taken from containers. Fallout 76 handles regular Stash
capacity and Fallout 1st access to Scrapbox deposits. See [Bethesda's Scrapbox help](https://help.bethesda.net/app/answers/detail/a_id/48688/).

## Earlier source

The [source archive](archive/README.md) contains the original five-book map pages,
map and HUD patch scripts, guide data builders, and the earlier contrast tools.

## Limits

- This repository is a source showcase more than an installer. The companion app does not
  build from it alone: its guide text, map images and generated data are not included,
  because they come from the game or from third parties. `build_shops.py` also needs the
  guide data and map image, and `build_challenges.py` the guide data.
- Item names assume the English game. A game patch or mod update can break the tools.

## How it was built

I set the requirements and playtested in game; most of the code was written with AI coding
assistants (Claude Code and OpenAI Codex).

## Disclaimer

Unofficial and not affiliated with or endorsed by Bethesda. Fallout 76 does not officially
support mods; use at your own risk.

## License

MIT for the code in this repository. See [LICENSE](LICENSE).
