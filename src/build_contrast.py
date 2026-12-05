"""Find visible enemy and quest assets and build a contrast archive from the installed game."""

import argparse
import collections
import json
import re
import struct
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from contrast_archive import (
    DATA,
    FORMATS,
    localized,
    pack,
    read_archive,
    resources,
    texture_sources,
)
from contrast_config import REPORT, TARGET, WORK, occupied_textures
from esm import Esm

UINT = struct.Struct("<I")


def clean(value):
    return value.split(b"\0", 1)[0].decode("utf-8", "replace")


FAMILIES = {
    0: (
        "bloatfly",
        "honeybeast",
        "molerat",
        "mosquito",
        "radturkey",
        "radpheasant",
        "radroach",
        "radscorpion",
        "radtoad",
        "stingwing",
        "tick",
        "firefly",
        "dlc04/cavecricket",
        "dlc04/radant",
        "dlc04/radrat",
        "dlc03/angler",
        "dlc03/gulper",
        "dlc03/hermit",
        "dlc03/mutatedwolf",
        "dlc03/thedeepone",
        "dlc03/toughmirelurk",
        "dlc03/youguaighoul",
        "dlc03/radstagghoul",
        "dlc03/radchicken",
        "dlc03/radrabbit",
        "mirelurk",
        "mirelurkhunter",
        "mirelurkking",
        "mirelurkqueen",
        "radstag",
        "radhog",
        "viciousdog",
        "fox",
        "frog",
        "opossum",
        "radsquirrel",
        "radbeaver",
        "vulture",
        "yaoguai",
        "megasloth",
        "floater",
    ),
    1: (
        "alien",
        "bluedevil",
        "deathclaw",
        "flatwoodsmonster",
        "graftonmonster",
        "jerseydevil",
        "mothman",
        "ogua",
        "scorchbeast",
        "sheepsquatch",
        "snallygaster",
        "ultraciteabomination",
        "wanamingo",
        "wendigo",
        "wendigocolossus",
        "zetaninvader",
        "scorchtongue",
        "gutpuker",
        "stormboss",
    ),
    2: (
        "supermutant",
        "supermutantbehemoth",
        "fevhound",
        "feralghoul",
        "dlc03/feralghoul",
        "moleminer",
        "storm_lost",
        "trogg",
        "scorched",
    ),
    3: (
        "assaultron",
        "protectron",
        "sentrybot",
        "eyebot",
        "handy",
        "nanny",
        "zetandrone",
        "dlc03/robobrain",
        "dlc04/botcolors",
        "dlc04/misterhandy",
        "turretfreestanding",
        "turretmilitary",
        "turretmounted",
        "antiairturret",
        "createabot",
        "robots",
        "pioneer",
    ),
}
FAMILY_PALETTE = {name: index for index, families in FAMILIES.items() for name in families}

EXCLUDE = re.compile(
    r"gore|bloodspatter|meatcap|dismember|/corpse|/statue|/atx|_atx|/pet_|_worldpet|/vaulttecvan|operatorblood|_decals?|_fx_|_mask_|_glassmask"
)

