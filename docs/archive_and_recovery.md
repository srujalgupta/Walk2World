# Archive & Recovery Guide (Project Cleanup Stage B)

## 1. Reversible Quarantine Architecture

Stage B uses `tools/project_cleanup.py`, which **never permanently deletes files**. Instead:
1. Generates an explicit SHA-256-verified transaction manifest.
2. Runs `--dry-run` (default) before any move.
3. Moves allowlisted files into a private, non-cloud-synced local folder outside the repo:
   `<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\`
4. Preserves exact relative directory structure, file bytes, sizes, and timestamps.
5. Stores a durable backup copy of `transaction_manifest.json` inside the quarantine root.
6. Verifies 100% of quarantined file sizes and SHA-256 digests (`--verify`).

> **Disk-space honesty**: Moving files to a quarantine directory on the **same disk (`C:\`)** reduces active workspace size immediately while reclaiming **`0` physical disk bytes** until permanent deletion is explicitly authorized.

## 2. Exact Restoration Procedure

To verify quarantine integrity without changing the workspace:
```powershell
python -m tools.project_cleanup --manifest "<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\transaction_manifest.json" --verify
```

To restore **every** quarantined file back to its original path (refuses to overwrite any existing file):
```powershell
python -m tools.project_cleanup --manifest "<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\transaction_manifest.json" --restore
```

## 3. Historical Archive Plan (Deferred — Nothing Moved Yet)

Historical engine directories (`Legacy`, `V2.1`, `V2.2`, `V2.3`, `V2.4`, `V2.5`, `V2.6`, `V2.6.1`, `V2.6.2`, `V2.6.3`, `V2.6.4`) remain **in their original workspace locations** during Stage B. Future off-workspace cold archival should preserve:
- Canonical `scene_manifest.json` per room/version
- Unique benchmark JSON summaries & fixed-denominator observation diffs
- Representative GLB exports & unique verified screenshots
- Historical Git commit SHAs and reproduction commands

Active V2.6.5 RC1 (`outputs/release_candidates/v2_6_5/`, `outputs/engine_v2_6_5_20261226/`) is **explicitly excluded** from historical archival.
