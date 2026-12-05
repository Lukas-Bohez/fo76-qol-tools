"""Keep Fallout's archive list intact when enabling the texture overlay."""

import os
import re
from pathlib import Path

from contrast_archive import DATA, read_archive

WORK = Path(__file__).parent / "contrast-build"
TARGET = "AppalachiaTargetContrast.ba2"
REPORT = WORK / "target-contrast-audit.json"
CONFIG = Path(
    os.environ.get(
        "FO76_CONFIG", Path.home() / "Documents" / "My Games" / "Fallout 76" / "Fallout76Custom.ini"
    )
)
BASE_CONFIG = DATA.parent / "Fallout76.ini"

SECTION = re.compile(rb"(?im)^(?:\xef\xbb\xbf)?[ \t]*\[([^\]\r\n]+)\][ \t]*(?:[;#][^\r\n]*)?\r?$")
ARCHIVE_LIST = re.compile(rb"(?im)^([ \t]*sResourceArchive2List[ \t]*=[ \t]*)([^\r\n]*)")


def archive_section(raw):
    sections = list(SECTION.finditer(raw))
    indices = [i for i, match in enumerate(sections) if match[1].strip().lower() == b"archive"]
    if len(indices) > 1:
        raise ValueError("Multiple [Archive] sections in the INI")
    if not indices:
        return None
    idx = indices[0]
    end = sections[idx + 1].start() if idx + 1 < len(sections) else len(raw)
    return sections[idx].end(), end


def archive_list(raw):
    section = archive_section(raw)
    if section is None:
        return None
    matches = list(ARCHIVE_LIST.finditer(raw, *section))
    if len(matches) > 1:
        raise ValueError("Multiple sResourceArchive2List entries in [Archive]")
    return matches[0] if matches else None


def current_archives(raw):
    """Return the effective list, inheriting the game's default if necessary."""
    match = archive_list(raw)
    if match is None:
        match = archive_list(BASE_CONFIG.read_bytes())
        if match is None:
            raise ValueError(f"No sResourceArchive2List in {BASE_CONFIG}")
    entries = [name.strip().decode("utf-8") for name in match[2].split(b",") if name.strip()]
    for name in entries:
        if not name.lower().endswith(".ba2") or Path(name).name != name or ":" in name:
            raise ValueError(f"Invalid BA2 name in the archive list: {name}")
    return entries


def occupied_textures(raw=None):
    if raw is None:
        raw = CONFIG.read_bytes() if CONFIG.is_file() else b""
    return set().union(
        *(
            read_archive(DATA / name)
            for name in current_archives(raw)
            if not name.lower().startswith("seventysix - ") and name.lower() != TARGET.lower()
        )
    )


def enable_overlay(raw):
    entries = current_archives(raw)
    if TARGET.lower() in map(str.lower, entries):
        return raw
    match = archive_list(raw)
    if match is not None:
        offset = match.end(2)
        separator = b", " if match[2].strip() else b""
        return raw[:offset] + separator + TARGET.encode("ascii") + raw[offset:]

    # A custom list replaces the base list. Keep the game's archives in that list.
    newline = b"\n" if b"\n" in raw and b"\r\n" not in raw else b"\r\n"
    entry = b"sResourceArchive2List=" + ", ".join([*entries, TARGET]).encode("utf-8") + newline
    section = archive_section(raw)
    if section is None:
        prefix = raw + (newline if raw and not raw.endswith(b"\n") else b"")
        return prefix + b"[Archive]" + newline + entry
    offset = section[1]
    prefix = raw[:offset]
    if not prefix.endswith(b"\n"):
        prefix += newline
    return prefix + entry + raw[offset:]
