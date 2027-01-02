"""Evidence-based Tesla T4 GPU memory, compute & disk planning (Engine V3.0 Alpha 2).

Calibrated strictly to the 4 real authorized Tesla T4 receipts recorded in this repo:
- room_01:           VGGT 78.61 s (9.750 / 13.955 GiB), DINO 34.78 s, SAM 10.75 s
- room_02:           VGGT 66.23 s (9.811 / 14.025 GiB), DINO 29.54 s, SAM 11.04 s
- friend_bedroom_01: VGGT 82.37 s (9.750 / 13.955 GiB), DINO 36.66 s, SAM 16.24 s
- friend_bedroom_02: VGGT 82.75 s (9.750 / 13.955 GiB), DINO 35.45 s, SAM 14.01 s

Pure CPU planning module — NEVER allocates GPU compute or touches locked recordings.
"""
from __future__ import annotations

from typing import Any

from src.window_planner import exact_max_unique_frames, exact_min_windows_for_frames

T4_USABLE_VRAM_GIB = 14.56  # typical Colab free T4 usable memory (~15.0 GiB nominal)

HISTORICAL_T4_BASELINES = {
    "source_runs": 4,
    "reference_frames_per_window": 16,
    "selection_s_range": [4.64, 89.95],
    "vggt_s_per_16f_range": [66.23, 82.75],
    "dino_s_per_16f_range": [29.54, 36.66],
    "sam_s_per_16f_range": [10.75, 16.24],
    "vggt_peak_alloc_gib_range": [9.75, 9.811],
    "vggt_peak_reserved_gib_range": [13.955, 14.025],
    "dino_peak_reserved_gib_range": [2.33, 2.396],
    "sam_peak_reserved_gib_range": [1.801, 2.639],
}

# Measured/derived sequential model residency policy: never hold VGGT + DINO + SAM concurrently!
RUNTIME_SAFEGUARDS = {
    "sequential_model_execution": True,
    "unload_before_next_stage": ["gc.collect()", "torch.cuda.empty_cache()"],
    "no_paid_fallback": True,
    "no_silent_quality_downgrade": True,
    "safeguards": {
        "gpu_memory_pressure": "Check torch.cuda.mem_get_info() before each VGGT window; abort cleanly if free < 10.5 GiB (W=16) or < 8.5 GiB (W=12).",
        "oom_exception": "Catch torch.cuda.OutOfMemoryError, flush cache, write failed window checkpoint, record explicit fallback config (do NOT silently shrink W).",
        "partial_checkpoints": "Atomic temp-copy + SHA-256 verification + os.replace() per completed stage and per window.",
        "runtime_disconnect": "Persist every window checkpoint to owner-only Drive immediately after completion so rerun skips verified windows.",
        "download_interruption": "Incremental per-window downloads with .partial staging and SHA-256 re-verification.",
        "storage_exhaustion": "Check shutil.disk_usage() before each window; require >= 2.5x single-window artifact size free.",
        "missing_artifacts": "Fail closed on missing/corrupt vggt_out.npz, masks.npz, detections.json, or keyframes_meta.json.",
    },
}


