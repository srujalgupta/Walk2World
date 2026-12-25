# Real-World Validation Guide (Phases 4 & 7)

## Private Ground-Truth Evaluation Workflow

1. Store your private tape measurements in a **gitignored** local JSON file
   (e.g., `private_eval/bedroom.private.json`). Never commit it to Git or paste
   private values into public docs.
2. First generate and freeze the **Mode A (Automatic)** reconstruction without
   passing any measurement data.
3. Evaluate independently:

```powershell
python -m src.evaluation.runner eval <path/to/scene_manifest.json> `
  --gt private_eval/bedroom.private.json `
  --split development `
  --expect-mode mode_a_automatic `
  --out outputs/eval_bedroom_mode_a.json
```

4. Keep **Mode B (Assisted, 1 measurement)** and **Mode C (Precision, 2+
   measurements)** in separate reports with `--expect-mode mode_b_assisted` or
   `--expect-mode mode_c_precision`. The evaluator refuses to score a
   measurement-corrected manifest as Mode A.
5. Use distinct rooms/kitchens without measurements as regression checks, and
   reserve unseen houses / authorized public datasets for `held_out_unseen`.

## Evaluation-Kind Provenance (Never Mix)

- `synthetic_geometry` — perturbed/corrupted synthetic layouts
- `cached_prediction` — CPU replay of saved GPU inference outputs
- `rendered_synthetic_video` — full pipeline on rendered synthetic videos
- `real_end_to_end_video` — full pipeline on unseen real walkthrough videos
