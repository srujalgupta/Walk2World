# Walk2World development status

23 December 2026. Branch `checkpoint/colab-validation-20261223` starts at
verified origin/main `3515e5d4151c7514ef24b9457bfc3250ddcfabab`.
The [remote checkpoint](https://github.com/srujalgupta/Walk2World/tree/checkpoint/colab-validation-20261223)
matches code commit `a258a40e1d91ebf700a11591cdfbe21b62c18788` before the latest handover.
[Ubuntu CI passed](https://github.com/srujalgupta/Walk2World/actions/runs/51306479677)
for the balance, mount and legacy model cache changes.
[Check the current branch runs](https://github.com/srujalgupta/Walk2World/actions?query=branch%3Acheckpoint%2Fcolab-validation-20261223)
for subsequent commits. Use `python -m tools.dev sync-status` and
`python -m tools.dev report` for current remote SHA, HEAD, changed path
count, local worker revisions and comparisons. Main remains separate.

The verified 76-file worker packaged at a258a40 has SHA-256
`1788b5272c300ee3ab61b33e1ffffa26171232afd9219a96e9ad80d64931deb5`.
Every commit changes the worker base. Use the new digest printed by
`python -m tools.run_colab_tests --all-rooms` at the final checkout.

| Area | Latest evidence |
| --- | --- |
| Implemented | Manifest validation, reconstruction and clearance diagnostics, journal recovery, three exports, Studio edits, Unity package, CLI and Run All workflow |
| Locally tested | Windows Python 161 passed / 1 skipped, isolated 160 / 2, 231 original hashes matched. Earlier Node 8 passed, pip check clean and six strict GLB comparisons passed |
| Cached reconstruction | outputs/colab_baseline_riwljr4z/20261223_103720_699d13d7 and 20261223_103740_db31ea59 both resumed, 0 critical, 3 and 14 warnings |
| Browser verified | Playwright Chromium both rooms and public sample passed. [Benchmarks](BENCHMARK_REPORT.md) include times and output paths |
| Experimental | Adaptive selection and opening placement. Bedroom entrance, sweep conflicts, kitchen support and four orphan meshes require review |
| Colab authenticated | CLI 0.8.1 on WSL2 Ubuntu. Live Tesla T4 and CUDA 13.0 confirmed at zero paid balance. Model inference pending |
| Drive pending | Both video names and all three cache folders listed. First consent propagated but the mount failed. The fresh prompt timed out before acknowledgment. All sessions released. No verified Drive writes or weight downloads |
| Unity pending | [CPU fixture and engine tests](UNITY_TESTING_GUIDE.md) prepared. No Editor run |
| Physical survey pending | No measured reference dimensions. [Reconstruction](RECONSTRUCTION_QUALITY_REPORT.md) and [clearance](PLAYABILITY_REPORT.md) describe remaining findings |

Next follow [authenticated Drive verification](GPU_VALIDATION_GUIDE.md). Check
the mount and video and cache hashes before inference. Validate any downloaded
outputs against the saved rooms. Preserve
scene_manifest.json as the interchange contract and all original captures.
