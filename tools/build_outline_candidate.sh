#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TECH="$ROOT/.work/technical"
PROJECT="$ROOT/tools/outline_fix"
ORIGINAL="$ROOT/.work/extracted/Doki Doki Literature Club Plus_Data/Managed"
OUTPUT="${OUTPUT:-$TECH/candidate_managed}"
NEXT="$OUTPUT.next"
BUILD="$TECH/outline-build"
CECIL="$TECH/vendor/Mono.Cecil.dll"
MCS=${MCS:-mcs}
MONO=${MONO:-mono}

for tool in "$MCS" "$MONO" monodis; do
    command -v "$tool" >/dev/null
done
[ -f "$CECIL" ] || { printf 'Missing Mono.Cecil: %s\n' "$CECIL" >&2; exit 2; }
[ "$(sha256sum "$ORIGINAL/DDLC.dll" | cut -d' ' -f1)" = "9b354df81e2903b7c7ac30a67e4af20d819ecba6971328c6d72239900ab49475" ]
[ ! -e "$OUTPUT" ] || { printf 'Refusing to overwrite %s\n' "$OUTPUT" >&2; exit 2; }
[ ! -e "$NEXT" ] || { printf 'Refusing to overwrite %s\n' "$NEXT" >&2; exit 2; }
rm -rf "$BUILD"
mkdir -p "$BUILD" "$NEXT" "$TECH/reports"
for source in "$ORIGINAL"/*; do
    ln -s "$source" "$NEXT/$(basename "$source")"
done
rm "$NEXT/DDLC.dll" "$NEXT/TextTypewriterEffect.dll" "$NEXT/Assembly-CSharp.dll"

"$MCS" -target:library -optimize+ -out:"$BUILD/ArabicOutlineFix.dll" \
    -r:"$ORIGINAL/netstandard.dll" \
    -r:"$ORIGINAL/Unity.TextMeshPro.dll" \
    -r:"$ORIGINAL/UnityEngine.CoreModule.dll" \
    -r:"$ORIGINAL/UnityEngine.UIModule.dll" \
    -r:"$ORIGINAL/UnityEngine.UI.dll" \
    -r:"$ORIGINAL/DDLC.dll" \
    "$PROJECT/ArabicOutlineFix.cs"
"$MCS" -target:exe -optimize+ -out:"$BUILD/PatchOutline.exe" \
    -r:"$ORIGINAL/netstandard.dll" -r:"$CECIL" "$PROJECT/Program.cs"
cp "$CECIL" "$ORIGINAL/netstandard.dll" "$BUILD/"
MONO_PATH="$BUILD" "$MONO" "$BUILD/PatchOutline.exe" \
    "$ORIGINAL/DDLC.dll" "$NEXT/DDLC.dll" \
    "$ORIGINAL/TextTypewriterEffect.dll" "$NEXT/TextTypewriterEffect.dll" \
    "$ORIGINAL/Assembly-CSharp.dll" "$NEXT/Assembly-CSharp.dll"
cp "$BUILD/ArabicOutlineFix.dll" "$NEXT/ArabicOutlineFix.dll"
for name in DDLC TextTypewriterEffect Assembly-CSharp ArabicOutlineFix; do
    MONO_PATH="$NEXT" monodis "$NEXT/$name.dll" > "$TECH/reports/$name.candidate.il"
done
mv "$NEXT" "$OUTPUT"
python3 - "$ROOT" "$OUTPUT" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
output = Path(sys.argv[2])
original = root / ".work/extracted/Doki Doki Literature Club Plus_Data/Managed"

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

names = ("DDLC.dll", "TextTypewriterEffect.dll", "Assembly-CSharp.dll", "ArabicOutlineFix.dll")
report = {
    "schema": 2,
    "source_managed": str(original),
    "candidate": str(output),
    "assemblies": {name: sha256(output / name) for name in names},
    "original_modified": False,
    "non_target_managed_files": "symbolic links to the original Managed directory",
    "word_hooks": ["OnPointerEnter", "OnPointerExit", "OnSelect", "OnDeselect"],
    "word_outline": {
        "renderer": "two UnityEngine.UI.Outline layers",
        "inner_pixels": 1.5,
        "outer_feather_pixels": 2.5,
        "rgba": [1.0, 0.55, 0.72, 1.0],
        "outer_alpha": 0.30,
    },
    "arabic_dialogue_immediate": True,
    "diagnostics_removed": True,
    "scene_smoke_present": False,
}
(output / "managed_candidate.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("MANAGED_CANDIDATE_BUILT", json.dumps(report["assemblies"]))
PY
