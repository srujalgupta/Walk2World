"""GPU worker for the Colab notebook. Imports model libraries only inside their stage."""
import inspect
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import trimesh

from src.artifact_io import atomic_json, file_digest
from src.scene_reconstructor import normalize_label

PROMPT_GROUPS = [
    ("floor. wall. ceiling. doorway. window. curtain. blinds. mirror.", 0.28, 0.24),
    ("counter. refrigerator. stove. induction stove. sink. microwave. range hood. water purifier. cabinet. wardrobe. open shelf.", 0.30, 0.25),
    ("bed. pillow. nightstand. sofa. armchair. dining chair. office chair. desk. table. laptop. tv. plant. fan. air conditioner.", 0.32, 0.26),
]

MODELS = {"vggt":"facebook/VGGT-1B-Commercial","dino":"IDEA-Research/grounding-dino-tiny",
          "sam":"facebook/sam2.1-hiera-small"}


def geometry(output, frames, weights, revision, allow_downloads=False, preprocess_mode="pad", *, local_model=None, session=None):
    import torch
    from huggingface_hub import snapshot_download
    from vggt.models.vggt import VGGT
    from vggt.utils.load_fn import load_and_preprocess_images
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri

    # Force Turing T4-compatible SDPA attention (flash-attn is Ampere+ only)
    torch.backends.cuda.enable_flash_sdp(False)
    torch.backends.cuda.enable_math_sdp(True)
    torch.backends.cuda.enable_mem_efficient_sdp(True)
    cache = Path(weights)/"vggt_snapshots"
    local = Path(local_model or snapshot_download(repo_id=MODELS["vggt"], revision=revision,
                                   cache_dir=str(cache), local_files_only=not allow_downloads))
    device = "cuda"
    if session is None:
        session = {}
    if "model" not in session:
        session["model"] = VGGT.from_pretrained(str(local)).to(device).eval()
    vggt_model = session["model"]
    images = load_and_preprocess_images([str(p) for p in frames], mode=preprocess_mode).to(device)
    with torch.no_grad(), torch.amp.autocast("cuda", dtype=torch.float16):
        predictions = vggt_model(images)

    print("VGGT prediction keys:", list(predictions.keys()))

    def to_np(t):
        arr = t.detach().float().cpu().numpy()
        return arr[0] if arr.ndim >= 4 and arr.shape[0] == 1 else arr

    world_points = to_np(predictions["world_points"])       # [S, H, W, 3]
    world_conf = to_np(predictions["world_points_conf"])    # [S, H, W]
    if "extrinsic" in predictions:
        extrinsic_t = predictions["extrinsic"]
        intrinsic_t = predictions.get("intrinsic", predictions.get("intrinsics"))
    else:
        extrinsic_t, intrinsic_t = pose_encoding_to_extri_intri(predictions["pose_enc"], images.shape[-2:])
    extrinsic = to_np(extrinsic_t)                          # [S, 3, 4]
    intrinsic = to_np(intrinsic_t)                          # [S, 3, 3]
    imgs_np = to_np(predictions["images"]) if "images" in predictions else to_np(images)
    # imgs_np is [S, 3, H, W] -> [S, H, W, 3] uint8
    if imgs_np.ndim == 4 and imgs_np.shape[1] == 3:
        imgs_np = np.transpose(imgs_np, (0, 2, 3, 1))
    if float(np.min(imgs_np)) < -0.05:
        imgs_np = 0.5 * imgs_np + 0.5
    scale = 255.0 if float(np.max(imgs_np)) <= 1.05 else 1.0
    colors_u8 = np.clip(imgs_np * scale, 0, 255).astype(np.uint8)
    if colors_u8.shape[:3] != world_points.shape[:3]:
        import cv2 as _cv2
        th, tw = world_points.shape[1], world_points.shape[2]
        colors_u8 = np.stack([_cv2.resize(c, (tw, th)) for c in colors_u8], axis=0)

    conf_thresh = max(1.0, float(np.percentile(world_conf, 25)))
    mask = world_conf >= conf_thresh
    pts = world_points[mask]
    cols = colors_u8[mask]

    # Subsample for fast export/visualization while saving full downsampled data
    max_pts = 200_000
    if len(pts) > max_pts:
        step = (len(pts) + max_pts - 1) // max_pts
        pts_vis, cols_vis = pts[::step], cols[::step]
    else:
        pts_vis, cols_vis = pts, cols

    ply_path = output / "pointcloud.ply"
    trimesh.points.PointCloud(pts_vis, colors=cols_vis).export(ply_path)

    npz_path = output / "vggt_out.npz"
    np.savez_compressed(
        npz_path,
        world_points=world_points.astype(np.float32),
        world_conf=world_conf.astype(np.float32),
        extrinsic=extrinsic.astype(np.float32),
        intrinsic=intrinsic.astype(np.float32),
        preprocess_mode=np.array(preprocess_mode),
    )
    return {"weights": {p.name:file_digest(p) for p in local.iterdir()
                        if p.suffix in {".json",".bin",".safetensors"}}}


