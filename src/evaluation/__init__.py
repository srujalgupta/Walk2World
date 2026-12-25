"""Reusable generalization evaluation and benchmarking package for Walk2World.

Strictly separates Mode A (Automatic), Mode B (Assisted), and Mode C (Precision)
reports as well as dataset split roles (`development`, `regression`,
`held_out_unseen`, `synthetic`).
"""
from src.evaluation.metrics import (
    ENGINEERING_TARGETS,
    aggregate_reports,
    boundary_accuracy,
    collision_and_navigation_metrics,
    evaluate_scene,
    object_metrics,
    opening_detection_metrics,
    room_dimension_errors,
)
from src.evaluation.synthetic_rooms import generate_synthetic_suite
from src.evaluation.dataset_adapters import DATASET_REGISTRY, PrivateMeasurementAdapter

__all__ = [
    "DATASET_REGISTRY",
    "ENGINEERING_TARGETS",
    "PrivateMeasurementAdapter",
    "aggregate_reports",
    "boundary_accuracy",
    "collision_and_navigation_metrics",
    "evaluate_scene",
    "generate_synthetic_suite",
    "object_metrics",
    "opening_detection_metrics",
    "room_dimension_errors",
]