PICKUPS = {b"MISC", b"KEYM", b"NOTE", b"BOOK", b"ALCH", b"INGR"}
INTERACTIONS = {b"ACTI", b"CONT", b"TERM", b"FLOR", b"FURN", b"DOOR", b"STAT"}
FACTION = re.compile(
    r"blood.?eagle|cultist|fanatic|rust.?raider|free.?radical|communist|gang.?captain|head.?hunt|(?:hide_.*drifter)|interloper|ghoul.*reaver|skin.?thief",
    re.I,
)
NONCOMBAT = re.compile(
    r"^(?:z{2,}|cut_|dev|debug|test|deleted|del_|dummy|player|atx_)|corpse|(?:workshop|world|camp)pet|template_(?:stats|spells)|[\W_]dead[\W_]",
    re.I,
)
NAMED_OBJECT = re.compile(
    r"quest(?:item|object|pickup|collect|ingredient|sample|key|clue|prop)|evidence|"
    r"research.?data|access.?card|access.?key|keycard|biometric|transponder|prosnap|holotape|"
    r"mirelurk.*egg|deathclaw.*egg|mothman.*egg|brain.?in.?jar|ab[a-z]*intel|intel.?briefcase|"
    r"fancy.?glass|vacuum.?tube|radio.?jammer|circuit.?board|bounty.*(?:token|clue|poster)|"
    r"lost.?severed.?hand|expedition.*(?:cargo|cache|supplies)|medical.?scanner|biomedical|"
    r"contaminated|irradiated.?ore|core.?agitator|fuel.?canister|pressure.?gauge|venison.?radstag",
    re.I,
)
DEDICATED = re.compile(
    r"^(?:w0[1-9]_|e0[1-9][a-z]?_|p0[1-9][a-z]?_|burn_|storm_|"
    r"raid_|qst_|mq[0-9]|sq[0-9]|mqs_|dv_[ms]q|sld_|sh_|ac_|xpac_|infest_|lode_|gi_|"
    r"seas[0-9]|invaders|fasnacht|zax_|bos_|ord_|fo76_|dlc0[1-9]_)",
    re.I,
)
EQUIPMENT = re.compile(
    r"headwear|hood|helmet|mask|breather|suit|uniform|coverall|robe|outfit|"
    r"powerarmor|bandana|fatigues|cap(?:hat|tain)|raider|cult|fanatic|hazmat",
    re.I,
)
SHARED_WORLD = re.compile(
    r"/(?:architecture|effects|sky|terrain|interface|previs|landscape/ground|"
    r"building|lights|dungeons|weathers|water|signage|walls|floors|ceiling|shadow|collision)/|"
    r"(?:marker|dummy|invisible|trigger|vehicle|wreck|world.?map|fog.?volume|cloud|light.?bulb|"
    r"generic.?door|animated.?door|garage.?door|wall.?terminal|secret.?door)",
    re.I,
)
ACTIVATION = re.compile(
    r"box|crate|sack|bag|cage|jar|nest|egg|plant|gauge|generator|core|terminal|"
    r"button|console|radio|relay|beacon|canister|cache|key|lever|switch|valve|pedestal|machine|"
    r"satchel|trap|bait|pressure|tube|sample|fuse|briefcase|supply|container|object|quest|"
    r"scanner|reader|component|pod|signal|panel|module|boiler|pump|computer|jukebox|tape|"
    r"bottle|capsule|note|cracker|stove|transmitter|excavator|workbench|repair|receiver|"
    r"fridge|locker|dispenser|ore|nest|receptacle|vent|ingredient|experiment|chute|evidence|"
    r"target|bomb|defuser|extractor|grinder|reactor|mixer|meat|sprayer|pouch|hand.?print|registration|antenna",
    re.I,
)
CDD = re.compile(rb"[A-Za-z0-9_\\/\-. ]+\.dds", re.I)
MAT = re.compile(rb"[A-Za-z0-9_\\/\-. ]+\.(?:bgsm|bgem)", re.I)
ARCHIVE = re.compile(
    r"SeventySix - (?:Materials|Meshes(?:Extra)?|StaticMeshes|MiscClient|GeneratedMeshes\d+|\d+Update(?:Main|Stream))\.ba2"
)
BASE_TEXTURE = re.compile(
    r"^textures/(?:actors|armor|clothes|props|setdressing|dlc\d+|weapons|landscape|atx|animobjects|ammo|interface/note|special|gore|vehicles|ore)/"
)
DIFFUSE = re.compile(r"(?:_d|_diffuse|_albedo|_basecolor|_base_color)\.dds$", re.I)
ENEMY_PARTS = (
    (
        3,
        "Robobrain robot components",
        re.compile(
            r"^textures/dlc01/actors/robobrain/robobrain(?:arms|body|bottom|hands|head|tracks)(?:"
            r"|black|blue|bluedk|bluelt|brown|gray|graydk|greendk|greenlt|greenltolive|orange|pink|red|white|yellow|aqua|manilla|_fortune)_d\.dds$"
        ),
    ),
    (
        3,
        "Enclave weapon turrets",
        re.compile(
            r"^textures/actors/atx/turret/enclave/(?:atx_enclave_turret|enclaveeye)[^/]*_d\.dds$"
        ),
    ),
)
PRIORITY_PICKUP = re.compile(
    r"^(?:Bobby Pin(?: Box)?|Salt Shaker|Pepper Shaker|Beaker|Microscope|"
    r"Broken ProSnap(?: Deluxe)? Camera|Camera Film|Mirelurk Egg|Deathclaw Egg|Mothman Egg|"
    r"Stimpak(?:: Diluted|: Super| Diffuser)?|Blood Pack|Toxic Water|InstaMash|"
    r"Salt|Pepper|Clean Salt Shaker|Bowl of Salt|Fragmentation Grenade|Technical Data|Bloatfly Gland|Bloodbug Proboscis|"
    r"Radroach Meat|Stingwing Barb|Tick Blood Sac|Wendigo Teeth|Abraxodyne Intel|Irradiated Ore|Coal|Blight|Bright Blight|"
    r"National Radio Astronomy Research Center Keycard|Silo Code Piece|Nuclear Keycard)$",
    re.I,
)
HARVEST_EXCEPTIONS = {
    "textures/dlc03/landscape/trees/blight01_d.dds",
    "textures/dlc03/landscape/trees/floraradblight_d.dds",
}
MAP_LAYER = re.compile(r"/map(?:s|menu)?/|paper.?map|maptile", re.I)
OBJECT_CHANNELS = re.compile(
    r"_(?:n|l|s|m|g|glow|sk|r|a|o|ao|rma|mask|spec|rough|height|normal|emittance|emissive|cubemap)(?:\.|_)",
    re.I,
)


