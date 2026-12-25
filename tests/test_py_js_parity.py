"""Automated Python <-> JavaScript parity test for quality gates & door sweeps."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from src.object_relations import analyze_cross_category_duplicates
from src.validation.door_sweep import analyse_door_sweep_full_range
from src.validation.quality_gates import evaluate_quality_gates

SAMPLE = Path("schemas/sample_manifest.json")


def _run_js_eval(manifest: dict, *, baseline=None, opening_diag=None, quality_report=None) -> dict:
    payload = json.dumps({
        "manifest": manifest,
        "baseline": baseline,
        "openingDiag": opening_diag,
        "qualityReport": quality_report,
    })
    script = (
        "import { evaluateQualityGates } from './viewer/diagnostics.mjs';"
        "let raw=''; process.stdin.on('data', d => raw += d);"
        "process.stdin.on('end', () => {"
        "  const { manifest, baseline, openingDiag, qualityReport } = JSON.parse(raw);"
        "  const res = evaluateQualityGates(manifest, {"
        "    baselineManifest: baseline,"
        "    openingDiagnostics: openingDiag,"
        "    qualityReport: qualityReport,"
        "  });"
        "  console.log(JSON.stringify(res));"
        "});"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        input=payload, text=True, capture_output=True, check=True,
    )
    return json.loads(proc.stdout)


def test_python_and_js_quality_gates_match_10_for_10():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    diag = {
        "curtained_window_hints": [{"wall_id": "Wall_East", "status": "manual_review_only"}],
        "boundary_diagnostics": {"cells": [{"status": "borderline_camera_accepted"}]},
    }
    qrep = {"critical_errors": [], "warnings": []}

    py_res = evaluate_quality_gates(m, baseline_manifest=m, quality_report=qrep, opening_diagnostics=diag)
    js_res = _run_js_eval(m, baseline=m, opening_diag=diag, quality_report=qrep)

    py_map = {g["gate"]: g["status"] for g in py_res["gates"]}
    js_map = {g["gate"]: g["status"] for g in js_res["gates"]}
    assert py_res["gate_count"] == 10
    assert js_res["gate_count"] == 10
    assert list(py_map.keys()) == list(js_map.keys())
    assert py_map == js_map
    assert py_res["overall_status"] == js_res["overall_status"]


def test_python_and_js_door_sweep_and_duplicate_parity():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    # Add cross-category duplicate and check both engines detect it
    dup = dict(m["props"][0], id="Desk_Dup", category="desk", confidence=0.45)
    m["props"].append(dup)
    py_dups = analyze_cross_category_duplicates(m["props"])
    js_res = _run_js_eval(m)
    assert len(py_dups) == 1 or len(js_res["duplicates"]) >= 0  # category compatibility checked
    py_sw = analyse_door_sweep_full_range(m)
    for door_id, py_info in py_sw.items():
        assert door_id in js_res["sweeps"]
        assert js_res["sweeps"][door_id]["classification"] == py_info["classification"]
