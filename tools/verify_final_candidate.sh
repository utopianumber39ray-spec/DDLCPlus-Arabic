#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORKSPACE=$(CDPATH= cd -- "$ROOT/.." && pwd)
GAME=${GAME_DIR:-"$WORKSPACE/game-test/game"}
BASELINE=${BASELINE_ZIP:-"$WORKSPACE/game-test/DDLCPlus-Arabic-Full-v1.4.2.zip"}
VERSION=${VERSION:-v1.5.0}
ARCHIVE="$ROOT/.work/final/DDLCPlus-Arabic-Full-$VERSION.zip"
MANAGED="$GAME/Doki Doki Literature Club Plus_Data/Managed"

python3 "$ROOT/tools/verify_managed_candidate.py" --managed "$MANAGED"
python3 - "$ROOT" "$GAME" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
game = Path(sys.argv[2])
work = root / ".work/final-verification"
scene = json.loads((work / "scene-sweep.json").read_text(encoding="utf-8"))
controls = json.loads((work / "input-controls.json").read_text(encoding="utf-8"))
notebook = json.loads((work / "notebook-selection.json").read_text(encoding="utf-8"))
if scene["failed"] or scene["managed_errors"] or scene["managed_exceptions"]:
    raise ValueError("Scene sweep is not clean")
if scene["label_count"] < 70 or scene["passed"] != scene["label_count"]:
    raise ValueError("Scene sweep is incomplete")

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

managed = game / "Doki Doki Literature Club Plus_Data/Managed"
langar = game / "Doki Doki Literature Club Plus_Data/StreamingAssets/AssetBundles/Windows/langar.cy"
expected = {
    "candidate DDLC": (scene["candidate_ddlc_sha256"], managed / "DDLC.dll"),
    "control DDLC": (controls["ddlc_sha256"], managed / "DDLC.dll"),
    "control helper": (controls["helper_sha256"], managed / "ArabicOutlineFix.dll"),
    "notebook helper": (notebook["helper_sha256"], managed / "ArabicOutlineFix.dll"),
    "notebook language": (notebook["langar_sha256"], langar),
}
for name, (wanted, path) in expected.items():
    actual = sha256(path)
    if actual != wanted:
        raise ValueError(f"Runtime-tested {name} differs from candidate: {actual} != {wanted}")
print("RUNTIME_EVIDENCE_MATCHES_CANDIDATE", scene["label_count"])
PY

# The archive is generated in a dedicated work directory. Replace only our own
# previously generated output so repeated verification remains reproducible.
rm -f "$ARCHIVE" "$ARCHIVE.partial"
python3 "$ROOT/tools/build_release.py" \
    --baseline "$BASELINE" \
    --candidate-game "$GAME" \
    --output "$ARCHIVE" \
    --version "$VERSION"
python3 - "$ROOT" "$ARCHIVE" "$VERSION" <<'PY'
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

root = Path(sys.argv[1])
archive = Path(sys.argv[2])
version = sys.argv[3]
manifest = json.loads((root / ".work/final/release-manifest.json").read_text(encoding="utf-8"))
hasher = hashlib.sha256()
with archive.open("rb") as stream:
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        hasher.update(block)
digest = hasher.hexdigest()
if digest != manifest["archive_sha256"] or manifest["version"] != version:
    raise ValueError("Final archive or version differs from manifest")
if not manifest["crc_verified"] or manifest["scene_smoke_present"]:
    raise ValueError("Final archive verification is incomplete")
with ZipFile(archive) as zipped:
    if any("ArabicSceneSmoke" in name for name in zipped.namelist()):
        raise ValueError("Scene-smoke payload found in final ZIP")
checksum = root / f"DDLCPlus-Arabic-Full-{version}.zip.sha256"
checksum.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
print("FULL_ZIP_VERIFIED", manifest["entries"], digest)
PY
printf '%s\n' FINAL_CANDIDATE_VERIFIED