def path_name(value, prefix):
    path = clean(value).replace("\\", "/").lower().strip()
    return path if path.startswith(prefix) else prefix + path


def fid(data, offset=0):
    return UINT.unpack_from(data, offset)[0] if len(data) >= offset + 4 else None


def conditions(parts):
    for tag, value in parts:
        if tag == b"CTDA" and len(value) >= 24:
            yield fid(value, 8), fid(value, 12), fid(value, 16), fid(value, 20)


def info():
    by_id = {}
    quests = []
    challenges = []
    races = {}
    aliases = collections.defaultdict(list)
    targets = collections.defaultdict(list)
    harvested = {}
    strings = localized()
    kinds = (
        PICKUPS
        | INTERACTIONS
        | {
            b"QUST",
            b"CHAL",
            b"RACE",
            b"NPC_",
            b"MSWP",
            b"OTFT",
            b"ARMO",
            b"ARMA",
            b"TXST",
            b"FLST",
            b"LVLI",
            b"LVLN",
            b"KYWD",
            b"WEAP",
            b"AMMO",
            b"OMOD",
        }
    )
    esm = Esm()
    with esm.f, esm.m:
        for kind, pos, size, flags, form, _ in esm.walk(0, esm.size):
            if kind not in kinds:
                continue
            if flags & 0x20:
                continue
            parts = list(esm.subs(pos, size, flags))
            data = dict(parts)
            ed = clean(data.get(b"EDID", b""))
            name = strings.get(fid(data.get(b"FULL", b"")), "")
            if kind == b"CHAL":
                if (
                    name
                    and ed
                    and not NONCOMBAT.search(ed)
                    and fid(data.get(b"CNAM", b"")) in {0, 1, 2, 4, 5}
                ):
                    challenges.append(
                        (name, ed, clean(data.get(b"SNAM", b"")), list(conditions(parts)))
                    )
                continue
            if kind == b"QUST":
                if not ed or NONCOMBAT.search(ed) or not (name or DEDICATED.search(ed)):
                    continue
                qlabel = name or ed
                objectives = {fid(value) for tag, value in parts if tag == b"QSTA"}
                quests.append((qlabel, ed))
                current = None
                alias_name = ""
                for tag, value in parts:
                    if tag == b"ALST":
                        current = fid(value)
                        alias_name = ""
                    elif tag in {b"ALED", b"ALLS"}:
                        current = None
                    elif current is not None:
                        if tag == b"ALID":
                            alias_name = clean(value)
                        elif tag in {b"ALFR", b"ALCO", b"ALUA"}:
                            destination = aliases if tag == b"ALFR" else targets
                            destination[fid(value)].append(
                                (qlabel, ed, alias_name, current in objectives)
                            )
                        elif (
                            tag == b"CTDA"
                            and current in objectives
                            and len(value) >= 24
                            and fid(value, 8) in {72, 372}
                        ):
                            targets[fid(value, 12)].append((qlabel, ed, alias_name, True))
                continue

            bits = {"kind": kind, "ed": ed, "name": name}
            model_tags = (
                {b"MODL"}
                if kind in PICKUPS | INTERACTIONS | {b"WEAP", b"AMMO"}
                else ({b"MOD2", b"MOD3"} if kind in {b"ARMA", b"ARMO"} else set())
            )
            bits["models"] = {
                path_name(value, "meshes/")
                for tag, value in parts
                if tag in model_tags and clean(value).lower().endswith(".nif")
            }
            ref_tags = {
                b"NPC_": {b"RNAM", b"WNAM", b"TPLT", b"DOFT"},
                b"ARMO": {b"MODL", b"TNAM"},
                b"ARMA": {b"NAM0", b"NAM1", b"NAM2", b"NAM3"},
                b"RACE": {b"WNAM"},
                b"OTFT": {b"INAM"},
                b"FLST": {b"LNAM"},
                b"OMOD": {b"LNAM"},
            }.get(kind, set())
            bits["refs"] = [
                (tag, fid(value)) for tag, value in parts if tag in ref_tags and len(value) == 4
            ]
            bits["swaps"] = {
                fid(value)
                for tag, value in parts
                if tag in {b"MODS", b"MO2S", b"MO3S"} and len(value) == 4
            }
            bits["materials"] = {
                path_name(value, "materials/")
                for tag, value in parts
                if kind == b"MSWP"
                and tag == b"SNAM"
                and clean(value).lower().endswith((".bgsm", ".bgem"))
            }
            bits["diffuse"] = {
                path_name(value, "textures/")
                for tag, value in parts
                if kind == b"TXST" and tag == b"TX00" and clean(value).lower().endswith(".dds")
            }
            if kind in {b"LVLI", b"LVLN"}:
                bits["refs"] = [
                    (tag, fid(value, 0 if len(value) == 4 else 4))
                    for tag, value in parts
                    if tag == b"LVLO"
                ]
            if kind == b"RACE":
                races[form] = bits
                bits["projects"] = {
                    path_name(value, "meshes/").removeprefix("meshes/actors/").split("/")[-2]
                    for tag, value in parts
                    if tag == b"MODL"
                    and clean(value).lower().endswith(".hkx")
                    and path_name(value, "meshes/").startswith("meshes/actors/")
                }
            if kind == b"FLOR" and (harvest := fid(data.get(b"PFIG", b""))):
                harvested[form] = harvest
            bits["keywords"] = (
                {
                    fid(value, i)
                    for tag, value in parts
                    if tag == b"KWDA" and len(value) % 4 == 0
                    for i in range(0, len(value), 4)
                }
                if kind in PICKUPS | {b"FLOR", b"ACTI", b"CONT"}
                else set()
            )
            by_id[form] = bits
        for kind, pos, size, flags, form, _ in esm.walk(0, esm.size):
            if kind not in {b"REFR", b"ACHR"} or form not in aliases or flags & 0x20:
                continue
            parts = dict(esm.subs(pos, size, flags))
            base = fid(parts.get(b"NAME", b""))
            if base in by_id:
                targets[base].extend(aliases[form])
                if (mat := fid(parts.get(b"XMSP", b""))) in by_id:
                    by_id[base]["swaps"].add(mat)
    return by_id, quests, challenges, races, targets, harvested


