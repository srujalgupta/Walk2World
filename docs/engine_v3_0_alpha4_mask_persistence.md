# Alpha 4 numerical SAM persistence

The Alpha 3 callback discarded arrays and returned keys only. No other persistence
path existed. Canonical per-frame NPZ stores [N,H,W] arrays; JSON is committed last
with SHA-256, size, identity, dtype, coordinates, preprocessing, version, input
fingerprint and ordered detection references. Every resume hit loads and verifies
numerical arrays with allow_pickle=False. Legacy per-frame-stem NPZ is supported
by read_legacy_masks; metadata-only historical entries are regenerated.

Production callback scopes run VGGT windows, release owning model references,
then all unique DINO frames, release, then SAM frames, release in finally. Lazy
sessions preserve independent VGGT window inputs without model reloads. A complete
warm resume loads no models. The previously unconditional authorized-GPU rejection
was replaced with required-callback checks; token and production guards remain.

Verification: 8 new CPU numerical tests; 9 existing worker/orchestrator tests.
Includes 12 ordered masks, temp cleanup, corrupt-file selective recovery, invalid
dimensions/missing arrays, interrupted commit, empty detections and exception
cleanup. Real model execution, VRAM and timing remain NOT TESTED.
