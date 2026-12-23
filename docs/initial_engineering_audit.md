# Initial engineering audit — 2026-12-22

Evidence: working tree at `main` / `3515e5d`, inherited diff, Python source and test
inspection, Colab cells, viewer source, repository planning docs, saved manifests,
asset catalog and GLB JSON metrics. The private linked chat was inaccessible.
Historical proposals are context; their commercial/performance claims were not
revalidated. No new inference, browser interaction or Unity execution is claimed.

1. **Architecture:** OpenCV preflight/keyframes -> Colab VGGT/DINO/SAM caches ->
   semantic lifting and CPU geometry -> V1 manifest -> textures, optional TripoSR
   and library assets -> three separated GLBs -> single-file Three.js viewer.
   The manifest remains the central contract. Initial source sizes: reconstructor
   2,834 lines, builder 1,575, textures 1,287, assets 706; eight modules total 7,156.
2. **Existing functionality:** cached single-room reconstruction, scale estimation,
   floor leveling, rectilinear/L-shaped layouts, openings and hinged doors, elevated
   props, realistic/stylized/greybox exports, texture extraction and selectable
   viewer objects. Baseline suite: 25 passing CPU/synthetic/mocked tests.
3. **Differences from earlier audit/history:** saved room/triangle counts match the
   supplied audit, but PROJECT_STATE.md's 19-test/10-prop kitchen snapshot is stale.
   Torch is installed now (2.12.0+cpu); scikit-image is absent and its test is mocked.
   Inherited edits alter perimeter/sink/cupboard cleanup and hero eligibility.
4. **Confirmed gaps at baseline:** all six supplied validation probes accepted;
   four kitchen hero files unreferenced; no separate ceilings; exact reconstruction
   transform not stored; no versioned run manifest or durable viewer-edit contract.
   Viewer source has unsynchronized GLB loads and unreleased object URLs. A1 fixes
   five invalid probes and reports unusual placement without rejecting edits.
5. **Unverified concerns:** why orphan hero files lost references, historical model
   revisions/configurations, ground-truth dimensions, quality of inferred geometry,
   cached reconstruction drift and actual browser failure frequency. Saved bedroom
   target-width/length metadata suggests adjustment but does not establish its origin.
6. **Environment/dependencies:** Python 3.14.4, installed CPU geometry dependencies,
   pytest and jsonschema; torch cannot use CUDA. RTX 5050 Laptop hardware is present.
   Full version pins, CPU/GPU/dev separation and clean installations remain A4 work.
   No Unity package; no editor found at standard Hub path. No environment changed.
7. **Tests:** first sandbox baseline was 17 pass / 8 temp-fixture errors; approved
   retry was 25 pass. After A1: 75 pass / 1 symlink-privilege skip / 3 diagnostic
   warnings. Six isolated saved-room exports retain metrics and semantic nodes;
   source checksums unchanged. See BENCHMARK_REPORT.md for actual measurements.
8. **Order:** A1 -> A2 hero lifecycle -> A3/A5 reproducibility and exact alignment ->
   A4 verified environments, then B semantic/game geometry, C Unity, D persistent
   Studio and calibration, measured E/F/G quality/performance, deferred expansion.
9. **Avoid:** resetting inherited changes, overwriting captured outputs, rerunning
   defaults over calibrated rooms, attaching hero files by filename, downloading
   weights locally, replacing CUDA/PyTorch, untested broad refactors, claiming real
   AI/engine success from mocks, or pushing without authorization.

Current completion and next command-level tasks live in ENGINEERING_HANDOVER.md.
