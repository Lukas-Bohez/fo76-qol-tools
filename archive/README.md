# Earlier Fallout 76 source

This directory preserves source from earlier versions of the Appalachia maps,
guide, and visibility tweaks. The later challenge picker, companion app,
and texture builder are in [`src`](../src/).

| Folder | Contents | Local inputs |
| --- | --- | --- |
| [`atlas`](atlas/) | Atlas and field guide renderers, five-book page definitions, UniMap installers, and the browser challenge finder generator. | A local UniMap installation, the map mods and texture archives referenced by the scripts, and a map-location table. The finder also uses a generated challenge index. |
| [`maps`](maps/) | Challenge routing rules, camera waypoints, map and HUD patch generators, and offline route checks. | Local UniMap and HUD scripts exported with JPEXS, generated route data, and the challenge catalog from the game. |
| [`guide`](guide/) | Curated guide routes and Skyline Valley map and jar data builders. | A local map-location table and map images. |
| [`visibility`](visibility/) | The green beaker and egg textures, Scorched skin treatment, enemy and quest-object contrast builders, and model tracing. | The original game archives. The broad contrast builder also uses the output of the earlier green-item and Scorched builders and the compiled `TextureContrast.cs` processor. |

These are source snapshots from the original setup. File names and expected paths
are visible in each script. Set `FO76_DIR` to the installed game directory on Windows
and keep current backups before running scripts named `install_*`. A number of the
map and guide scripts expect generated inputs from earlier steps in the same folder.

[`Fallout76Custom.example.ini`](Fallout76Custom.example.ini) records the final archive
order and map settings. [`Fallout76Prefs.example.ini`](Fallout76Prefs.example.ini)
records the performance changes as a settings fragment for an existing INI.

Game assets, generated catalogs and binaries, and copies of third-party mods stay
outside the repository. The archive scripts use those inputs from a local workspace.
