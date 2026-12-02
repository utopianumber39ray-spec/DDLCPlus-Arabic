#!/usr/bin/env python3
"""Verify the published incremental patch and its v1.5.0 -> v1.5.1 payload."""

import hashlib
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OLD_VERSION = "v1.5.0"
NEW_VERSION = "v1.5.1"
NAME = f"DDLCPlus-Arabic-Patch-{OLD_VERSION}-to-{NEW_VERSION}.zip"
RELATIVE = "Doki Doki Literature Club Plus_Data/Managed/ArabicOutlineFix.dll"
OLD_SHA256 = "d3b736100306d67ee689145832563a0179171cf1d0f3b9b52a71746cd270420c"
NEW_SHA256 = "4daa99406a53a7f7b20ffaf912edd82fb02977ffabf4659aeb50b80046b5e2e6"


def sha256_path(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    final = ROOT / ".work/final"
    patch_path = final / NAME
    digest = sha256_path(patch_path)
    checksum = (ROOT / f"{NAME}.sha256").read_text(encoding="utf-8").split()
    if checksum != [digest, NAME]:
        raise ValueError("Tracked incremental-patch checksum differs")
    manifest = json.loads((final / "incremental-patch-manifest.json").read_text(encoding="utf-8"))
    if manifest["archive_sha256"] != digest or manifest["changed_game_files"] != [RELATIVE]:
        raise ValueError("Incremental-patch manifest differs")

    with ZipFile(final / f"DDLCPlus-Arabic-Full-{OLD_VERSION}.zip") as old, \
            ZipFile(final / f"DDLCPlus-Arabic-Full-{NEW_VERSION}.zip") as new:
        old_infos = {info.filename: info for info in old.infolist()}
        new_infos = {info.filename: info for info in new.infolist()}
        if old_infos.keys() != new_infos.keys():
            raise ValueError("Full-release inventories differ")
        changed = [
            name for name in old_infos
            if (old_infos[name].CRC, old_infos[name].file_size)
            != (new_infos[name].CRC, new_infos[name].file_size)
        ]
        if changed != [RELATIVE]:
            raise ValueError(f"Unexpected release delta: {changed}")
        old_payload = old.read(RELATIVE)
        new_payload = new.read(RELATIVE)

    if hashlib.sha256(old_payload).hexdigest() != OLD_SHA256:
        raise ValueError("v1.5.0 helper differs")
    if hashlib.sha256(new_payload).hexdigest() != NEW_SHA256:
        raise ValueError("v1.5.1 helper differs")

    with ZipFile(patch_path) as patch:
        if patch.testzip() is not None:
            raise ValueError("Patch CRC failed")
        game_files = [name for name in patch.namelist() if name.startswith("files/")]
        if game_files != [f"files/{RELATIVE}"] or len(patch.namelist()) != 7:
            raise ValueError("Patch is not the expected one-game-file update")
        if any(name.lower().endswith(".exe") or "SceneSmoke" in name for name in patch.namelist()):
            raise ValueError("Patch contains an executable or test-only content")
        patched_payload = patch.read(f"files/{RELATIVE}")
        if patched_payload != new_payload:
            raise ValueError("Patch payload is not the tested v1.5.1 helper")
        installer = patch.read("install.ps1").decode("utf-8")
        restorer = patch.read("restore.ps1").decode("utf-8")
        for expected in (
            OLD_SHA256.upper(), NEW_SHA256.upper(), "Copy-Item", "Get-FileHash",
            "[System.IO.DriveInfo]::GetDrives()", "$maxSearchDepth = 6",
            "[System.Diagnostics.Stopwatch]::StartNew()", "TotalSeconds -ge 60",
            "Read-Host 'Game not found automatically.", "$answer.Trim().Trim",
        ):
            if expected not in installer:
                raise ValueError(f"Installer safeguard missing: {expected}")
        for forbidden in ("HKCU:", "libraryfolders.vdf", "steamapps"):
            if forbidden.lower() in installer.lower():
                raise ValueError(f"Installer must not depend on Steam: {forbidden}")
        if OLD_SHA256.upper() not in restorer or "Copy-Item" not in restorer:
            raise ValueError("Restore safeguard missing")

    with tempfile.TemporaryDirectory(prefix="incremental-patch-", dir=ROOT / ".work") as temp:
        destination = Path(temp) / RELATIVE
        destination.parent.mkdir(parents=True)
        destination.write_bytes(old_payload)
        if sha256_path(destination) != OLD_SHA256:
            raise ValueError("Could not stage v1.5.0")
        destination.write_bytes(patched_payload)
        if sha256_path(destination) != NEW_SHA256 or destination.read_bytes() != new_payload:
            raise ValueError("Applying the patch did not produce v1.5.1")

    print("INCREMENTAL_PATCH_VERIFIED", patch_path.stat().st_size, digest)


if __name__ == "__main__":
    main()
