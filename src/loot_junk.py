"""Add junk for Handmade Rifles and 5.56 ammo to both quick loot lists.

Ammo: lead, steel, gunpowder (gunpowder = cloth + acid). Rifle: wood, steel, spring,
screw, oil, gear, adhesive, copper. Heavy junk is skipped. Run with the game closed;
without --install it only prints the list.

Use --storage-recovery to keep the current manual loot list, limit automatic
looting to supplies, and switch off the optional local carry-weight check.
"""
import json, os, shutil, struct, subprocess, sys
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from esm import *

CONFIG = Path(sys.argv[sys.argv.index("--config") + 1]) if "--config" in sys.argv \
    else Path(DATA) / "inventOmaticStashConfig.json"
SUPPLIES = ["Cap", "Caps", "Bottlecap", "Bottlecaps", "Bottle Cap", "Bottle Caps",
            "5.56 Round", "Ultracite 5.56 Round", "Stimpak", "Stimpak: Diluted", "Diluted Stimpak",
            "Stimpak: Super", "Bobby Pin", "Bobby Pins", "Bobby Pin Box"]
# junk stops once taking it would push carried weight past this share of the maximum
# (needs patch_weight.py); SUPPLIES are always taken
JUNK_WEIGHT_LIMIT = 0.9
NOT_IGNORED = {"stimpak: super", "super stimpak", "stimpak super", "super stim pack"}
# heaviest piece of junk still worth carrying, per component it gives (pounds)
LIMIT = {"Lead": 3, "Gunpowder": 3, "Screw": 5, "Spring": 5, "Gear": 5, "Oil": 3, "Adhesive": 3,
         "Copper": 3, "Acid": 1, "Steel": 0.5, "Wood": 0.5, "Cloth": 0.5}
SKIP = ("zzz", "miscmod", "dlc04_miscmod", "post", "comp_", "w05_comp", "pts_", "score_", "atx_",
        "debug", "del", "cut_", "test", "p01l_test", "bulk_customer", "w05_mq", "w05_re", "burn_sq")


def storage_recovery(path, install):
    raw = path.read_bytes()
    config = json.loads(raw.decode("utf-8-sig"))
    loot = config["lootConfig"]
    transfers = config["transferConfig"]
    if not transfers:
        raise SystemExit("The existing configuration has no manual transfer profile.")
    supplies = set(loot.get("junkExempt") or SUPPLIES)
    filtered = [name for name in loot["itemNames"] if name in supplies]
    if not filtered:
        raise SystemExit("The configured loot list has no known supplies.")
    imports = [section for section in transfers if section.get("direction") == "FROM_CONTAINER"]
    if not imports:
        raise SystemExit("The existing configuration has no FROM_CONTAINER profile.")
    if loot["itemNames"] == filtered and all(section.get("junkWeightLimit", 0) == 0
                                              for section in [loot, *imports]):
        print("The storage-recovery profile is already active.")
        return

    loot["itemNames"] = filtered
    for section in [loot, *imports]:
        section["junkWeightLimit"] = 0
    print(f"Automatic loot will keep {len(filtered)} supply names. Manual loot keeps its existing list.")
    if not install:
        return

    running = subprocess.check_output(
        ["tasklist", "/NH", "/FO", "CSV", "/FI", "IMAGENAME eq Fallout76.exe"]
    )
    if b'"fallout76.exe"' in running.lower():
        raise SystemExit("Close Fallout 76 first.")
    out = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
    if b"\r\n" in raw:
        out = out.replace("\n", "\r\n")
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    backup = path.with_name(path.name + datetime.now().strftime(".before-storage-%Y%m%d-%H%M%S-%f.bak"))
    with NamedTemporaryFile(dir=path.parent, suffix=".stage", delete=False) as file:
        staged = Path(file.name)
        file.write(out.encode(encoding))
    try:
        if path.read_bytes() != raw:
            raise SystemExit("The loot configuration changed while the update was being staged.")
        with backup.open("xb") as file:
            file.write(raw)
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)
    if json.loads(path.read_text(encoding=encoding)) != config:
        raise OSError(f"Installed settings failed verification. The original is saved at {backup}.")
    print(f"Installed. Backup: {backup}")


