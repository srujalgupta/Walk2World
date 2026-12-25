"""CLI runner for Walk2World generalization benchmarks.

Supports:
1. Synthetic benchmark suite across Mode A (Automatic), Mode B (Assisted), and
   Mode C (Precision) with strict segregation.
2. Evaluating a reconstructed `scene_manifest.json` against an optional private
   ground-truth JSON file (never leaking private data into Git).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.artifact_io import atomic_json
from src.evaluation.dataset_adapters import PrivateMeasurementAdapter
from src.evaluation.metrics import aggregate_reports, evaluate_scene
from src.evaluation.synthetic_rooms import generate_synthetic_suite
from src.reconstruction_modes import apply_assisted_mode, apply_precision_mode


def run_synthetic_benchmark(*, count: int = 21, seed: int = 20261225, scale_sigma: float = 0.08) -> dict[str, Any]:
    """Run synthetic rooms through Mode A, Mode B, and Mode C with strict mode separation."""
    suite = generate_synthetic_suite(count=count, seed=seed, scale_sigma=scale_sigma)
    reports: list[dict[str, Any]] = []
    for item in suite:
        gt = item["ground_truth"]
        pred_a = item["mode_a_pred"]
        pred_b, _ = apply_assisted_mode(pred_a, item["assisted_ref"], split_role="synthetic")
        pred_c, _ = apply_precision_mode(pred_a, item["precision_refs"], split_role="synthetic")

        reports.append(evaluate_scene(pred_a, scene_id=item["scene_id"], ground_truth=gt, dataset_split="synthetic", expected_mode="mode_a_automatic"))
        reports.append(evaluate_scene(pred_b, scene_id=item["scene_id"], ground_truth=gt, dataset_split="synthetic", expected_mode="mode_b_assisted"))
        reports.append(evaluate_scene(pred_c, scene_id=item["scene_id"], ground_truth=gt, dataset_split="synthetic", expected_mode="mode_c_precision"))

    return {
        "benchmark": "synthetic_generalization_suite",
        "disclaimer": "Synthetic perturbation suite validates metrics, layout diversity, and Mode A/B/C separation — NOT real-world video accuracy.",
        "scene_count": len(suite),
        "seed": seed,
        "scale_sigma": scale_sigma,
        "summary": aggregate_reports(reports),
        "reports": reports,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_syn = sub.add_parser("synthetic", help="Run randomized synthetic Mode A/B/C benchmark")
    p_syn.add_argument("--count", type=int, default=21)
    p_syn.add_argument("--seed", type=int, default=20261225)
    p_syn.add_argument("--scale-sigma", type=float, default=0.08)
    p_syn.add_argument("--out", type=Path, required=True)

    p_eval = sub.add_parser("eval", help="Evaluate one reconstructed manifest against optional private GT JSON")
    p_eval.add_argument("manifest", type=Path)
    p_eval.add_argument("--gt", type=Path, default=None)
    p_eval.add_argument("--split", default="unspecified")
    p_eval.add_argument("--expect-mode", default=None)
    p_eval.add_argument("--out", type=Path, required=True)

    args = parser.parse_args()
    if args.cmd == "synthetic":
        res = run_synthetic_benchmark(count=args.count, seed=args.seed, scale_sigma=args.scale_sigma)
        atomic_json(args.out, res)
        print(json.dumps(res["summary"], indent=2))
    else:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        gt = PrivateMeasurementAdapter(args.gt).load() if args.gt else None
        rep = evaluate_scene(manifest, ground_truth=gt, dataset_split=args.split, expected_mode=args.expect_mode)
        atomic_json(args.out, rep)
        print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
