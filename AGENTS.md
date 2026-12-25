# Walk2World development continuity

Codex and Google Antigravity share this repository. Neither may depend on the
other tool's conversation history.

## Core architectural principle

Walk2World must generalize to unseen environments. User-specific physical
measurements are optional calibration inputs and independent evaluation
references. They must never become hardcoded reconstruction assumptions.

- Treat user-supplied real-world measurements as a private evaluation dataset
  outside public Git commits; never feed them into Mode A (Automatic) baseline
  evaluation or hardcode room/furniture/opening dimensions, room IDs, frame
  numbers, camera indices, or expected opening counts.
- Keep Mode A (Automatic), Mode B (Assisted, single optional measurement), and
  Mode C (Precision, multiple optional measurements) strictly separated; never
  report measurement-corrected outputs as automatic AI accuracy.
- Every algorithm change must be generally motivated and validated across
  multiple environments (development, regression, synthetic, and held-out
  evaluations when available).

## Continuity workflow

- Read PROJECT_STATE.md, ENGINEERING_HANDOVER.md, DEVELOPMENT_ROADMAP.md,
  CHANGELOG.md, relevant docs and the Git diff before editing.
- Preserve inherited uncommitted work, videos, generated outputs and history.
- Keep scene_manifest.json as the architecture contract; make focused changes.
- At the start of each significant batch, record scope and pending checks in all
  four continuity files. Update them during long batches and at completion with
  files changed, decisions, dependencies, actual tests, issues and the exact next task.
- Preserve older entries; distinguish historical claims from fresh verification.
- Record genuine measurements in BENCHMARK_REPORT.md. Distinguish synthetic/mocked
  tests, cached data checks, real GPU inference, browser interactions and Unity tests.
- Do not download weights, replace CUDA/PyTorch, overwrite captured outputs or push
  to GitHub without user authorization.
- Read DEVELOPMENT_STATUS.md and the validation guides before synchronization.
  Keep the status index, relevant guides and BENCHMARK_REPORT.md current.
- Review files for credentials, private data and generated artifacts before
  staging. Get approval before the first commit, push and first cloud write.
  Never force push or change sharing permissions.
- Colab testing is opt-in. Use the official CLI or Run All notebook, verify
  the selected revision and free allocation, and release only the test runtime.
  Do not retry quota failures or consume paid units without explicit approval.
