#!/usr/bin/env python3
"""Build and verify the v1.5.0 -> v1.5.1 one-file update patch."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OLD_VERSION = "v1.5.0"
NEW_VERSION = "v1.5.1"
DATA = "Doki Doki Literature Club Plus_Data"
RELATIVE = f"{DATA}/Managed/ArabicOutlineFix.dll"
OLD_SHA256 = "d3b736100306d67ee689145832563a0179171cf1d0f3b9b52a71746cd270420c"
NEW_SHA256 = "4daa99406a53a7f7b20ffaf912edd82fb02977ffabf4659aeb50b80046b5e2e6"
PATCH_NAME = f"DDLCPlus-Arabic-Patch-{OLD_VERSION}-to-{NEW_VERSION}.zip"
TEMPLATES = ("README-AR.txt", "install.bat", "install.ps1", "restore.bat", "restore.ps1")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_path(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def zip_info(name):
    info = ZipInfo(name, (2026, 12, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    return info


def main():
    final = ROOT / ".work/final"
    old_archive = final / f"DDLCPlus-Arabic-Full-{OLD_VERSION}.zip"
    new_archive = final / f"DDLCPlus-Arabic-Full-{NEW_VERSION}.zip"
    output = final / PATCH_NAME
    partial = output.with_suffix(".zip.partial")
    if output.exists() or partial.exists():
        raise FileExistsError(f"Refusing to overwrite {output} or {partial}")

    with ZipFile(old_archive) as old, ZipFile(new_archive) as new:
        old_infos = {info.filename: info for info in old.infolist()}
        new_infos = {info.filename: info for info in new.infolist()}
        if old_infos.keys() != new_infos.keys():
            raise ValueError("The full releases do not have identical inventories")
        changed = [
            name for name in old_infos
            if (old_infos[name].CRC, old_infos[name].file_size)
            != (new_infos[name].CRC, new_infos[name].file_size)
        ]
        if changed != [RELATIVE]:
            raise ValueError(f"Unexpected v1.5.0 -> v1.5.1 changes: {changed}")
        old_payload = old.read(RELATIVE)
        new_payload = new.read(RELATIVE)

    if sha256_bytes(old_payload) != OLD_SHA256 or sha256_bytes(new_payload) != NEW_SHA256:
        raise ValueError("Old or new helper digest differs")
    if old_payload == new_payload:
        raise ValueError("Patch payload did not change")

    entries = {name: (ROOT / "patch" / name).read_bytes() for name in TEMPLATES}
    entries["SHA256SUMS.txt"] = (
        f"{NEW_SHA256}  files/{RELATIVE}\n".encode("utf-8")
    )
    entries[f"files/{RELATIVE}"] = new_payload
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(partial, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in entries.items():
            archive.writestr(zip_info(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)

    with ZipFile(partial) as archive:
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"Patch CRC failed: {bad}")
        names = archive.namelist()
        if len(names) != len(entries) or set(names) != set(entries):
            raise ValueError("Patch inventory differs")
        game_files = [name for name in names if name.startswith("files/")]
        if game_files != [f"files/{RELATIVE}"]:
            raise ValueError(f"Patch must contain exactly one game file: {game_files}")
        if any(name.lower().endswith(".exe") or "SceneSmoke" in name for name in names):
            raise ValueError("Patch contains a game executable or test-only payload")
        if sha256_bytes(archive.read(f"files/{RELATIVE}")) != NEW_SHA256:
            raise ValueError("Archived helper differs from tested v1.5.1 helper")

    partial.replace(output)
    digest = sha256_path(output)
    checksum = ROOT / f"{PATCH_NAME}.sha256"
    checksum.write_text(f"{digest}  {PATCH_NAME}\n", encoding="utf-8")
    report = {
        "from": OLD_VERSION,
        "to": NEW_VERSION,
        "archive": PATCH_NAME,
        "archive_size": output.stat().st_size,
        "archive_sha256": digest,
        "entries": len(entries),
        "changed_game_files": [RELATIVE],
        "old_helper_sha256": OLD_SHA256,
        "new_helper_sha256": NEW_SHA256,
        "crc_verified": True,
        "scene_smoke_present": False,
    }
    report_path = final / "incremental-patch-manifest.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("INCREMENTAL_PATCH_VERIFIED", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
