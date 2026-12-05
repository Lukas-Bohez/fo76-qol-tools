"""Review, install, or verify the locally built Appalachia contrast archive."""

import argparse
import csv
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from contrast_archive import DATA, digest, read_archive
from contrast_config import (
    CONFIG,
    REPORT,
    TARGET,
    WORK,
    enable_overlay,
    occupied_textures,
)


def ensure_game_closed():
    processes = subprocess.check_output(
        ["tasklist", "/FI", "IMAGENAME eq Fallout76.exe", "/FO", "CSV", "/NH"],
        text=True,
    )
    if any(row and row[0].lower() == "fallout76.exe" for row in csv.reader(processes.splitlines())):
        raise SystemExit("Close Fallout 76 before installing the archive.")


def stage(path, write):
    with NamedTemporaryFile(
        dir=path.parent, prefix="appalachia-contrast-", suffix=".stage", delete=False
    ) as file:
        destination = Path(file.name)
        try:
            write(file)
        except BaseException:
            file.close()
            destination.unlink(missing_ok=True)
            raise
    return destination


def stage_copy(source, destination):
    def copy(output):
        with source.open("rb") as file:
            shutil.copyfileobj(file, output)

    return stage(destination, copy)


def install(apply, check):
    source = WORK / TARGET
    destination = DATA / TARGET
    index = json.loads(REPORT.read_text(encoding="utf-8"))
    archive = index["archive"]
    names = read_archive(source)
    if (
        names != set(index["assets"])
        or len(names) != archive["textures"]
        or digest(source) != archive["sha256"]
    ):
        raise SystemExit(
            "The archive does not match the build audit. Run build_contrast.py --pack again."
        )

    previous_config = CONFIG.read_bytes() if CONFIG.exists() else None
    before = previous_config or b""
    after = enable_overlay(before)
    overlap = occupied_textures(before) & names
    if overlap:
        raise SystemExit(
            f"{len(overlap)} resources conflict with active mods. Rebuild with the current archive list."
        )

    def is_installed():
        return (
            CONFIG.exists()
            and CONFIG.read_bytes() == after
            and destination.is_file()
            and digest(destination) == archive["sha256"]
            and read_archive(destination) == names
        )

    if is_installed():
        print(f"Verified active archive with {len(names)} textures and no conflicts: {destination}")
        return
    if check:
        raise SystemExit("The built contrast archive is not active.")
    if not apply:
        print(f"Ready to install {len(names)} textures in {destination}")
        print(f"Archive list: {CONFIG}")
        return

    ensure_game_closed()
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    initial_archive = digest(destination) if destination.exists() else None
    replacements = [(destination, stage_copy(source, destination), initial_archive is not None)]
    backups = {}
    committed = []
    try:
        if digest(replacements[0][1]) != archive["sha256"]:
            raise OSError("Staged archive failed its hash check")
        if after != before:
            replacements.append(
                (CONFIG, stage(CONFIG, lambda file: file.write(after)), previous_config is not None)
            )
        for path, _, was_present in replacements:
            if was_present:
                backup = path.with_name(f"{path.name}.before-contrast-{stamp}.bak")
                shutil.copy2(path, backup)
                backups[path] = backup

        ensure_game_closed()
        if (CONFIG.read_bytes() if CONFIG.exists() else None) != previous_config:
            raise OSError("The archive settings changed while the patch was being staged")
        if (digest(destination) if destination.exists() else None) != initial_archive:
            raise OSError("The target archive changed while the patch was being staged")
        for path, staged, _ in replacements:
            os.replace(staged, path)
            committed.append(path)
        if not is_installed():
            raise OSError("Installed archive did not match the verified build")
    except BaseException:
        for path in reversed(committed):
            if path in backups:
                os.replace(stage_copy(backups[path], path), path)
            else:
                path.unlink()
        raise
    finally:
        for _, staged, _ in replacements:
            staged.unlink(missing_ok=True)

    print(f"Installed and verified {len(names)} textures with no conflicts: {destination}")
    for backup in backups.values():
        print(f"Backup: {backup}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--install",
        action="store_true",
        help="Activate the verified archive and back up changed files",
    )
    modes.add_argument(
        "--check", action="store_true", help="Verify the active archive without writing to the game"
    )
    args = parser.parse_args()
    install(args.install, args.check)
