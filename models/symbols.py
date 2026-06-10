"""
DDI Core — Symbol type definitions

Enumerates disciplines and symbol categories used across construction drawings.
These are industry-standard AEC classifications, not specific to any firm.
"""
from enum import Enum
from typing import List


class Discipline(str, Enum):
    """Construction drawing discipline codes."""
    AV = "AV"       # Audio-Visual
    AC = "AC"       # Access Control / Security
    NET = "NET"     # Network / IT Infrastructure
    ARCH = "ARCH"   # Architectural (baseline only, no equipment symbols)
    E = "E"         # Electrical
    M = "M"         # Mechanical
    P = "P"         # Plumbing
    S = "S"         # Structural
    L = "L"         # Landscape
    C = "C"         # Civil

    @classmethod
    def from_string(cls, value: str) -> "Discipline":
        """Parse discipline from string, case-insensitive."""
        try:
            return cls(value.upper())
        except ValueError:
            return cls.ARCH  # Default fallback


class SymbolCategory(str, Enum):
    """High-level symbol categories by discipline."""

    # AV
    SPEAKERS = "speakers"
    DISPLAYS = "displays"
    CONTROL = "control"
    AV_INFRASTRUCTURE = "infrastructure"

    # NET
    WAPS = "waps"
    DROPS = "drops"
    DISTRIBUTION = "distribution"
    NET_INFRASTRUCTURE = "net_infrastructure"

    # AC
    CCTV = "cctv"
    ACCESS_CONTROL = "access_control"
    VEHICLE = "vehicle"
    SECURITY = "security"
    INTRUSION = "intrusion"


# Mapping: discipline -> which symbol categories to detect
DISCIPLINE_SYMBOLS = {
    Discipline.AV: [
        SymbolCategory.SPEAKERS,
        SymbolCategory.DISPLAYS,
        SymbolCategory.CONTROL,
        SymbolCategory.AV_INFRASTRUCTURE,
    ],
    Discipline.NET: [
        SymbolCategory.WAPS,
        SymbolCategory.DROPS,
        SymbolCategory.DISTRIBUTION,
        SymbolCategory.NET_INFRASTRUCTURE,
    ],
    Discipline.AC: [
        SymbolCategory.CCTV,
        SymbolCategory.ACCESS_CONTROL,
        SymbolCategory.VEHICLE,
        SymbolCategory.SECURITY,
        SymbolCategory.INTRUSION,
    ],
}


def get_categories_for_discipline(discipline: Discipline) -> List[SymbolCategory]:
    """Return the symbol categories relevant to a given discipline."""
    return DISCIPLINE_SYMBOLS.get(discipline, [])
