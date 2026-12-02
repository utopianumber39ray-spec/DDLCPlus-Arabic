#!/usr/bin/env python3
"""Verify GitHub publication, source synchronization, and local cleanup."""

import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REPO = "utopianumber39ray-spec/DDLCPlus-Arabic"
VERSION = "v1.5.1"
ARCHIVE_NAME = f"DDLCPlus-Arabic-Full-{VERSION}.zip"
PATCH_NAME = f"DDLCPlus-Arabic-Patch-v1.5.0-to-{VERSION}.zip"
ARTIFACTS = (ARCHIVE_NAME, PATCH_NAME)


def gh(*args):
    result = subprocess.run(["gh", *args], check=True, stdout=subprocess.PIPE)
    return result.stdout.decode("utf-8")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    releases = json.loads(gh("release", "list", "--repo", REPO, "--limit", "100", "--json", "tagName"))
    if [release["tagName"] for release in releases] != [VERSION]:
        raise ValueError(f"Old or missing releases remain: {releases}")
    release = json.loads(gh(
        "api", f"repos/{REPO}/releases/tags/{VERSION}"
    ))
    expected_assets = {name for artifact in ARTIFACTS for name in (artifact, artifact + ".sha256")}
    published_assets = {asset["name"]: asset for asset in release["assets"]}
    if published_assets.keys() != expected_assets:
        raise ValueError(f"Release assets differ: {sorted(published_assets)}")
    for artifact in ARTIFACTS:
        archive = ROOT / ".work/final" / artifact
        digest = sha256(archive)
        asset = published_assets[artifact]
        if asset["size"] != archive.stat().st_size:
            raise ValueError(f"Published archive size differs: {artifact}")
        if asset.get("digest") and asset["digest"] != "sha256:" + digest:
            raise ValueError(f"Published archive digest differs: {artifact}")
        checksum = (ROOT / (artifact + ".sha256")).read_text(encoding="utf-8").split()[0]
        if checksum != digest:
            raise ValueError(f"Tracked checksum differs from final archive: {artifact}")
    local_head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True
    ).stdout.strip()
    default_branch = json.loads(gh("api", f"repos/{REPO}"))["default_branch"]
    remote = json.loads(gh("api", f"repos/{REPO}/commits/{default_branch}"))
    if remote["sha"] != local_head or release["target_commitish"] not in (local_head, default_branch):
        raise ValueError("Source or release target is not the pushed HEAD")
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True
    ).stdout
    if status:
        raise ValueError("Source tree has unpublished changes")
    old_local = sorted((ROOT.parent / "game-test").glob("DDLCPlus-Arabic-Full-v1.[0-4]*.zip"))
    if old_local:
        raise ValueError(f"Old local release archives remain: {old_local}")
    print("FINAL_RELEASE_VERIFIED")


if __name__ == "__main__":
    main()
