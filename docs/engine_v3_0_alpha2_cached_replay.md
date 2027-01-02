# Walk2World Engine V3.0 Alpha 2 — Real Cached Inference Replay

**Module**: `src/real_inference_adapter.py`  
**Important provenance distinction**: Splitting ONE existing VGGT cache into overlapping subsets is labeled **`cached_single_cache_subset_replay`** (or **`synthetic_transform_of_cached_predictions`** when perturbed). It validates schema, SHA-256 verification, camera/depth derivation, alignment, and pose-graph wiring — it does **NOT** prove independent VGGT windows align on real video!

## 1. Authorized 4-Room Cache Replay Results (`cached_inference_replay_report.json`)

| Room Cache | Frames | Detections | Shared Corresp. | Exact Replay RMSE (m) | Synthetic `1.35×` Scale Recovery | Synthetic RMSE (m) | Derived Depth Median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `room_01` | `16` | `180` | `144` | `0.0000` | `1.3531×` | `0.0164` | `0.3448` |
| `room_02` | `16` | `234` | `144` | `0.0000` | `1.3462×` | `0.0165` | `0.4126` |
| `friend_bedroom_01` | `16` | `248` | `144` | `0.0000` | `1.3513×` | `0.0164` | `0.7395` |
| `friend_bedroom_02` | `16` | `233` | `144` | `0.0000` | `1.3504×` | `0.0165` | `0.6589` |

Note: `vggt_out.npz` does NOT store a standalone `depth` key; `derive_camera_depth_map()` computes camera-frame Z depth from `world_points` and `extrinsic`.
