"""
DDI Core Vision Engine

Analyzes construction drawing images to detect and count equipment symbols.
Supports pluggable vision providers (Claude, OpenAI, etc.) via the VisionAnalyzer ABC.
"""

from ddi_core.vision.interface import VisionAnalyzer
from ddi_core.vision.symbol_detector import SymbolDetector
from ddi_core.vision.symbol_library import SYMBOL_LIBRARY, get_symbol_aliases, is_rotatable
from ddi_core.vision.color_zones import group_symbols_by_color, identify_zone_color

__all__ = [
    "VisionAnalyzer",
    "SymbolDetector",
    "SYMBOL_LIBRARY",
    "get_symbol_aliases",
    "is_rotatable",
    "group_symbols_by_color",
    "identify_zone_color",
]
