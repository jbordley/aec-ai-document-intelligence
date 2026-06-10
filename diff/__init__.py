"""
DDI Core Diff Engine

Compares baseline and revised drawing manifests to detect equipment,
zone, and layer changes with severity scoring.
"""

from ddi_core.diff.diff_engine import generate_diff, print_diff_report, save_diff
from ddi_core.diff.manifest_differ import ManifestDiffer, SheetChange

__all__ = [
    "generate_diff",
    "print_diff_report",
    "save_diff",
    "ManifestDiffer",
    "SheetChange",
]
