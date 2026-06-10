"""
DDI Core — Manifest data model

Represents the structured output of drawing analysis:
equipment counts by type and zone, layer information, and metadata.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime


@dataclass
class EquipmentDetail:
    """A single detected equipment instance."""
    symbol_type: str
    block_name: str
    layer: str
    zone: str
    position: List[float] = field(default_factory=list)


@dataclass
class LayerInfo:
    """Summary of a CAD layer."""
    name: str
    color: int
    is_on: bool
    is_frozen: bool


@dataclass
class EquipmentSummary:
    """Aggregated equipment counts."""
    total: int = 0
    by_type: Dict[str, int] = field(default_factory=dict)
    by_zone: Dict[str, Dict[str, int]] = field(default_factory=dict)
    details: List[EquipmentDetail] = field(default_factory=list)


@dataclass
class Manifest:
    """
    Complete manifest for a single construction drawing sheet.

    This is the core data structure that flows through the DDI pipeline:
      CAD/PDF -> Manifest -> Diff -> Equipment List
    """
    file: str
    extracted_at: str = field(default_factory=lambda: datetime.now().isoformat())
    discipline: str = "ARCH"
    dxf_version: str = ""

    summary: Dict[str, Any] = field(default_factory=dict)
    equipment: Dict[str, Any] = field(default_factory=dict)
    layers: List[Dict[str, Any]] = field(default_factory=list)
    blocks: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary for JSON export."""
        return {
            "file": self.file,
            "extracted_at": self.extracted_at,
            "discipline": self.discipline,
            "dxf_version": self.dxf_version,
            "summary": self.summary,
            "equipment": self.equipment,
            "layers": self.layers,
            "blocks": self.blocks,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Manifest":
        """Deserialize from dictionary."""
        return cls(
            file=data.get("file", ""),
            extracted_at=data.get("extracted_at", ""),
            discipline=data.get("discipline", "ARCH"),
            dxf_version=data.get("dxf_version", ""),
            summary=data.get("summary", {}),
            equipment=data.get("equipment", {}),
            layers=data.get("layers", []),
            blocks=data.get("blocks", {}),
        )
