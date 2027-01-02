"""CLI entry point for CPU-only Engine V3.0 Alpha 2 multi-window rehearsal."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.house_rehearsal import run_90s_cpu_rehearsal, run_all_16_failure_tests


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument("--frames", type=int, default=96)
    p.add_argument("--skip-failures", action="store_true")
    args = p.parse_args()

    reh = run_90s_cpu_rehearsal(args.work_dir / "rehearsal", n_frames=args.frames)
    fail_rep = None if args.skip_failures else run_all_16_failure_tests(args.work_dir / "failures")
    out = {"rehearsal": reh, "failure_tests": fail_rep}
    (args.work_dir / "rehearsal_report.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({
        "input_windows": reh["bridge_diagnostics"]["input_window_count"],
        "accepted_edges": reh["bridge_diagnostics"]["accepted_edge_count"],
        "inferred_rooms": reh["bridge_diagnostics"]["inferred_room_count"],
        "direct_fixture_poses_used": reh["direct_fixture_poses_used"],
        "automatic_alignment_complete": reh["automatic_alignment_complete"],
        "glb_valid": reh["glb_valid"],
        "nav_reachable": reh["nav_reachable"],
        "failures_passed": f"{fail_rep['passed']}/{fail_rep['total']}" if fail_rep else "skipped",
    }, indent=2))
    if fail_rep and not fail_rep["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