def estimate_profile_resources(
    profile_name: str,
    *,
    unique_keyframes_range: tuple[int, int],
    window_size: int,
    overlap: int,
    duration_s: float = 90.0,
) -> dict[str, Any]:
    """Compute honest range-based GPU/CPU/disk/runtime estimates for a continuous walkthrough."""
    u_lo, u_hi = unique_keyframes_range
    n_lo = exact_min_windows_for_frames(u_lo, window_size, overlap)
    n_hi = exact_min_windows_for_frames(u_hi, window_size, overlap)
    ctx_lo = n_lo * window_size
    ctx_hi = n_hi * window_size
    # Conservative repeated contextual frame range (exact when final window is full, upper bound otherwise)
    rep_lo = max(0, (n_lo - 1) * overlap)
    rep_hi = max(0, (n_hi - 1) * overlap)

    # Scale VGGT VRAM roughly sub-linearly around W=16 reference (attention + activations)
    w_ratio = window_size / 16.0
    vram_alloc_lo = round(5.2 + 4.55 * w_ratio, 2)
    vram_alloc_hi = round(5.4 + 4.65 * w_ratio, 2)
    vram_res_lo = round(6.8 + 7.15 * w_ratio, 2)
    vram_res_hi = round(7.1 + 7.25 * w_ratio, 2)
    margin_lo = round(T4_USABLE_VRAM_GIB - vram_res_hi, 2)
    margin_hi = round(T4_USABLE_VRAM_GIB - vram_res_lo, 2)

    # Time ranges (seconds)
    init_s = [45.0, 95.0]  # one-time model load/clone/verification
    sel_s = [round(58.0 * (duration_s / 20.0) * 0.45, 1), round(90.0 * (duration_s / 20.0) * 0.65, 1)]
    vggt_per_win = [66.0 * (w_ratio ** 1.15), 84.0 * (w_ratio ** 1.15)]
    vggt_total_s = [round(n_lo * vggt_per_win[0], 1), round(n_hi * vggt_per_win[1], 1)]
    # DINO & SAM run ONCE per unique frame (deduplicated across overlapping windows!)
    dino_s = [round(u_lo * (29.5 / 16.0), 1), round(u_hi * (36.7 / 16.0), 1)]
    sam_s = [round(u_lo * (10.75 / 16.0), 1), round(u_hi * (16.25 / 16.0), 1)]
    ckpt_drive_s = [round(n_lo * 8.0 + 15.0, 1), round(n_hi * 18.0 + 35.0, 1)]
    download_s = [round(n_lo * 6.0 + 20.0, 1), round(n_hi * 16.0 + 45.0, 1)]
    cpu_recon_s = [round(n_lo * 10.0 + 15.0, 1), round(n_hi * 16.0 + 30.0, 1)]
    house_export_s = [round(12.0 + n_lo * 3.0, 1), round(28.0 + n_hi * 5.0, 1)]

    gpu_total_s = [
        round(init_s[0] + sel_s[0] + vggt_total_s[0] + dino_s[0] + sam_s[0] + ckpt_drive_s[0], 1),
        round(init_s[1] + sel_s[1] + vggt_total_s[1] + dino_s[1] + sam_s[1] + ckpt_drive_s[1], 1),
    ]
    end_to_end_s = [
        round(gpu_total_s[0] + download_s[0] + cpu_recon_s[0] + house_export_s[0], 1),
        round(gpu_total_s[1] + download_s[1] + cpu_recon_s[1] + house_export_s[1], 1),
    ]

    # Disk ranges (MB): raw compressed vggt_out.npz (~85-135 MB per 16f window) + masks/kfs (~12-22 MB/16f)
    win_mb_lo = 85.0 * w_ratio
    win_mb_hi = 140.0 * w_ratio
    persist_mb = [
        round(n_lo * win_mb_lo + u_lo * 1.1, 1),
        round(n_hi * win_mb_hi + u_hi * 2.0, 1),
    ]
    temp_disk_mb = [round(persist_mb[0] * 1.6 + 650.0, 1), round(persist_mb[1] * 2.1 + 1200.0, 1)]
    cpu_ram_gb = [round(3.0 + 0.14 * window_size, 2), round(4.5 + 0.22 * window_size, 2)]

    return {
        "profile": profile_name,
        "duration_s_assumption": duration_s,
        "unique_keyframes_range": [u_lo, u_hi],
        "window_size": window_size,
        "overlap_frames": overlap,
        "stride_frames": window_size - overlap,
        "total_windows_range": [n_lo, n_hi],
        "max_unique_covered_at_bounds": [
            exact_max_unique_frames(n_lo, window_size, overlap),
            exact_max_unique_frames(n_hi, window_size, overlap),
        ],
        "contextual_frame_evals_range": [ctx_lo, ctx_hi],
        "repeated_contextual_frames_range": [rep_lo, rep_hi],
        "estimated_vram_alloc_gib_range": [vram_alloc_lo, vram_alloc_hi],
        "estimated_vram_reserved_gib_range": [vram_res_lo, vram_res_hi],
        "t4_usable_vram_gib": T4_USABLE_VRAM_GIB,
        "vram_safety_margin_gib_range": [margin_lo, margin_hi],
        "vram_risk": "low" if margin_lo >= 2.0 else ("moderate" if margin_lo >= 0.4 else "high_oom_risk"),
        "estimated_cpu_ram_gb_range": cpu_ram_gb,
        "temporary_disk_mb_range": temp_disk_mb,
        "persistent_output_mb_range": persist_mb,
        "stage_time_s_ranges": {
            "one_time_model_init": init_s,
            "frame_selection": sel_s,
            "vggt_all_windows": vggt_total_s,
            "dino_unique_frames": dino_s,
            "sam_unique_frames": sam_s,
            "checkpoint_and_drive_persistence": ckpt_drive_s,
            "download_overhead": download_s,
            "cpu_reconstruction": cpu_recon_s,
            "house_export": house_export_s,
        },
        "estimated_gpu_time_s_range": gpu_total_s,
        "estimated_gpu_time_min_range": [round(gpu_total_s[0] / 60.0, 1), round(gpu_total_s[1] / 60.0, 1)],
        "estimated_total_end_to_end_s_range": end_to_end_s,
        "estimated_total_end_to_end_min_range": [round(end_to_end_s[0] / 60.0, 1), round(end_to_end_s[1] / 60.0, 1)],
        "sequential_models_required": True,
        "notes": (
            "Estimates only — NOT measured on friend_full_house_01.mp4. "
            "DINO & SAM are deduplicated per unique frame; VGGT executes independently per window."
        ),
    }


def generate_three_t4_profiles(duration_s: float = 90.0) -> dict[str, Any]:
    """Return Conservative, Balanced, and High-Detail Tesla T4 planning profiles."""
    return {
        "schema_version": "w2w_gpu_planning_v3_alpha2",
        "hardware_target": "Tesla T4 (Colab Free Tier, ~14.56 GiB usable VRAM)",
        "historical_t4_baselines": HISTORICAL_T4_BASELINES,
        "runtime_safeguards": RUNTIME_SAFEGUARDS,
        "profiles": {
            "conservative": estimate_profile_resources(
                "conservative", unique_keyframes_range=(52, 68), window_size=12, overlap=4, duration_s=duration_s,
            ),
            "balanced": estimate_profile_resources(
                "balanced", unique_keyframes_range=(64, 96), window_size=16, overlap=5, duration_s=duration_s,
            ),
            "high_detail": estimate_profile_resources(
                "high_detail", unique_keyframes_range=(96, 128), window_size=16, overlap=6, duration_s=duration_s,
            ),
        },
        "v3_alpha1_correction_note": (
            "V3.0 Alpha 1 erroneously reported 64-96 unique keyframes fitting inside 6-8 windows of W=16, O=5. "
            "Exact coverage W + (N-1)*(W-O) yields 6->71, 7->82, 8->93, 9->104, so 96 unique frames require >= 9 windows."
        ),
    }