def archive_paths():
    return sorted(
        (p for p in DATA.glob("SeventySix - *.ba2") if ARCHIVE.fullmatch(p.name)),
        key=lambda p: ("Update" in p.name, p.name),
    )


def asset_database(model_names, extra_materials):
    meshes = {}
    for archive in archive_paths():
        if "Materials" in archive.name:
            continue
        for name, blob in resources(archive.name, model_names.__contains__):
            meshes[name] = (
                {path_name(s, "materials/") for s in MAT.findall(blob)},
                {path_name(s, "textures/") for s in CDD.findall(blob) if DIFFUSE.search(clean(s))},
            )
    material_names = set(extra_materials)
    for mats, _ in meshes.values():
        material_names.update(mats)
    materials = {}
    for archive in archive_paths():
        if "Materials" not in archive.name and "Update" not in archive.name:
            continue
        for name, blob in resources(archive.name, material_names.__contains__):
            matches = list(CDD.finditer(blob))
            valid = []
            for match in matches:
                start = match.start()
                # BGSM texture filenames are stored as length-prefixed strings.
                if start >= 4 and fid(blob, start - 4) in (len(match[0]), len(match[0]) + 1):
                    valid.append(path_name(match[0], "textures/"))
            diffuse = {path_name(m[0], "textures/") for m in matches if DIFFUSE.search(clean(m[0]))}
            if valid and not OBJECT_CHANNELS.search(valid[0]):
                diffuse.add(valid[0])
            materials[name] = diffuse
    return meshes, materials


