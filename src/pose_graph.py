"""Global Sim(3) pose graph optimizer & loop-closure verification (Engine V3.0 Alpha).

Uses only NumPy + SciPy (`scipy.optimize.least_squares` with robust loss) — zero
external SLAM binary dependencies.

Conventions:
- Each node ``i`` stores a Sim(3) transform ``T_i = (s_i, R_i, t_i)`` mapping
  local window ``i`` coordinates into the **global** frame:
      ``p_global = s_i * (R_i @ p_local) + t_i``.
- Each edge ``(a -> b)`` stores the relative Sim(3) transform ``T_ab = (s_ab, R_ab, t_ab)``
  mapping local coordinates of window ``a`` into local coordinates of window ``b``:
      ``p_b = s_ab * (R_ab @ p_a) + t_ab``.
  Equivalently, ``T_b^{-1} * T_a ≈ T_ab``.
- Connected components are tracked explicitly. Unanchored/disconnected components
  are NEVER claimed globally aligned!
- Loop-closure proposals undergo independent geometric & structural consistency
  verification before entering optimization (rejects visually similar rooms and
  inconsistent false loops).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def compose_sim3(t_a: dict[str, Any], t_b: dict[str, Any]) -> dict[str, Any]:
    """Compose ``T_a ∘ T_b`` (apply ``T_b`` first, then ``T_a``)."""
    sa = float(t_a["scale"])
    Ra = np.asarray(t_a["rotation_3x3"], dtype=np.float64)
    ta = np.asarray(t_a["translation_xyz"], dtype=np.float64)
    sb = float(t_b["scale"])
    Rb = np.asarray(t_b["rotation_3x3"], dtype=np.float64)
    tb = np.asarray(t_b["translation_xyz"], dtype=np.float64)
    s = sa * sb
    R = Ra @ Rb
    t = sa * (Ra @ tb) + ta
    return {
        "scale": float(s),
        "rotation_3x3": R.tolist(),
        "translation_xyz": t.tolist(),
    }


def invert_sim3(t_m: dict[str, Any]) -> dict[str, Any]:
    """Invert Sim(3) transform ``(s, R, t)``."""
    s = float(t_m["scale"])
    R = np.asarray(t_m["rotation_3x3"], dtype=np.float64)
    t = np.asarray(t_m["translation_xyz"], dtype=np.float64)
    si = 1.0 / max(1e-9, s)
    Ri = R.T
    ti = -si * (Ri @ t)
    return {
        "scale": float(si),
        "rotation_3x3": Ri.tolist(),
        "translation_xyz": ti.tolist(),
    }


def identity_sim3() -> dict[str, Any]:
    return {
        "scale": 1.0,
        "rotation_3x3": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        "translation_xyz": [0.0, 0.0, 0.0],
    }


def sim3_error(t_pred: dict[str, Any], t_meas: dict[str, Any]) -> dict[str, float]:
    """Compute translation (m), rotation (deg), and log-scale errors between two Sim(3)."""
    sp = float(t_pred["scale"])
    Rp = np.asarray(t_pred["rotation_3x3"], dtype=np.float64)
    tp = np.asarray(t_pred["translation_xyz"], dtype=np.float64)
    sm = float(t_meas["scale"])
    Rm = np.asarray(t_meas["rotation_3x3"], dtype=np.float64)
    tm = np.asarray(t_meas["translation_xyz"], dtype=np.float64)
    R_err = Rm.T @ Rp
    rot_vec = Rotation.from_matrix(R_err).as_rotvec()
    rot_deg = float(np.degrees(np.linalg.norm(rot_vec)))
    trans_m = float(np.linalg.norm(tp - tm))
    log_scale = float(abs(math.log(max(1e-9, sp) / max(1e-9, sm))))
    return {
        "translation_err_m": trans_m,
        "rotation_err_deg": rot_deg,
        "log_scale_err": log_scale,
        "scale_ratio_err": float(abs(sp / max(1e-9, sm) - 1.0)),
    }


def verify_loop_closure_proposal(
    current_poses: dict[str, dict[str, Any]],
    from_node: str,
    to_node: str,
    measured_rel_ab: dict[str, Any],
    *,
    inlier_count: int = 0,
    inlier_ratio: float = 0.0,
    rmse_m: float = 0.0,
    appearance_similarity: float | None = None,
    layout_similarity: float | None = None,
    max_implied_trans_jump_m: float = 2.5,
    max_implied_rot_jump_deg: float = 35.0,
    max_implied_scale_ratio: float = 1.45,
    min_inliers: int = 5,
    min_inlier_ratio: float = 0.50,
    max_rmse_m: float = 0.22,
    min_layout_similarity: float = 0.55,
    similar_room_ambiguity_margin: float = 0.08,
    second_best_similarity: float | None = None,
) -> dict[str, Any]:
    """Independently verify a loop-closure hypothesis before accepting into the pose graph.

    Explicitly rejects:
    - Weak correspondence support (low inlier count/ratio, high RMSE)
    - Physically implausible pose jumps relative to current odometry estimate
    - Ambiguous visually similar rooms (e.g., two identical bedrooms/corridors)
    - Improper reflections
    """
    if from_node not in current_poses or to_node not in current_poses:
        return {"accepted": False, "rejection_reason": "unknown_node", "confidence": 0.0}
    if from_node == to_node:
        return {"accepted": False, "rejection_reason": "self_loop", "confidence": 0.0}

    R_m = np.asarray(measured_rel_ab["rotation_3x3"], dtype=np.float64)
    det = float(np.linalg.det(R_m))
    if abs(det - 1.0) > 1e-3:
        return {"accepted": False, "rejection_reason": "improper_rotation_or_reflection", "det_r": round(det, 6), "confidence": 0.0}
    s_m = float(measured_rel_ab["scale"])
    if not (0.25 <= s_m <= 4.0) or not math.isfinite(s_m):
        return {"accepted": False, "rejection_reason": "scale_out_of_bounds", "confidence": 0.0}

    if inlier_count < min_inliers:
        return {"accepted": False, "rejection_reason": "insufficient_inliers", "confidence": 0.0}
    if inlier_ratio < min_inlier_ratio:
        return {"accepted": False, "rejection_reason": "low_inlier_ratio", "confidence": 0.0}
    if rmse_m > max_rmse_m:
        return {"accepted": False, "rejection_reason": "high_alignment_rmse", "confidence": 0.0}

    # Check perceptual aliasing (two similar-looking rooms)
    if appearance_similarity is not None and second_best_similarity is not None:
        if (appearance_similarity - second_best_similarity) < similar_room_ambiguity_margin:
            return {
                "accepted": False,
                "rejection_reason": "ambiguous_similar_room_aliasing",
                "similarity_margin": round(float(appearance_similarity - second_best_similarity), 4),
                "confidence": 0.0,
            }
    if layout_similarity is not None and layout_similarity < min_layout_similarity:
        return {
            "accepted": False,
            "rejection_reason": "incompatible_room_layout_geometry",
            "layout_similarity": round(float(layout_similarity), 4),
            "confidence": 0.0,
        }

    # Geometric consistency against current global trajectory estimate:
    # Predicted T_ab_pred = inv(T_b) ∘ T_a
    t_pred = compose_sim3(invert_sim3(current_poses[to_node]), current_poses[from_node])
    err = sim3_error(t_pred, measured_rel_ab)
    scale_ratio = max(float(t_pred["scale"]) / max(1e-9, s_m), s_m / max(1e-9, float(t_pred["scale"])))

    if err["translation_err_m"] > max_implied_trans_jump_m:
        return {
            "accepted": False,
            "rejection_reason": "inconsistent_translation_jump",
            "disagreement": {k: round(v, 5) for k, v in err.items()},
            "confidence": 0.0,
        }
    if err["rotation_err_deg"] > max_implied_rot_jump_deg:
        return {
            "accepted": False,
            "rejection_reason": "inconsistent_rotation_jump",
            "disagreement": {k: round(v, 5) for k, v in err.items()},
            "confidence": 0.0,
        }
    if scale_ratio > max_implied_scale_ratio:
        return {
            "accepted": False,
            "rejection_reason": "inconsistent_scale_jump",
            "disagreement": {k: round(v, 5) for k, v in err.items()},
            "confidence": 0.0,
        }

    conf = max(
        0.0,
        min(
            1.0,
            0.35 * min(1.0, inlier_ratio)
            + 0.30 * max(0.0, 1.0 - rmse_m / max(1e-3, max_rmse_m))
            + 0.20 * max(0.0, 1.0 - err["translation_err_m"] / max(1e-3, max_implied_trans_jump_m))
            + 0.15 * max(0.0, 1.0 - err["rotation_err_deg"] / max(1e-3, max_implied_rot_jump_deg)),
        ),
    )
    return {
        "accepted": True,
        "rejection_reason": None,
        "confidence": round(conf, 4),
        "disagreement": {k: round(v, 5) for k, v in err.items()},
    }


@dataclass
class PoseGraphEdge:
    edge_id: str
    from_node: str
    to_node: str
    edge_type: str  # sequential | shared_frame | revisit_loop | scale | structural
    rel_ab: dict[str, Any]
    weight_trans: float = 1.0
    weight_rot: float = 1.0
    weight_scale: float = 1.0
    confidence: float = 1.0
    accepted: bool = True
    rejection_reason: str | None = None


@dataclass
class Sim3PoseGraph:
    """Robust Sim(3) pose graph across overlapping reconstruction windows."""
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: list[PoseGraphEdge] = field(default_factory=list)
    rejected_edges: list[PoseGraphEdge] = field(default_factory=list)
    anchor_node: str | None = None

    def add_node(self, node_id: str, init_pose: dict[str, Any] | None = None, *, is_anchor: bool = False) -> None:
        self.nodes[node_id] = dict(init_pose) if init_pose is not None else identity_sim3()
        if is_anchor or self.anchor_node is None:
            self.anchor_node = node_id

    def add_edge(
        self,
        from_node: str,
        to_node: str,
        rel_ab: dict[str, Any],
        *,
        edge_type: str = "sequential",
        weight_trans: float = 1.0,
        weight_rot: float = 1.0,
        weight_scale: float = 1.0,
        confidence: float = 1.0,
        edge_id: str | None = None,
    ) -> PoseGraphEdge:
        eid = edge_id or f"{edge_type}_{from_node}_{to_node}_{len(self.edges)}"
        edge = PoseGraphEdge(
            edge_id=eid,
            from_node=from_node,
            to_node=to_node,
            edge_type=edge_type,
            rel_ab=rel_ab,
            weight_trans=max(1e-4, float(weight_trans)),
            weight_rot=max(1e-4, float(weight_rot)),
            weight_scale=max(1e-4, float(weight_scale)),
            confidence=max(0.0, min(1.0, float(confidence))),
        )
        self.edges.append(edge)
        return edge

    def connected_components(self) -> list[dict[str, Any]]:
        parent = {nid: nid for nid in sorted(self.nodes)}

        def _find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for e in self.edges:
            if not e.accepted:
                continue
            if e.from_node in parent and e.to_node in parent:
                pa, pb = _find(e.from_node), _find(e.to_node)
                if pa != pb:
                    parent[pb] = pa
        groups: dict[str, list[str]] = {}
        for nid in sorted(parent):
            groups.setdefault(_find(nid), []).append(nid)
        ordered = sorted(groups.values(), key=lambda g: (self.anchor_node not in g, -len(g), g[0]))
        return [
            {
                "component_id": f"comp_{i}",
                "node_ids": g,
                "anchored": (self.anchor_node in g),
            }
            for i, g in enumerate(ordered)
        ]

    def initialize_from_odometry(self) -> None:
        """Propagate initial poses along accepted edges via BFS from the anchor node."""
        if not self.nodes:
            return
        if self.anchor_node is None or self.anchor_node not in self.nodes:
            self.anchor_node = sorted(self.nodes)[0]
        adj: dict[str, list[tuple[str, dict[str, Any]]]] = {nid: [] for nid in self.nodes}
        for e in self.edges:
            if not e.accepted:
                continue
            # T_b = T_a ∘ inv(T_ab) because T_b^{-1} T_a = T_ab
            adj[e.from_node].append((e.to_node, invert_sim3(e.rel_ab)))
            # T_a = T_b ∘ T_ab
            adj[e.to_node].append((e.from_node, e.rel_ab))
        visited = {self.anchor_node}
        queue = [self.anchor_node]
        while queue:
            cur = queue.pop(0)
            for nxt, step in adj[cur]:
                if nxt in visited:
                    continue
                self.nodes[nxt] = compose_sim3(self.nodes[cur], step)
                visited.add(nxt)
                queue.append(nxt)

    def evaluate_residuals(self, poses: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
        """Measure per-edge and aggregate residuals (translation, rotation, scale)."""
        p = poses or self.nodes
        rows: list[dict[str, Any]] = []
        loop_rows: list[dict[str, Any]] = []
        for e in self.edges:
            if not e.accepted or e.from_node not in p or e.to_node not in p:
                continue
            pred = compose_sim3(invert_sim3(p[e.to_node]), p[e.from_node])
            err = sim3_error(pred, e.rel_ab)
            rec = {"edge_id": e.edge_id, "edge_type": e.edge_type, "from": e.from_node, "to": e.to_node, **{k: round(v, 6) for k, v in err.items()}}
            rows.append(rec)
            if e.edge_type == "revisit_loop":
                loop_rows.append(rec)
        if not rows:
            return {
                "edge_count": 0,
                "trans_rmse_m": 0.0,
                "rot_rmse_deg": 0.0,
                "scale_rmse": 0.0,
                "max_trans_err_m": 0.0,
                "loop_closure_count": 0,
                "loop_closure_trans_rmse_m": 0.0,
                "per_edge": [],
            }
        t_errs = np.array([r["translation_err_m"] for r in rows], dtype=np.float64)
        r_errs = np.array([r["rotation_err_deg"] for r in rows], dtype=np.float64)
        s_errs = np.array([r["log_scale_err"] for r in rows], dtype=np.float64)
        lt = np.array([r["translation_err_m"] for r in loop_rows], dtype=np.float64) if loop_rows else np.zeros(1)
        return {
            "edge_count": len(rows),
            "trans_rmse_m": round(float(np.sqrt(np.mean(t_errs ** 2))), 6),
            "rot_rmse_deg": round(float(np.sqrt(np.mean(r_errs ** 2))), 6),
            "scale_rmse": round(float(np.sqrt(np.mean(s_errs ** 2))), 6),
            "max_trans_err_m": round(float(np.max(t_errs)), 6),
            "max_rot_err_deg": round(float(np.max(r_errs)), 6),
            "loop_closure_count": len(loop_rows),
            "loop_closure_trans_rmse_m": round(float(np.sqrt(np.mean(lt ** 2))), 6) if loop_rows else 0.0,
            "per_edge": rows,
        }

    def optimize(
        self,
        *,
        loss: str = "soft_l1",
        f_scale: float = 0.2,
        max_nfev: int = 200,
    ) -> dict[str, Any]:
        """Optimize all nodes in the anchored connected component using robust Sim(3) least squares."""
        comps = self.connected_components()
        if not comps:
            return {"status": "empty_graph", "global_alignment_complete": False, "components": []}
        anchored_comp = next((c for c in comps if c["anchored"]), comps[0])
        anchored_nodes = set(anchored_comp["node_ids"])
        disconnected_nodes = sorted(set(self.nodes) - anchored_nodes)

        before = self.evaluate_residuals(self.nodes)
        free_nodes = [nid for nid in sorted(anchored_nodes) if nid != self.anchor_node]
        active_edges = [e for e in self.edges if e.accepted and e.from_node in anchored_nodes and e.to_node in anchored_nodes]

        if not free_nodes or not active_edges:
            return {
                "status": "no_free_nodes_or_edges",
                "global_alignment_complete": len(disconnected_nodes) == 0,
                "anchor_node": self.anchor_node,
                "components": comps,
                "disconnected_nodes": disconnected_nodes,
                "before": before,
                "after": before,
                "rejected_edge_count": len(self.rejected_edges),
            }

        idx_map = {nid: i for i, nid in enumerate(free_nodes)}
        anchor_pose = self.nodes[self.anchor_node]

        # Parameterize each free node as [tx, ty, tz, rx, ry, rz, log_s]
        x0 = np.zeros(7 * len(free_nodes), dtype=np.float64)
        for nid, i in idx_map.items():
            p = self.nodes[nid]
            t = np.asarray(p["translation_xyz"], dtype=np.float64)
            rv = Rotation.from_matrix(np.asarray(p["rotation_3x3"], dtype=np.float64)).as_rotvec()
            ls = math.log(max(1e-6, float(p["scale"])))
            x0[7 * i : 7 * i + 7] = [t[0], t[1], t[2], rv[0], rv[1], rv[2], ls]

        def _unpack(vec: np.ndarray) -> dict[str, dict[str, Any]]:
            out = {self.anchor_node: anchor_pose}
            for nid, i in idx_map.items():
                seg = vec[7 * i : 7 * i + 7]
                R = Rotation.from_rotvec(seg[3:6]).as_matrix()
                s = float(math.exp(max(-2.5, min(2.5, float(seg[6])))))
                out[nid] = {"scale": s, "rotation_3x3": R, "translation_xyz": seg[0:3]}
            return out

        def _residuals(vec: np.ndarray) -> np.ndarray:
            poses = _unpack(vec)
            res = np.empty(7 * len(active_edges), dtype=np.float64)
            for ei, e in enumerate(active_edges):
                pa = poses[e.from_node]
                pb = poses[e.to_node]
                sa, Ra, ta = float(pa["scale"]), np.asarray(pa["rotation_3x3"], dtype=np.float64), np.asarray(pa["translation_xyz"], dtype=np.float64)
                sb, Rb, tb = float(pb["scale"]), np.asarray(pb["rotation_3x3"], dtype=np.float64), np.asarray(pb["translation_xyz"], dtype=np.float64)
                # T_pred = inv(T_b) ∘ T_a
                s_pred = sa / max(1e-9, sb)
                R_pred = Rb.T @ Ra
                t_pred = (Rb.T @ (ta - tb)) / max(1e-9, sb)

                sm = float(e.rel_ab["scale"])
                Rm = np.asarray(e.rel_ab["rotation_3x3"], dtype=np.float64)
                tm = np.asarray(e.rel_ab["translation_xyz"], dtype=np.float64)

                dt = (t_pred - tm) * e.weight_trans * e.confidence
                dr = Rotation.from_matrix(Rm.T @ R_pred).as_rotvec() * e.weight_rot * e.confidence
                ds = math.log(max(1e-9, s_pred) / max(1e-9, sm)) * e.weight_scale * e.confidence
                res[7 * ei : 7 * ei + 3] = dt
                res[7 * ei + 3 : 7 * ei + 6] = dr
                res[7 * ei + 6] = ds
            return res

        sol = least_squares(_residuals, x0, loss=loss, f_scale=f_scale, max_nfev=max_nfev)
        opt_poses = _unpack(sol.x)
        for nid in free_nodes:
            op = opt_poses[nid]
            self.nodes[nid] = {
                "scale": round(float(op["scale"]), 6),
                "rotation_3x3": [[round(float(v), 6) for v in row] for row in np.asarray(op["rotation_3x3"])],
                "translation_xyz": [round(float(v), 6) for v in np.asarray(op["translation_xyz"])],
            }

        after = self.evaluate_residuals(self.nodes)
        return {
            "status": "converged" if sol.success else "stopped_non_converged",
            "solver_message": str(sol.message),
            "nfev": int(sol.nfev),
            "cost_initial": round(float(np.sum(_residuals(x0) ** 2) * 0.5), 6),
            "cost_final": round(float(sol.cost), 6),
            "global_alignment_complete": len(disconnected_nodes) == 0,
            "anchor_node": self.anchor_node,
            "components": comps,
            "disconnected_nodes": disconnected_nodes,
            "before": before,
            "after": after,
            "rejected_edge_count": len(self.rejected_edges),
            "rejected_edges": [
                {"edge_id": e.edge_id, "from": e.from_node, "to": e.to_node, "reason": e.rejection_reason}
                for e in self.rejected_edges
            ],
        }