def _box_iou_xyxy(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / max(1e-6, area_a + area_b - inter)

def detect(output, frames, revision, allow_downloads=False, *, local_model=None, session=None):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    kwargs = dict(revision=revision,cache_dir="/content/hf_cache",local_files_only=not allow_downloads)
    device = "cuda"
    if session is None:
        session = {}
    if "processor" not in session:
        session["processor"] = AutoProcessor.from_pretrained(local_model or MODELS["dino"],**kwargs)
    if "model" not in session:
        session["model"] = AutoModelForZeroShotObjectDetection.from_pretrained(local_model or MODELS["dino"],**kwargs).to(device).eval()
    dino_processor, dino_model = session["processor"], session["model"]
    pp_params = inspect.signature(dino_processor.post_process_grounded_object_detection).parameters
    box_kw = "threshold" if "threshold" in pp_params else "box_threshold"
    all_detections, audit = {}, []
    for frame_path in frames:
        with Image.open(frame_path) as source_image:
            pil_img = source_image.convert("RGB")
        raw_cands = []
        for prompt_text, b_thr, t_thr in PROMPT_GROUPS:
            d_inputs = dino_processor(images=pil_img, text=prompt_text, return_tensors="pt").to(device)
            with torch.no_grad():
                d_out = dino_model(**d_inputs)
            res = dino_processor.post_process_grounded_object_detection(
                d_out,
                d_inputs.input_ids,
                **{box_kw: b_thr, "text_threshold": t_thr, "target_sizes": [pil_img.size[::-1]]},
            )[0]
            g_boxes = res["boxes"].cpu().tolist()
            g_scores = [round(float(s), 3) for s in res["scores"].cpu().tolist()]
            g_labels = res["text_labels"] if "text_labels" in res else res["labels"]
            for bx, sc, lb in zip(g_boxes, g_scores, g_labels):
                canon = normalize_label(str(lb))
                raw_cands.append((sc, canon, str(lb), bx))

        # Per-canonical-class 2D NMS + nested-window & mirror-reflection suppression before SAM 2.1
        def _containment(a, b):
            ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
            iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
            area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
            return (ix * iy) / area_a

        mirror_boxes = [bx for _, cn, _, bx in raw_cands if cn == "mirror"]
        raw_cands.sort(key=lambda x: x[0], reverse=True)
        kept_cands = []
        for raw_id, (sc, canon, lb, bx) in enumerate(raw_cands):
            decision = dict(frame=frame_path.name, raw_id=raw_id, category=canon, label=lb, score=sc, box_xyxy=bx)
            audit.append(decision)
            if canon in {"door", "window"} and any(_containment(bx, mb) >= 0.55 for mb in mirror_boxes):
                decision["reason"] = "mirror"
                continue
            if canon == "window" and any(
                k_canon == "window" and (_box_iou_xyxy(bx, k_bx) >= 0.55 or _containment(bx, k_bx) >= 0.65)
                for _, k_canon, _, k_bx in kept_cands
            ):
                decision["reason"] = "nested_window"
                continue
            if any(k_canon == canon and _box_iou_xyxy(bx, k_bx) >= 0.65 for _, k_canon, _, k_bx in kept_cands):
                decision["reason"] = "class_nms"
                continue
            decision["detection_index"] = len(kept_cands)
            kept_cands.append((sc, canon, lb, bx))

        boxes = [c[3] for c in kept_cands]
        scores = [c[0] for c in kept_cands]
        labels = [c[2] for c in kept_cands]
        all_detections[frame_path.name] = [
            {"label":label, "score":score, "box_xyxy":[round(v,1) for v in box]}
            for box,label,score in zip(boxes,labels,scores)]
    atomic_json(output/"detections.json",all_detections)
    atomic_json(output/"pre_sam_decisions.json",audit)
    return {"raw_candidates":len(audit),"selected":sum(map(len,all_detections.values()))}


def segment(output, frames, detections_path, revision, allow_downloads=False, *, local_model=None, session=None):
    import torch
    from transformers import Sam2Model, Sam2Processor
    kwargs = dict(revision=revision,cache_dir="/content/hf_cache",local_files_only=not allow_downloads)
    device = "cuda"
    if session is None:
        session = {}
    if "processor" not in session:
        session["processor"] = Sam2Processor.from_pretrained(local_model or MODELS["sam"],**kwargs)
    if "model" not in session:
        session["model"] = Sam2Model.from_pretrained(local_model or MODELS["sam"],**kwargs).to(device).eval()
    sam_processor, sam_model = session["processor"], session["model"]
    all_detections = json.loads(detections_path.read_text(encoding="utf-8"))
    all_masks = {}
    rng = np.random.default_rng(7)
    preview_dir = output/"masks_preview"
    preview_dir.mkdir(exist_ok=True)
    for frame_path in frames:
        with Image.open(frame_path) as source_image:
            pil_img = source_image.convert("RGB")
        items = all_detections[frame_path.name]
        boxes = [it["box_xyxy"] for it in items]
        labels = [it["label"] for it in items]
        scores = [it["score"] for it in items]
        vis_bgr = cv2.imread(str(frame_path))

        all_masks[frame_path.stem] = np.empty((0, pil_img.height, pil_img.width), dtype=bool)
        if boxes:
            s_inputs = sam_processor(images=pil_img, input_boxes=[boxes], return_tensors="pt").to(device)
            with torch.no_grad():
                s_out = sam_model(**s_inputs)
            masks_t = sam_processor.post_process_masks(s_out.pred_masks.cpu(), s_inputs["original_sizes"])[0]
            # Pick highest-IoU mask per box when iou_scores is available
            if hasattr(s_out, "iou_scores") and s_out.iou_scores is not None:
                best_idx = s_out.iou_scores[0].argmax(dim=-1).cpu().numpy()
                best_masks = np.stack([masks_t[i, int(best_idx[i])].numpy() > 0 for i in range(len(boxes))], axis=0)
            else:
                best_masks = (masks_t[:, 0].numpy() > 0)
            all_masks[frame_path.stem] = best_masks

            overlay = vis_bgr.copy()
            for idx, (box, label, score) in enumerate(zip(boxes, labels, scores)):
                x1, y1, x2, y2 = [int(round(v)) for v in box]
                col = rng.integers(50, 245, size=3).tolist()
                m = best_masks[idx]
                overlay[m] = (0.55 * overlay[m] + 0.45 * np.array(col)).astype(np.uint8)
                cv2.rectangle(overlay, (x1, y1), (x2, y2), col, 2)
                cv2.putText(overlay, f"{label} {score:.2f}", (x1, max(16, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 2)
            vis_bgr = overlay
        cv2.imwrite(str(preview_dir/f"{frame_path.stem}_masked.jpg"),vis_bgr)
    np.savez_compressed(output/"masks.npz", **all_masks)
    return {"frames_with_masks":len(all_masks)}
