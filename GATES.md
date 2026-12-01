# Gates: final gameplay stabilization

Scope: reproduce and fix automatic skip and selected-word corruption, exercise game content, and publish a verified replacement release.

- [x] G1: this ledger states outcomes that can fail
  CHECK: node /home/ai/.config/opencode/skills/unlazy/scripts/gate-lint.mjs GATES.md
  EXPECT: LINT OK
  EVIDENCE: automatic-evidence=v1; definition-sha256=5ffb62e718538416355082ca8557c776417a499a51afff651b912bf8e3a35bbe; exit=0; EXPECT=matched; output-sha256=48630b7361dd44ee870917b12c3d19b9d7bdea738aaca16bb04d4cab83b772d2; output-bytes=8; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries

- [x] G2: skip and auto-forward remain off until explicitly enabled and normal dialogue advances only on input
  CHECK: ../venv/bin/python tools/verify_final_gameplay.py --case input-controls
  EXPECT: INPUT_CONTROLS_VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=ba7e3e4e83a4516fda6fbb27519dc2c1076d74fde46048b0f4f55bc786581bf7; exit=0; EXPECT=matched; output-sha256=da0d1626ab84793054a041375c8a15971a7a0c1e6822aa762ea1f16fb08ffc9e; output-bytes=518; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries

- [x] G3: selecting Arabic poem-notebook words produces clean glyphs without pink outline fragments
  CHECK: ../venv/bin/python tools/verify_final_gameplay.py --case notebook-selection
  EXPECT: NOTEBOOK_SELECTION_VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=03353f55e0ae69cf148312fb8bbea30606ae1b38ee54285a0f8e3dc85e3329b2; exit=0; EXPECT=matched; output-sha256=02962c843c69ab217c5f59a25ac591f843babd9edf8f234eb05fab5ba72d622a; output-bytes=28; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries

- [x] G4: story, poems, notebook, history, settings, and side-story scene sweep completes without managed exceptions or crashes
  CHECK: python3 tools/verify_final_gameplay.py --case scene-sweep
  EXPECT: SCENE_SWEEP_VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=3194e13875e7db0efa2a33362ba92a88523ac0fcd8e259fb5248a935132e2d5a; exit=0; EXPECT=matched; output-sha256=180a12fc56e7c2be86c33c6776172691a772d6c7900ea14665fdd864f63723dd; output-bytes=48; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries

- [x] G5: the candidate passes managed/static regression checks and the full ZIP passes integrity and content checks
  CHECK: bash tools/verify_final_candidate.sh
  EXPECT: FINAL_CANDIDATE_VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=5810cd5ac57476b0122536a5ec7cc511cdedabd9cc068b9bcb48b80f1595bf30; exit=0; EXPECT=matched; output-sha256=5bd442edbbfd3a2e7675c941e9108c02ca03993eeddf72cd4970cd4bd89e8316; output-bytes=2018; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries

- [x] G6: source is pushed and the verified replacement release is the only current full release
  CHECK: python3 tools/verify_final_release.py
  EXPECT: FINAL_RELEASE_VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=48a3b22e8ead95bd49eb06153bfad7ca9851dcf667535a530cadf7812ffb2e5f; exit=0; EXPECT=matched; output-sha256=55bf9e2419ef705558629345dc5df6cb131d82e5a3da90e2b780295c8be34b4f; output-bytes=23; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries

- [x] G7: the v1.5.0-to-v1.5.1 patch contains only the changed dialogue helper and produces the tested v1.5.1 payload
  CHECK: python3 tools/verify_incremental_patch.py
  EXPECT: INCREMENTAL_PATCH_VERIFIED
  EVIDENCE: automatic-evidence=v1; definition-sha256=c87421751174f09b9cbaa43f7d9e38d405728aaa8c8d3bf8feb862e1a332419e; exit=0; EXPECT=matched; output-sha256=be9adf656b0a15eb3611b01b14809672f62b583031a286174cd04ad2fdf22506; output-bytes=97; shell=/bin/sh; cwd=/home/ai/.t3/scratch/2026-11-27-github-ddlc-f20f8271/DDLCPlus-Arabic; path=a18cb5468520/15 entries