def eligible_texture(name, enemy):
    if (
        not BASE_TEXTURE.search(name)
        or (SHARED_WORLD.search(name) and not name.startswith("textures/interface/note/"))
        or MAP_LAYER.search(name)
    ):
        return False
    if OBJECT_CHANNELS.search(name.split("/")[-1]) and not DIFFUSE.search(name):
        return False
    if name not in HARVEST_EXCEPTIONS and re.search(
        r"/landscape/(?:trees|rocks|cliffs|terrain|ground)/|/comicsandmagazineshighres/", name
    ):
        return False
    if enemy:
        if EXCLUDE.search(name) and not re.search(r"/(?:atx/)?turret|/lb_.*bot", name):
            return False
        if not name.startswith(
            (
                "textures/actors/",
                "textures/armor/",
                "textures/clothes/",
                "textures/atx/actors/",
                "textures/props/",
                "textures/dlc",
            )
        ):
            return False
        if re.search(
            r"/(?:character|shared|basehuman|commonwealth|underwear|human|ghoulmale|ghoulfemale)/|"
            r"^(?:textures/props/.*)(?:meat|gore|robotpart)|/(?:eyebrow|eyelash|mouth|teeth|cat|cat_pet|owl)/",
            name,
        ):
            return False
    return True


def candidates(data, challenges, races, targets, harvested):
    enemies = collections.defaultdict(set)
    objects = collections.defaultdict(set)

    def lookup(ref):
        return data.get(ref, {})

    @lru_cache(maxsize=None)
    def expand_list(ref):
        found = set()
        todo = [ref]
        while todo:
            current = todo.pop()
            if current in found:
                continue
            found.add(current)
            node = lookup(current)
            if node.get("kind") in {b"FLST", b"LVLI", b"LVLN"}:
                todo.extend(link for _, link in node["refs"] if link)
        return found

    @lru_cache(maxsize=None)
    def armor(ref):
        found = set()
        todo = [ref]
        while todo:
            current = todo.pop()
            if current in found or lookup(current).get("kind") not in {
                b"ARMO",
                b"ARMA",
                b"OTFT",
                b"LVLI",
                b"FLST",
                b"TXST",
            }:
                continue
            found.add(current)
            todo.extend(link for _, link in data[current]["refs"] if link)
        return found

    keyword_items = collections.defaultdict(set)
    names = collections.defaultdict(set)
    for ref, node in data.items():
        if node["kind"] not in PICKUPS | {b"FLOR", b"ACTI", b"CONT"}:
            continue
        if NONCOMBAT.search(node["ed"]):
            continue
        for keyword in node["keywords"]:
            keyword_items[keyword].add(ref)
        if node["name"] and node["kind"] in PICKUPS | {b"FLOR"}:
            name = re.sub(r"[^a-z0-9 ]", "", node["name"].lower()).strip()
            if len(name) > 3:
                names[name].add(ref)
    for title, ed, stat, conds in challenges:
        plain = re.sub(r"^epic\s*[-–:]\s*", "", title.lower())
        if not re.match(
            r"collect |scrap |drink |eat |consume |harvest |find |pick |gather |take (?:a|an) (?!photo|camera|picture)|"
            r"cook |craft |use ",
            plain,
        ):
            continue
        normalized = re.sub(r"[^a-z0-9 ]", "", plain)
        # Exact form and form-list condition parameters are more reliable than text.
        for function, ref, _, _ in conds:
            node = lookup(ref)
            if function in {72, 372} and node.get("kind") in PICKUPS | {b"FLOR", b"FLST", b"LVLI"}:
                for member in expand_list(ref):
                    if lookup(member).get("kind") in PICKUPS | {b"FLOR"}:
                        objects[member].add(("Challenge", title))
            elif function == 560 and 0 < len(keyword_items.get(ref, ())) <= 80:
                for member in keyword_items[ref]:
                    objects[member].add(("Challenge category", title))
        # Some consumables and salvage have no explicit base form condition.
        for noun in re.split(r"\s+(?:at|in|while|from|using)\s+|\s+and\s+", normalized):
            noun = re.sub(
                r"^(?:collect|scrap|drink|eat|consume|harvest|find|pick|gather|cook|craft|use|take) ",
                "",
                noun,
            )
            noun = re.sub(r"^(?:up |a |an |some |the |\d+ )+", "", noun).strip()
            for variant in (
                noun,
                noun.rstrip("s"),
                noun[:-3] + "y" if noun.endswith("ies") else noun,
            ):
                for member in names.get(variant, ()):
                    objects[member].add(("Named challenge pickup", title))
    for base, links in targets.items():
        for label, ed, alias, is_objective in links:
            for ref in expand_list(base):
                node = lookup(ref)
                kind = node.get("kind")
                if not kind or kind == b"NPC_":
                    continue
                if kind in PICKUPS or (
                    kind in INTERACTIONS
                    and (
                        NAMED_OBJECT.search(node["ed"] + " " + alias)
                        or is_objective
                        and (
                            kind in {b"ACTI", b"CONT", b"TERM", b"FLOR", b"FURN", b"STAT"}
                            and ACTIVATION.search(node["ed"] + " " + alias)
                            or kind == b"DOOR"
                            and re.search(
                                r"quest|hatch|vault.?door|security.?door",
                                node["ed"] + " " + alias,
                                re.I,
                            )
                        )
                    )
                ):
                    objects[ref].add(
                        ("Quest objective" if is_objective else "Quest reference", label)
                    )
    for ref, node in data.items():
        kind = node["kind"]
        ed = node["ed"]
        label = node["name"] or ed
        priority = PRIORITY_PICKUP.fullmatch(label)
        if NONCOMBAT.search(ed) and not (priority and ed.lower().startswith("playerhouse")):
            continue
        if (
            (kind in PICKUPS | INTERACTIONS or kind == b"WEAP" and priority)
            and node["models"]
            and ed
        ):
            if PRIORITY_PICKUP.fullmatch(label):
                objects[ref].add(("Named mission pickup", label))
            elif NAMED_OBJECT.search(ed + " " + label) and not (
                kind == b"STAT" and not DEDICATED.search(ed)
            ):
                objects[ref].add(("Dedicated mission item", label))
            elif (
                DEDICATED.search(ed)
                and kind in PICKUPS
                and node["name"]
                and not any(
                    pattern in ed.lower()
                    for pattern in (
                        "reward",
                        "recipe",
                        "plan_",
                        "outfit",
                        "spawn",
                        "containerloot",
                        "vendor",
                    )
                )
            ):
                objects[ref].add(("Dedicated mission pickup", label))
            elif (
                DEDICATED.search(ed)
                and kind in {b"ACTI", b"CONT", b"FLOR", b"TERM"}
                and node["name"]
                and (ACTIVATION.search(ed) and ACTIVATION.search(node["name"]))
            ):
                objects[ref].add(("Mission interactable", label))
        if kind != b"NPC_":
            continue
        links = dict(node["refs"])
        race = races.get(links.get(b"RNAM"))
        project = (race or {}).get("projects", set()) - {
            "character",
            "molerat",
            "turret",
            "powerarmor",
            "radroach",
            "mirelurk",
        }
        human = (
            not race
            or "character" in race.get("projects", ())
            and (
                "human" in race["ed"].lower()
                or "ghoul" in race["ed"].lower()
                and "feral" not in race["ed"].lower()
            )
        )
        if FACTION.search(ed + " " + label) and (human or "drifter" in ed.lower()):
            for item in armor(links.get(b"DOFT")):
                candidate = data[item]
                if candidate["kind"] == b"ARMA" and (
                    EQUIPMENT.search(candidate["ed"]) or "fisherman" in candidate["ed"].lower()
                ):
                    enemies[item].add((4, label))
            if human:
                continue
        if (
            not race
            or human
            or not (
                project
                or not {"turret", "powerarmor", "radroach", "mirelurk", "molerat"}.isdisjoint(
                    race.get("projects", ())
                )
            )
        ):
            continue
        race_label = race["name"] or race["ed"]
        if NONCOMBAT.search(race["ed"]) or re.search(
            r"^human$|^ghoul$|^cat$|^owl$|player|workshop|pet(?:race)?$", race_label, re.I
        ):
            continue
        palette = next(
            (FAMILY_PALETTE[family] for family in sorted(project) if family in FAMILY_PALETTE), None
        )
        if palette is None:
            palette = (
                3
                if re.search(
                    r"bot|turret|liberator|assault|protec|mister|miss |eyeball|robot|combat drone",
                    race_label,
                    re.I,
                )
                else 0
            )
        for skin in [links.get(b"WNAM"), dict(race["refs"]).get(b"WNAM")]:
            for item in armor(skin):
                enemies[item].add((palette, race_label))
    for base, plant_item in harvested.items():
        for member in expand_list(plant_item):
            if member in objects:
                objects[base].update(objects[member])
    return enemies, objects