if "--storage-recovery" in sys.argv:
    storage_recovery(CONFIG, "--install" in sys.argv)
    sys.exit(0)

e = Esm()
s = strings()


def records(group):
    for _, p, sz, f, fid, _ in e.group(group):
        yield fid, list(e.subs(p, sz, f))


def text(subs):
    return next((s.get(u32(v), "") for t, v in subs if t == b"FULL" and len(v) == 4), "")


components = {fid: text(subs) for fid, subs in records(b"CMPO")}
junk = {}
for fid, subs in records(b"MISC"):
    edid = next((z(v) for t, v in subs if t == b"EDID"), "").lower()
    name, parts = text(subs), next((v for t, v in subs if t == b"MCQP"), None)
    if not parts or not name.strip() or edid.startswith(SKIP):
        continue
    gives = [components.get(u32(parts[i:i + 4])) for i in range(0, len(parts), 8)]
    weight = next(struct.unpack_from("<f", v, 4)[0] for t, v in subs if t == b"DATA")
    # loose scrap and bulk bundles of a wanted material always count
    pure = len(gives) == 1 and gives[0] in LIMIT and edid.startswith(("c_", "bulk_"))
    if pure or any(g in LIMIT and weight <= LIMIT[g] + 0.01 for g in gives):
        junk[name] = max(weight, junk.get(name, 0))

names = sorted(junk)
print(len(names), "junk names:", ", ".join(names))
if "--install" not in sys.argv:
    sys.exit("\nDry run only.")
if "Fallout76.exe" in subprocess.check_output(["tasklist", "/NH", "/FI", "IMAGENAME eq Fallout76.exe"], text=True, errors="ignore"):
    sys.exit("Close Fallout 76 first.")

raw = CONFIG.read_bytes()
config = json.loads(raw.decode("utf-8-sig"))
if not config.get("transferConfig"):
    # first run: F transfers from any container; corpse auto loot moves to F7 so
    # that one key press never runs both
    loot = config["lootConfig"]
    config["transferConfig"] = [{
        "name": "Take supplies", "enabled": True, "debug": False, "testRun": False, "showButton": True,
        "showMessage": True, "closeMenu": False, "hotkey": "F", "direction": "FROM_CONTAINER",
        "matchMode": "EXACT", "itemNames": [], "ignoreItemNames": list(loot.get("ignoreItemNames", [])),
        "transferLegendaries": [], "maxItems": 0, "delay": 175}]
    loot.update(enabled=True, autoExecute=True, matchMode="EXACT", hotkey="F7", showButton=False,
                transferLegendaries=[])
assert len(config["transferConfig"]) == 1, "expected exactly one transfer entry"
for section in (config["lootConfig"], config["transferConfig"][0]):
    assert section["matchMode"] == "EXACT"
    section["itemNames"] = SUPPLIES + [n for n in names if n not in SUPPLIES]
    section["ignoreItemNames"] = [n for n in section["ignoreItemNames"] if n.lower() not in NOT_IGNORED]
    section["junkWeightLimit"] = JUNK_WEIGHT_LIMIT
    section["junkExempt"] = SUPPLIES
out = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
if b"\r\n" in raw:
    out = out.replace("\n", "\r\n")
backup = CONFIG.with_name(CONFIG.name + ".before-junk-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".bak")
shutil.copy2(CONFIG, backup)
CONFIG.write_bytes(out.encode("utf-8"))
check = json.loads(CONFIG.read_text(encoding="utf-8"))
assert check["lootConfig"]["itemNames"] == check["transferConfig"][0]["itemNames"]
assert check["lootConfig"]["junkExempt"] == check["transferConfig"][0]["junkExempt"] == SUPPLIES
blocked = [n for n in check["lootConfig"]["itemNames"] if any(i.lower() in n.lower() for i in check["lootConfig"]["ignoreItemNames"])]
print("\nInstalled. Backup:", backup.name, "| blocked by ignore list:", blocked)
