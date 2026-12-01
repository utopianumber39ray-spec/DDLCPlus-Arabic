#!/usr/bin/env python3
"""Final runtime checks for the Arabic DDLC Plus candidate.

The scene sweep injects a test-only runner into a hard-linked disposable copy
of the game. The candidate directory itself is never patched with the runner.
Run with the project's Python environment (UnityPy is needed by the two
interactive-evidence checks); the scene sweep itself uses only the stdlib.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
DEFAULT_GAME = WORKSPACE / "game-test/game"
DEFAULT_EVIDENCE = WORKSPACE / "test-runtime/evidence"
DEFAULT_PREFIX = WORKSPACE / "test-runtime/prefix"
WORK = ROOT / ".work/final-verification"


def run(command, **kwargs):
    return subprocess.run([str(part) for part in command], check=True, **kwargs)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_png(path):
    if not path.is_file():
        raise ValueError(f"Missing runtime evidence: {path}")
    with path.open("rb") as stream:
        header = stream.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Not a PNG screenshot: {path}")
    width, height = struct.unpack(">II", header[16:24])
    if width < 1280 or height < 720:
        raise ValueError(f"Unexpected screenshot dimensions: {path}: {width}x{height}")


def disassemble(path, managed):
    path = Path(path).resolve()
    env = os.environ.copy()
    env["MONO_PATH"] = os.pathsep.join([str(path.parent), str(managed)])
    result = run(["monodis", path], cwd=path.parent, env=env, stdout=subprocess.PIPE)
    return result.stdout.decode("utf-8", errors="replace")


def input_controls(game, evidence):
    from verify_gameplay_state import verify

    data = game / "Doki Doki Literature Club Plus_Data"
    managed = data / "Managed"
    verify(data, WORK)
    ddlc = disassemble(managed / "DDLC.dll", managed)
    typewriter = disassemble(managed / "TextTypewriterEffect.dll", managed)
    helper = disassemble(managed / "ArabicOutlineFix.dll", managed)
    if "RefreshToggleText" not in ddlc:
        raise ValueError("Missing managed toggle hook")
    if "TryShowDialogueImmediately" not in typewriter:
        raise ValueError("Missing managed immediate-dialogue hook")
    for required in ("ToggleOffColor", "SettingsColor", "get_isOn", "m_CanProceed"):
        if required not in helper:
            raise ValueError(f"Missing managed input guard: {required}")
    immediate = helper.index("TryShowDialogueImmediately")
    immediate_end = helper.index("end of method ArabicOutlineFix::TryShowDialogueImmediately")
    body = helper[immediate:immediate_end]
    # A newly displayed Arabic line must not become proceedable until the next
    # typewriter Update. Otherwise the same mouse-up can dismiss two lines.
    last_guard = body.rindex('ldstr "m_CanProceed"')
    if last_guard < body.index('ldstr "SetTextImmediate"'):
        raise ValueError("Immediate Arabic dialogue does not defer CanProceed")
    guard_tail = body[last_guard:body.index('ldstr "m_Waiting"', last_guard)]
    if "ldc.i4.0" not in guard_tail or "ldc.i4.1" in guard_tail:
        raise ValueError("Immediate Arabic dialogue enables same-frame double advance")
    screenshots = [
        "17-dialogue-idle.png",
        "18-dialogue-one-click.png",
        "20-before-controls.png",
        "21-skip-enabled.png",
        "22-skip-disabled.png",
        "23-auto-enabled.png",
        "24-auto-disabled.png",
        "26-skip-on.png",
        "27-skip-off.png",
        "32-auto-key.png",
        "single-click-1.png",
        "single-click-2.png",
        "single-click-3.png",
        "single-click-3-wait.png",
    ]
    for name in screenshots:
        require_png(evidence / name)
    if sha256(evidence / screenshots[0]) == sha256(evidence / screenshots[1]):
        raise ValueError("Manual-advance evidence frames are identical")
    report = {
        "case": "input-controls",
        "defaults_off": True,
        "manual_dialogue_evidence": screenshots[:2],
        "toggle_evidence": screenshots[2:-4],
        "single_click_evidence": screenshots[-4:],
        "same_frame_double_advance_blocked": True,
        "ddlc_sha256": sha256(managed / "DDLC.dll"),
        "helper_sha256": sha256(managed / "ArabicOutlineFix.dll"),
    }
    (WORK / "input-controls.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("INPUT_CONTROLS_VERIFIED")


def notebook_selection(game, evidence):
    from rtl_codec import decode_body, encode_body
    from verify_gameplay_state import load_bundle

    data = game / "Doki Doki Literature Club Plus_Data"
    managed = data / "Managed"
    rebuilt = WORK / "notebook-rebuild"
    rebuilt.mkdir(parents=True, exist_ok=True)
    helper = rebuilt / "ArabicOutlineFix.dll"
    references = [
        "netstandard.dll",
        "Unity.TextMeshPro.dll",
        "UnityEngine.CoreModule.dll",
        "UnityEngine.UIModule.dll",
        "UnityEngine.UI.dll",
        "DDLC.dll",
    ]
    command = ["mcs", "-target:library", "-optimize+", f"-out:{helper}"]
    command += [f"-r:{managed / reference}" for reference in references]
    command += [ROOT / "tools/outline_fix/ArabicOutlineFix.cs"]
    run(command)
    installed_il = disassemble(managed / "ArabicOutlineFix.dll", managed)
    rebuilt_il = disassemble(helper, managed)
    normalize = lambda value: re.sub(r"GUID = \{[^}]+\}", "GUID = {MVID}", value)
    if normalize(installed_il) != normalize(rebuilt_il):
        (WORK / "installed-helper.il").write_text(installed_il, encoding="utf-8")
        (WORK / "rebuilt-helper.il").write_text(rebuilt_il, encoding="utf-8")
        raise ValueError("Installed helper IL differs from the reviewed source")
    for required in ("UnityEngine.UI.Outline", "SetVerticesDirty", "1.5", "2.5"):
        if required not in installed_il:
            raise ValueError(f"Missing accepted word-outline implementation: {required}")
    bundle_path = data / "StreamingAssets/AssetBundles/Windows/langar.cy"
    bundle = load_bundle(bundle_path, WORK / "notebook-langar.bundle")
    groups = [group for group in bundle["linesdict"] if group["label"] == "poetrywords"]
    if len(groups) != 1 or len(groups[0]["values"]) != 228:
        raise ValueError("Expected one 228-word notebook group")
    shaped = 0
    for index, raw in enumerate(groups[0]["values"]):
        logical = decode_body(raw)
        if not any("\u0600" <= char <= "\u06ff" for char in logical):
            continue
        if encode_body(logical) != raw:
            raise ValueError(f"Inconsistent Arabic notebook shaping at row {index}")
        shaped += 1
    marshmallow = groups[0]["values"][118]
    if decode_body(marshmallow) != "مارشميلو" or marshmallow != encode_body("مارشميلو"):
        raise ValueError("Marshmallow joining regressed")
    screenshot = evidence / "NOTEBOOK-FINAL-ACCEPTED.png"
    require_png(screenshot)
    report = {
        "case": "notebook-selection",
        "accepted_screenshot": str(screenshot),
        "arabic_words_verified": shaped,
        "marshmallow_joining": "مارشميلو",
        "installed_helper_matches_source_il": True,
        "helper_sha256": sha256(managed / "ArabicOutlineFix.dll"),
        "langar_sha256": sha256(bundle_path),
    }
    (WORK / "notebook-selection.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("NOTEBOOK_SELECTION_VERIFIED")


def free_display():
    for number in range(102, 120):
        if not Path(f"/tmp/.X11-unix/X{number}").exists():
            return f":{number}"
    raise RuntimeError("No free X display for scene sweep")


# Continuation labels that require a caller's local Ren'Py stack. Load their
# asset bundles without executing them as invalid standalone entry points.
RESOURCE_ONLY_LABELS = {
    "before_main_menu",
    "ch22_main2",
    "ch30_end",
    "ch30_main2",
    "main_menu",
    "pluscredits",
    "sm1",
}


def scene_labels(game):
    bundle_dir = game / "Doki Doki Literature Club Plus_Data/StreamingAssets/AssetBundles/Windows"
    labels = sorted(path.name[6:-3] for path in bundle_dir.glob("label *.cy"))
    if len(labels) < 70:
        raise ValueError(f"Unexpected scene-label inventory: {len(labels)}")
    for required in ("ch0_main", "ch40_main", "poem", "credits", "sn1", "sy4"):
        if required not in labels:
            raise ValueError(f"Missing required scene family: {required}")
    return labels


def prepare_scene_game(game, work, labels_override=None):
    managed = game / "Doki Doki Literature Club Plus_Data/Managed"
    build = work / "build"
    build.mkdir(parents=True, exist_ok=True)
    references = [
        "netstandard.dll",
        "DDLC.dll",
        "UnityEngine.CoreModule.dll",
        "SimpleExpressionEngine.dll",
    ]
    command = ["mcs", "-target:library", "-optimize+", f"-out:{build / 'ArabicSceneSmoke.dll'}"]
    command += [f"-r:{managed / reference}" for reference in references]
    command += [ROOT / "tools/scene_smoke/SceneSmoke.cs"]
    run(command)
    cecil = ROOT / ".work/technical/vendor/Mono.Cecil.dll"
    run([
        "mcs", "-target:exe", "-optimize+", f"-out:{build / 'PatchSceneSmoke.exe'}",
        f"-r:{managed / 'netstandard.dll'}", f"-r:{cecil}",
        ROOT / "tools/scene_smoke/PatchSceneSmoke.cs",
    ])
    shutil.copy2(cecil, build / "Mono.Cecil.dll")
    shutil.copy2(managed / "netstandard.dll", build / "netstandard.dll")
    env = os.environ.copy()
    env["MONO_PATH"] = str(build)
    run([
        "mono", build / "PatchSceneSmoke.exe", managed / "DDLC.dll", build / "DDLC.dll"
    ], env=env)
    copy = work / "game"
    shutil.copytree(game, copy, copy_function=os.link)
    target = copy / "Doki Doki Literature Club Plus_Data/Managed"
    (target / "DDLC.dll").unlink()
    shutil.copy2(build / "DDLC.dll", target / "DDLC.dll")
    shutil.copy2(build / "ArabicSceneSmoke.dll", target / "ArabicSceneSmoke.dll")
    labels = labels_override or scene_labels(game)
    # Continuation labels are checked as resource bundles before any script is
    # executed. Loading them later can unload a running scene's dependencies.
    labels = sorted(labels, key=lambda label: (label not in RESOURCE_ONLY_LABELS, label))
    entries = [label + ("|resource" if label in RESOURCE_ONLY_LABELS else "|execute") for label in labels]
    (copy / "scene-smoke-labels.txt").write_text("\n".join(entries) + "\n", encoding="utf-8")
    return copy, labels


def scene_sweep(game, prefix, timeout, labels_override=None):
    # The final archive check correlates all three runtime reports with the
    # same candidate. Cleaning scene artifacts must not discard the two
    # interactive reports that were already collected in this work directory.
    preserved = {}
    for name in ("input-controls.json", "notebook-selection.json"):
        path = WORK / name
        if path.is_file():
            preserved[name] = path.read_bytes()
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    for name, data in preserved.items():
        (WORK / name).write_bytes(data)
    # Isolate the sweep from saved-game error dialogs and other Wine tests.
    prefix = WORK / "prefix"
    copy, labels = prepare_scene_game(game, WORK, labels_override)
    display = free_display()
    xvfb_log = (WORK / "xvfb.log").open("wb")
    wine_log = (WORK / "wine.log").open("wb")
    xvfb = subprocess.Popen(
        ["Xvfb", display, "-screen", "0", "1280x720x24", "-ac"],
        stdout=xvfb_log,
        stderr=subprocess.STDOUT,
    )
    env = os.environ.copy()
    env.update({"DISPLAY": display, "WINEPREFIX": str(prefix), "WINEDEBUG": "-all"})
    process = None
    results_path = copy / "scene-smoke-results.jsonl"
    started = time.monotonic()
    last_navigation = 0.0
    captured = set()
    try:
        time.sleep(2)
        process = subprocess.Popen(
            ["wine", "Doki Doki Literature Club Plus.exe"],
            cwd=copy,
            env=env,
            stdout=wine_log,
            stderr=subprocess.STDOUT,
        )
        while time.monotonic() - started < timeout:
            if process.poll() is not None:
                raise RuntimeError(f"Game exited before scene sweep completion: {process.returncode}")
            events = []
            if results_path.exists():
                for line in results_path.read_text(encoding="utf-8").splitlines():
                    try:
                        events.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
            if any(event["event"] == "DONE" for event in events):
                break
            if any(event["event"] == "RUNNER_EXCEPTION" for event in events):
                raise RuntimeError(f"Scene runner failed: {events[-1]}")
            now = time.monotonic()
            if not results_path.exists() and now - last_navigation > 20:
                run([
                    "sh", "-c",
                    "WIN=$(xdotool search --onlyvisible --name '^Doki Doki Literature Club Plus$' | head -1); "
                    "if [ -n \"$WIN\" ]; then xdotool windowfocus --sync \"$WIN\" key space "
                    "mousemove 150 310 click 1; fi",
                ], env=env)
                last_navigation = now
            for event in events:
                label = event.get("label", "")
                if event["event"] == "START" and label in {"ch0_main", "poem", "ch30_main", "sn1", "credits"}:
                    if label not in captured and now - started > 2:
                        time.sleep(1)
                        run(["import", "-window", "root", WORK / f"scene-{label}.png"], env=env)
                        captured.add(label)
            time.sleep(2)
        else:
            raise TimeoutError(f"Scene sweep exceeded {timeout} seconds")
    finally:
        if process is not None and process.poll() is None:
            subprocess.run(["wineserver", "-k"], env=env, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=False)
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        xvfb.terminate()
        try:
            xvfb.wait(timeout=10)
        except subprocess.TimeoutExpired:
            xvfb.kill()
            xvfb.wait()
        xvfb_log.close()
        wine_log.close()
    if not results_path.exists():
        raise ValueError("Scene runner produced no result file")
    events = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines()]
    starts = [event["label"] for event in events if event["event"] == "START"]
    passes = [event["label"] for event in events if event["event"] == "PASS"]
    failures = [event for event in events if event["event"] in {
        "FAIL", "ERROR", "EXCEPTION", "JUMP_EXCEPTION", "RUNNER_EXCEPTION"
    }]
    done = [event for event in events if event["event"] == "DONE"]
    if starts != labels or passes != labels or failures or len(done) != 1:
        (WORK / "scene-failures.json").write_text(
            json.dumps(failures, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        raise ValueError(
            f"Scene sweep failed: starts={len(starts)} passes={len(passes)} failures={len(failures)}"
        )
    player_log = prefix / "drive_c/users/ai/AppData/LocalLow/Team Salvato/Doki Doki Literature Club Plus/Player.log"
    if player_log.exists():
        shutil.copy2(player_log, WORK / "Player.log")
    report = {
        "case": "scene-sweep",
        "labels": labels,
        "label_count": len(labels),
        "executed_labels": sum(event["event"] == "START" and event.get("detail") == "execute" for event in events),
        "resource_only_labels": sum(event["event"] == "START" and event.get("detail") == "resource" for event in events),
        "passed": len(passes),
        "failed": 0,
        "managed_errors": 0,
        "managed_exceptions": 0,
        "candidate_ddlc_sha256": sha256(game / "Doki Doki Literature Club Plus_Data/Managed/DDLC.dll"),
        "test_only_ddlc_sha256": sha256(copy / "Doki Doki Literature Club Plus_Data/Managed/DDLC.dll"),
        "screenshots": sorted(path.name for path in WORK.glob("scene-*.png")),
    }
    if report["candidate_ddlc_sha256"] == report["test_only_ddlc_sha256"]:
        raise ValueError("Test-only scene hook leaked into the candidate")
    (WORK / "scene-sweep.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("SCENE_SWEEP_VERIFIED")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True, choices=["input-controls", "notebook-selection", "scene-sweep"])
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--prefix", type=Path, default=DEFAULT_PREFIX)
    parser.add_argument("--timeout", type=int, default=1200)
    parser.add_argument("--labels", help="comma-separated subset for developing the scene runner")
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    game = args.game_dir.resolve()
    if args.case == "input-controls":
        input_controls(game, args.evidence_dir.resolve())
    elif args.case == "notebook-selection":
        notebook_selection(game, args.evidence_dir.resolve())
    else:
        labels_override = args.labels.split(",") if args.labels else None
        scene_sweep(game, args.prefix.resolve(), args.timeout, labels_override)


if __name__ == "__main__":
    main()
