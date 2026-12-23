# Walk2World development status

23 December 2026. Branch `checkpoint/colab-validation-20261223` starts at
verified origin/main `3515e5d4151c7514ef24b9457bfc3250ddcfabab`.
The [remote checkpoint](https://github.com/srujalgupta/Walk2World/tree/checkpoint/colab-validation-20261223)
was fetched and matched `96bff68787487fc5ead64010a27354e138d6d37e`.
[Ubuntu CI passed](https://github.com/srujalgupta/Walk2World/actions/runs/51301010524)
at that revision. Current CLI code revision is `0c3e02787138a672a73b25e6e06ef60b29cda247`.
[Check the current branch runs](https://github.com/srujalgupta/Walk2World/actions?query=branch%3Acheckpoint%2Fcolab-validation-20261223)
for subsequent commits. Use `python -m tools.dev sync-status` and
`python -m tools.dev report` for current remote SHA, HEAD, changed path
count, local worker revisions and comparisons. Main remains separate.

The worker packaged at 0c3e027 passed resume with SHA-256
`7af0650d9eb731590f1ae06a4d7b893fb1210eae0baf52d76406b89636c65578`.
Every commit changes the worker base. Use the new digest printed by
`python -m tools.run_colab_tests --all-rooms` at the final checkout.

| Area | Latest evidence |
| --- | --- |
| Implemented | Manifest validation, reconstruction and clearance diagnostics, journal recovery, three exports, Studio edits, Unity package, CLI and Run All workflow |
| Locally tested | Windows Python 148 passed / 1 skipped, isolated 147 / 2, Node 8 passed, pip check clean, six strict GLB comparisons and all 231 original hashes matched |
| Cached reconstruction | outputs/colab_baseline_riwljr4z/20261223_103720_699d13d7 and 20261223_103740_db31ea59 both resumed, 0 critical, 3 and 14 warnings |
| Browser verified | Playwright Chromium both rooms and public sample passed. [Benchmarks](BENCHMARK_REPORT.md) include times and output paths |
| Experimental | Adaptive selection and opening placement. Bedroom entrance, sweep conflicts, kitchen support and four orphan meshes require review |
| Colab blocked | Official CLI 0.8.1 installed in WSL2 Ubuntu. No account session, verified free T4, inference or GPU benchmark yet. Transport and model tests used mocks |
| Drive pending | No authenticated mount, remote inventory, write or model download. Only a verified worker and free run are approved |
| Unity pending | [CPU fixture and engine tests](UNITY_TESTING_GUIDE.md) prepared. No Editor run |
| Physical survey pending | No measured reference dimensions. [Reconstruction](RECONSTRUCTION_QUALITY_REPORT.md) and [clearance](PLAYABILITY_REPORT.md) describe remaining findings |

Next follow [Google sign-in and verification](GPU_VALIDATION_GUIDE.md). Confirm
the intended Drive root, existing caches and free eligibility before requesting
one T4. Validate all downloaded outputs against the saved rooms. Preserve
scene_manifest.json as the interchange contract and all original captures.
