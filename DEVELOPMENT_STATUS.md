# Walk2World development status

## 24 December evidence/calibration continuation

Uncommitted working tree based on 84d4bcb. Latest receipt-backed results: system
194/1, isolated CPU 193/2, Node 9, six strict GLB checks, all exit 0. Four later
focused packaging/receipt checks passed. Original hashes: 231/231. Browser
evidence and calibration variants complete without errors; Unity remains pending.
Bedroom experimental variant recovers one door but lacks the original entrance
and window. See [current report](docs/opening_calibration_20261224.md).
Next: structural boundary/anchor evidence, not automatic adoption of this variant.

## 24 December local checkpoint (uncommitted)

Base 84d4bcb, branch checkpoint/colab-validation-20261223; origin matches that
base by read-only ls-remote. Local fixes and pending scope are recorded in
[batch report](docs/p0_batch_20261224.md). System 184/1, isolated 183/2, Node 9;
all processes exit 0. Packaging has one additional focused pass. Last GPU and
Unity status below remain historical. Next: evidence-aware opening/scale repair.

23 December 2026. Branch `checkpoint/colab-validation-20261223` starts at
verified origin/main `3515e5d4151c7514ef24b9457bfc3250ddcfabab`.
The [remote checkpoint](https://github.com/srujalgupta/Walk2World/tree/checkpoint/colab-validation-20261223)
was verified at `a71f7139de148c5ff1be4035a330c2292e5d1f2f` for this GPU batch.
[Ubuntu CI passed](https://github.com/srujalgupta/Walk2World/actions/runs/51307630266)
for that worker base. Follow-up code revisions are cf656bf and e53c858.
[Check the current branch runs](https://github.com/srujalgupta/Walk2World/actions?query=branch%3Acheckpoint%2Fcolab-validation-20261223)
for subsequent commits. Use `python -m tools.dev sync-status` and
`python -m tools.dev report` for current remote SHA, HEAD, changed path
count, local worker revisions and comparisons. Main remains separate.

The 76-file worker that actually ran has SHA-256
`2069c5f971ca559599484b92938d095c6387bb68e60a553490df7f76cf483d37`.
The private [interactive review](outputs/colab/863d53d9252b46b2b3dd7be1331c8990/Room_review.html)
and [verified comparison](outputs/colab/863d53d9252b46b2b3dd7be1331c8990/comparison_d0649a47.json)
are on the development workstation. Read the [GPU guide](GPU_VALIDATION_GUIDE.md)
for offline verification. No GPU rerun is required to inspect this batch.

| Area | Latest evidence |
| --- | --- |
| Implemented | Manifest validation, reconstruction and clearance diagnostics, journal recovery, three exports, Studio edits, Unity package, CLI and Run All workflow |
| Locally tested | Windows Python 164 passed / 1 skipped, isolated 163 / 2, all 231 original hashes matched. Node 8 passed, isolated pip check clean |
| Cached reconstruction | outputs/colab_baseline_riwljr4z/20261223_103720_699d13d7 and 20261223_103740_db31ea59 both resumed, 0 critical, 3 and 14 warnings |
| Browser verified | Both fresh rooms passed Playwright Chromium with the ceiling cutaway in all modes. No bedroom door available to exercise. [Benchmarks](BENCHMARK_REPORT.md) include times and output paths |
| Experimental | Adaptive selection and opening placement. Bedroom entrance, sweep conflicts, kitchen support and four orphan meshes require review |
| GPU verified | Tesla T4 CUDA 13.0. Both videos completed VGGT, DINO and SAM, and generated all six GLBs. No Unity or survey claim |
| Drive verified | Mounted folder ID matched. Retrieved both completed results after interruption. All 44 inference and 160 journaled output files verified. Zero assignments on the server. Local stop receipt missing |
| Unity pending | [CPU fixture and engine tests](UNITY_TESTING_GUIDE.md) prepared. No Editor run |
| Physical survey pending | No measured reference dimensions. [Reconstruction](RECONSTRUCTION_QUALITY_REPORT.md) and [clearance](PLAYABILITY_REPORT.md) describe remaining findings |

Next label bedroom doorway and storage observations against source views,
check physical reference lengths, then replay the recovered predictions on CPU.
The new bedroom has no accepted openings. Keep the saved scenes intact. Preserve
scene_manifest.json as the interchange contract and all original captures.