def build(pack_enabled, processor):
    data, quests, challenges, races, targets, harvested = info()
    enemies, objects = candidates(data, challenges, races, targets, harvested)
    exclude = occupied_textures()
    locations = texture_sources()
    mesh_ids = set()
    extra_mats = set()
    for ref in enemies.keys() | objects.keys():
        item = data[ref]
        mesh_ids.update(item["models"])
        for mat in item["swaps"]:
            extra_mats.update(data.get(mat, {}).get("materials", ()))
    meshes, materials = asset_database(mesh_ids, extra_mats)
    selection = {}
    details = {}
    covered = {"enemy": set(), "mission": set()}
    missing = {"enemy": set(), "mission": set()}
    already = {"enemy": set(), "mission": set()}
    for group, requested in (("enemy", enemies), ("mission", objects)):
        for ref, why in requested.items():
            item = data[ref]
            names = set(item["diffuse"])
            mats = {m for mat in item["swaps"] for m in data.get(mat, {}).get("materials", ())}
            valid_models = {
                m
                for m in item["models"]
                if not SHARED_WORLD.search(m) and not re.search(r"/atx/|/previs/", m)
            }
            for model in valid_models:
                refs, direct = meshes.get(model, (set(), set()))
                mats.update(refs)
                names.update(direct)
            if item["models"] and not valid_models:
                continue
            for mat in mats:
                names.update(materials.get(mat, ()))
            names = {n for n in names & locations.keys() if eligible_texture(n, group == "enemy")}
            if not names:
                if item["models"] and item["models"] & meshes.keys():
                    missing[group].add(item["name"] or item["ed"])
                continue
            if group == "enemy":
                palette, label = sorted(why)[0]
                category = "Enemies - " + label
            else:
                category = sorted(why, key=lambda pair: (not pair[0].startswith("Quest"), pair))[0][
                    0
                ]
                palette = (
                    7
                    if item["kind"] == b"FLOR"
                    else 6
                    if item["kind"] in INTERACTIONS and item["kind"] != b"STAT"
                    else 5
                )
            new = names - exclude
            if names & exclude:
                already[group].add(item["name"] or item["ed"])
            for name in sorted(new):
                selection.setdefault(name, (palette, category, group))
                key = item["name"] or item["ed"]
                details.setdefault(
                    name, {"group": group, "records": collections.defaultdict(set), "models": set()}
                )
                details[name]["records"][key].update(str(reason[-1]) for reason in why)
                details[name]["models"].update(valid_models)
    for palette, label, matcher in ENEMY_PARTS:
        for name in sorted(locations.keys() - exclude):
            if matcher.fullmatch(name) and name not in selection:
                selection[name] = (palette, "Enemies - " + label, "enemy")
                details[name] = {"group": "enemy", "records": {label: {label}}, "models": set()}
    grouped = collections.defaultdict(set)
    for path in selection:
        grouped[locations[path]].add(path)
    assets = []
    unsupported = {}
    for archive, names in grouped.items():
        for name, record in sorted(read_archive(archive, names).items()):
            palette, category, group = selection[name]
            if record[0][9] not in FORMATS:
                unsupported[name] = record[0][9]
                continue
            covered[group].update(details[name]["records"])
            assets.append((archive, name, record, palette, category))
    manifest = {
        "quest_records": len(quests),
        "challenge_records": len(challenges),
        "relevant_enemy_component_records": len(enemies),
        "relevant_mission_object_records": len(objects),
        "newly_covered_names": {group: sorted(names) for group, names in covered.items()},
        "previously_covered_names": {group: sorted(names) for group, names in already.items()},
        "unresolved_names": {group: sorted(names) for group, names in missing.items()},
        "source_models_found": len(meshes),
        "source_models_requested": len(mesh_ids),
        "available_candidate_textures": len(assets),
        "unsupported_textures": unsupported,
        "assets": {
            name: {
                "type": details[name]["group"],
                "models": sorted(details[name]["models"]),
                "records": {key: sorted(v) for key, v in details[name]["records"].items()},
            }
            for _, name, *_ in assets
        },
    }
    print(
        "Census:",
        len(quests),
        "quests,",
        len(challenges),
        "challenge records,",
        len(enemies),
        "chosen enemy components,",
        len(objects),
        "chosen object records",
        flush=True,
    )
    print(
        "Resolved models:",
        len(meshes),
        "/",
        len(mesh_ids),
        "textures:",
        collections.Counter(selection[name][2] for _, name, *_ in assets),
        "unsupported:",
        collections.Counter(unsupported.values()),
        flush=True,
    )
    print("New source names:", {k: len(v) for k, v in covered.items()}, flush=True)
    WORK.mkdir(exist_ok=True)
    if pack_enabled:
        with TemporaryDirectory(dir=WORK) as directory:
            generated = Path(directory) / TARGET
            manifest["archive"] = pack(generated, assets, exclude, processor)
            audit = generated.with_name(REPORT.name)
            audit.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            generated.replace(WORK / TARGET)
            preview = generated.with_suffix(".preview.jpg")
            if preview.exists():
                preview.replace((WORK / TARGET).with_suffix(".preview.jpg"))
            audit.replace(REPORT)
    else:
        (WORK / "target-contrast-scan.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", action="store_true", help="Build a BA2 in contrast-build")
    parser.add_argument("--processor", type=Path, default=WORK / "TargetTextureContrast.exe")
    options = parser.parse_args()
    if options.pack and not options.processor.is_file():
        parser.error(f"Build the texture processor first: {options.processor}")
    build(options.pack, options.processor.resolve())
