#!/usr/bin/env python3
"""Build a full ZIP by replacing only reviewed files in a known baseline."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = "Doki Doki Literature Club Plus_Data"
REPLACEMENTS = (
    f"{DATA}/Managed/DDLC.dll",
    f"{DATA}/Managed/TextTypewriterEffect.dll",
    f"{DATA}/Managed/Assembly-CSharp.dll",
    f"{DATA}/Managed/ArabicOutlineFix.dll",
    f"{DATA}/StreamingAssets/AssetBundles/Windows/langar.cy",
)


def sha256_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def sha256_path(path):
    with path.open("rb") as stream:
        return sha256_stream(stream)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate-game", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", default="v1.5.0")
    parser.add_argument("--report", type=Path, default=ROOT / ".work/final/release-manifest.json")
    args = parser.parse_args()
    baseline = args.baseline.resolve()
    candidate = args.candidate_game.resolve()
    output = args.output.resolve()
    partial = output.with_suffix(output.suffix + ".partial")
    if output.exists() or partial.exists():
        raise FileExistsError(f"Refusing to overwrite {output} or {partial}")
    sources = {name: candidate / name for name in REPLACEMENTS}
    for name, path in sources.items():
        if not path.is_file():
            raise ValueError(f"Missing candidate file: {name}")
    output.parent.mkdir(parents=True, exist_ok=True)

    with ZipFile(baseline) as source:
        infos = source.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise ValueError("Baseline archive has duplicate names")
        missing = set(sources) - set(names)
        if missing:
            raise ValueError(f"Baseline entries missing: {sorted(missing)}")
        if any("ArabicSceneSmoke" in name for name in names):
            raise ValueError("Baseline contains test-only scene-smoke files")
        baseline_entries = {
            info.filename: {"crc": info.CRC, "size": info.file_size} for info in infos
        }
        with ZipFile(partial, "w", allowZip64=True) as target:
            target.comment = source.comment
            for info in infos:
                replacement = sources.get(info.filename)
                origin = replacement.open("rb") if replacement else source.open(info)
                with origin, target.open(info, "w", force_zip64=True) as destination:
                    shutil.copyfileobj(origin, destination, 1024 * 1024)

    with ZipFile(partial) as archive:
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"Archive CRC failed: {bad}")
        names = archive.namelist()
        if len(names) != len(baseline_entries) or len(names) != len(set(names)):
            raise ValueError("Output archive inventory differs")
        if any("ArabicSceneSmoke" in name for name in names):
            raise ValueError("Output contains test-only scene-smoke files")
        for name, source_path in sources.items():
            with archive.open(name) as stream:
                actual = sha256_stream(stream)
            if actual != sha256_path(source_path):
                raise ValueError(f"Archived replacement differs: {name}")
        for info in archive.infolist():
            if info.filename in sources:
                continue
            original = baseline_entries[info.filename]
            if info.CRC != original["crc"] or info.file_size != original["size"]:
                raise ValueError(f"Unchanged entry differs: {info.filename}")
    partial.replace(output)
    report = {
        "version": args.version,
        "archive": output.name,
        "archive_size": output.stat().st_size,
        "archive_sha256": sha256_path(output),
        "entries": len(names),
        "baseline_entries": len(baseline_entries),
        "crc_verified": True,
        "unchanged_entries_verified": len(names) - len(sources),
        "scene_smoke_present": False,
        "replacements": {
            name: {
                "source": str(path),
                "sha256": sha256_path(path),
            }
            for name, path in sources.items()
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RELEASE_ARCHIVE_VERIFIED", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
