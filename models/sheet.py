"""
DDI Core — Sheet classification model

Classifies construction drawing sheets by type, discipline, and symbol content.
"""
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

from ddi_core.models.symbols import Discipline, SymbolCategory


class SheetType(str, Enum):
    """Construction drawing sheet types by number range."""
    GENERAL_REQUIREMENTS = "general_requirements"  # 0-29
    TYPICALS = "typicals"                          # 30-99
    FLOOR_PLAN = "floor_plan"                      # 100-299
    CLUBHOUSE = "clubhouse"                        # 300-399
    LANDSCAPE = "landscape"                        # 400+
    UNKNOWN = "unknown"


@dataclass
class SheetClassification:
    """Result of classifying a construction drawing sheet."""
    sheet_type: SheetType
    discipline: Discipline
    number: int
    has_symbols: bool
    is_rcp: bool  # Reflected Ceiling Plan
    symbols_to_detect: List[str]

    @property
    def is_countable(self) -> bool:
        """Whether this sheet contains symbols that should be counted."""
        return self.has_symbols and not self.is_rcp
