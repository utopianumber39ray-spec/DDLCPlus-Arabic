#!/usr/bin/env python3
"""Verify the exact managed assemblies used by the final candidate."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANAGED = ROOT.parent / "game-test/game/Doki Doki Literature Club Plus_Data/Managed"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def disassemble(path):
    env = os.environ.copy()
    env["MONO_PATH"] = str(path.parent)
    result = subprocess.run(
        ["monodis", str(path.resolve())], cwd=path.parent, env=env,
        check=True, stdout=subprocess.PIPE,
    )
    text = result.stdout.decode("utf-8", errors="replace")
    if "<BROKEN CLASS" in text or "Error near IL" in text:
        raise ValueError(f"Could not disassemble cleanly: {path}")
    return text


def require(text, *needles):
    for needle in needles:
        if needle not in text:
            raise ValueError(f"Missing managed construct: {needle}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--managed", type=Path, default=DEFAULT_MANAGED)
    parser.add_argument(
        "--report", type=Path, default=ROOT / ".work/final/managed-candidate.json"
    )
    args = parser.parse_args()
    managed = args.managed.resolve()
    names = ("DDLC.dll", "TextTypewriterEffect.dll", "Assembly-CSharp.dll", "ArabicOutlineFix.dll")
    paths = {name: managed / name for name in names}
    for path in paths.values():
        if not path.is_file():
            raise ValueError(f"Missing candidate assembly: {path}")
    il = {name: disassemble(path) for name, path in paths.items()}

    ddlc = il["DDLC.dll"]
    require(
        ddlc,
        "ArabicOutlineFix",
        "TryApplyInteractive",
        "RefreshToggleText",
        "ApplyDialogueName",
        "ApplySettings",
        "ApplyHistory",
        ".ver 1:0:0:0",
    )
    typewriter = il["TextTypewriterEffect.dll"]
    require(typewriter, "TryShowDialogueImmediately", "SetTextImmediate")
    word_select = il["Assembly-CSharp.dll"]
    if word_select.count("ApplyWordState") != 4:
        raise ValueError("Expected exactly four WordSelect Arabic-state hooks")
    for method in ("OnPointerEnter", "OnPointerExit", "OnSelect", "OnDeselect"):
        require(word_select, f"WordSelect::{method}")
    helper = il["ArabicOutlineFix.dll"]
    require(
        helper,
        "UnityEngine.UI.Outline",
        "WordOutlinePixels",
        "WordOutlineFeatherPixels",
        "float32(1.5)",
        "float32(2.5)",
        "ToggleOffColor",
        "SettingsColor",
        "SetTextImmediate",
        "m_CanProceed",
        "SetVerticesDirty",
    )
    for forbidden in ("Debug.Log", "AODIAG", "AOWORD", "Diagnose", "Resources.FindObjectsOfTypeAll"):
        if forbidden in helper:
            raise ValueError(f"Diagnostic code remains in helper: {forbidden}")
    for name, text in il.items():
        if "ArabicSceneSmoke" in text:
            raise ValueError(f"Test-only scene runner leaked into {name}")

    report = {
        "schema": 2,
        "managed": str(managed),
        "assemblies": {name: sha256(path) for name, path in paths.items()},
        "word_hooks": ["OnPointerEnter", "OnPointerExit", "OnSelect", "OnDeselect"],
        "word_outline": {
            "renderer": "two UnityEngine.UI.Outline layers",
            "inner_pixels": 1.5,
            "outer_feather_pixels": 2.5,
            "rgba": [1.0, 0.55, 0.72, 1.0],
            "outer_alpha": 0.30,
        },
        "diagnostics_removed": True,
        "scene_smoke_present": False,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("MANAGED_CANDIDATE_VERIFIED")


if __name__ == "__main__":
    main()
