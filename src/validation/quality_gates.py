"""Automated regression quality gates with explicit non-suppressed statuses.

Statuses:
- passed
- warning
- failed
- unverified
- manual_review_required

Thresholds are documented beside each gate so changes cannot silently regress
floor area, opening retention, camera coverage, duplicates, or export integrity.
"""
from __future__ import annotations

from typing import Any

from shapely.geometry import Polygon

from src.object_relations import analyze_cross_category_duplicates, infer_support_relationships
from src.validation.door_sweep import analyse_door_sweep_full_range


def evaluate_quality_gates(
    manifest: dict[str, Any],
    *,
    baseline_manifest: dict[str, Any] | None = None,
    quality_report: dict[str, Any] | None = None,
    opening_diagnostics: dict[str, Any] | None = None,
    max_area_drift_warning_pct: float = 15.0,
    max_area_drift_fail_pct: float = 65.0,
) -> dict[str, Any]:
    """Run deterministic regression quality gates without hiding any warnings."""
    gates: list[dict[str, Any]] = []

    def add(name: str, status: str, detail: str, **metrics: Any) -> None:
        gates.append({"gate": name, "status": status, "detail": detail, "metrics": metrics})

    poly = Polygon(manifest["floor"]["polygon_xz"])
    area = float(poly.area)
    doors = [o for w in manifest.get("walls", []) for o in w.get("openings", []) if o.get("type") == "door"]
    wins = [o for w in manifest.get("walls", []) for o in w.get("openings", []) if o.get("type") == "window"]

    # 1. Floor polygon validity
    if poly.is_valid and area > 0.5:
        add("floor_geometry", "passed", "Valid non-degenerate floor polygon.", area_m2=round(area, 4))
    else:
        add("floor_geometry", "failed", "Invalid or degenerate floor polygon.", area_m2=round(area, 4))

    # 2. Area drift vs baseline (when provided)
    if baseline_manifest is None:
        add("floor_area_drift", "unverified", "No baseline manifest supplied.", area_m2=round(area, 4))
    else:
        base_area = float(Polygon(baseline_manifest["floor"]["polygon_xz"]).area)
        pct = ((area - base_area) / max(base_area, 1e-6)) * 100.0
        if abs(pct) > max_area_drift_fail_pct:
            st = "failed"
        elif abs(pct) > max_area_drift_warning_pct:
            st = "warning"
        else:
            st = "passed"
        add("floor_area_drift", st, f"Area changed by {pct:+.2f}% vs baseline.",
            baseline_area_m2=round(base_area, 4), current_area_m2=round(area, 4), drift_pct=round(pct, 2))

    # 3. Opening retention vs baseline
    if baseline_manifest is None:
        add("opening_retention", "passed" if (doors or wins) else "warning",
            f"Current openings: {len(doors)} door(s), {len(wins)} window(s).",
            doors=len(doors), windows=len(wins))
    else:
        b_doors = sum(1 for w in baseline_manifest.get("walls", []) for o in w.get("openings", []) if o.get("type") == "door")
        b_wins = sum(1 for w in baseline_manifest.get("walls", []) for o in w.get("openings", []) if o.get("type") == "window")
        if len(doors) < b_doors or len(wins) < b_wins:
            st = "failed"
            msg = f"Lost opening(s): doors {b_doors}->{len(doors)}, windows {b_wins}->{len(wins)}."
        else:
            st = "passed"
            msg = f"Retained openings: doors {b_doors}->{len(doors)}, windows {b_wins}->{len(wins)}."
        add("opening_retention", st, msg, baseline_doors=b_doors, doors=len(doors),
            baseline_windows=b_wins, windows=len(wins))

    # 4. Physical scale verification
    if (manifest.get("studio") or {}).get("measurement"):
        add("metric_scale", "passed", "User-confirmed measurement attached.",
            calibration_source=manifest.get("calibration_source"))
    else:
        add("metric_scale", "manual_review_required",
            "Scale relies on inferred priors; tape measurement required.",
            calibration_source=manifest.get("calibration_source"))

    # 5. Cross-category duplicate furniture
    dups = analyze_cross_category_duplicates(manifest.get("props", []))
    if dups:
        add("duplicate_objects", "warning", f"{len(dups)} suspected multi-label duplicate pair(s).",
            count=len(dups), pairs=[[d["keep_id"], d["duplicate_id"]] for d in dups])
    else:
        add("duplicate_objects", "passed", "No high-overlap cross-category duplicate props detected.", count=0)

    # 6. Support relationships
    rels = infer_support_relationships(manifest.get("props", []), manifest.get("walls", []))
    unverified = [r["entity_id"] for r in rels if r["relation"] == "unverified"]
    if unverified:
        add("object_support", "warning", f"{len(unverified)} elevated prop(s) without clear support.",
            unverified_ids=unverified)
    else:
        add("object_support", "passed", "All props accounted for by floor, prop, or wall-mount relation.",
            unverified_ids=[])

    # 7. Full-range door sweep collisions
    sweeps = analyse_door_sweep_full_range(manifest)
    phys = [oid for oid, s in sweeps.items() if s["classification"] == "physically_obstructed"]
    buf_only = [oid for oid, s in sweeps.items() if s["classification"] == "buffer_warning_only"]
    if phys:
        add("door_sweep_clearance", "warning",
            f"Physical leaf collision on: {', '.join(phys)}.",
            physically_obstructed=phys, buffer_only=buf_only)
    elif buf_only:
        add("door_sweep_clearance", "warning",
            f"Conservative sweep-buffer proximity only on: {', '.join(buf_only)}.",
            physically_obstructed=[], buffer_only=buf_only)
    else:
        add("door_sweep_clearance", "passed", "All doors clear throughout full opening range.",
            physically_obstructed=[], buffer_only=[])

    # 8. Curtained/occluded window hints (never auto-cut)
    hints = (opening_diagnostics or {}).get("curtained_window_hints") or []
    if hints:
        add("occluded_window_review", "manual_review_required",
            f"{len(hints)} curtained/occluded window hint(s) awaiting manual review.",
            walls=[h["wall_id"] for h in hints])
    else:
        add("occluded_window_review", "passed", "No pending curtained-window review hints.", count=0)

    # 9. Boundary uncertainty (from optional opening_diagnostics.boundary_diagnostics)
    bd = (opening_diagnostics or {}).get("boundary_diagnostics")
    if not isinstance(bd, dict):
        add("boundary_uncertainty", "unverified", "No boundary diagnostics loaded.")
    else:
        cells = bd.get("cells") or []
        borderline = [c for c in cells if str(c.get("status", "")).startswith("borderline_")]
        add("boundary_uncertainty", "warning" if borderline else "passed",
            f"{len(borderline)} borderline cell(s) promoted by evidence." if borderline else "All accepted cells exceeded core occupancy threshold.",
            borderline_count=len(borderline), total_cells=len(cells))

    # 10. Export integrity (when quality_report supplied)
    if quality_report is None:
        add("export_integrity", "unverified", "No quality report / GLB export check supplied.")
    else:
        crit = quality_report.get("critical_errors") or []
        if crit:
            add("export_integrity", "failed", f"{len(crit)} critical validation/export error(s).",
                critical_codes=[c["code"] for c in crit])
        else:
            add("export_integrity", "passed", "Zero critical validation/export errors.",
                warning_count=len(quality_report.get("warnings") or []))

    statuses = [g["status"] for g in gates]
    if "failed" in statuses:
        overall = "failed"
    elif "manual_review_required" in statuses:
        overall = "manual_review_required"
    elif "warning" in statuses:
        overall = "warning"
    elif "unverified" in statuses:
        overall = "unverified"
    else:
        overall = "passed"

    return {"overall_status": overall, "gate_count": len(gates), "gates": gates}
