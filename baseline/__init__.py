"""
DDI Core Baseline Manager

Manages the lifecycle of drawing baselines: initialize, rotate, diff, archive.
"""

from ddi_core.baseline.manager import (
    init_baseline,
    rotate_baseline,
    find_current_baseline,
    on_ingestion_complete,
    on_design_complete,
    show_status,
    show_history,
)

__all__ = [
    "init_baseline",
    "rotate_baseline",
    "find_current_baseline",
    "on_ingestion_complete",
    "on_design_complete",
    "show_status",
    "show_history",
]
