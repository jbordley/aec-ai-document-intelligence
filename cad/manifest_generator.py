"""
DDI Core — Manifest Generator

Creates structured JSON manifests from DXF files for construction drawing analysis.
Supports both architect baselines (layers, geometry) and design sheets (equipment
counts by zone). Manifest format is designed for diff comparison between revisions.
"""
import re
import json
import logging
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict
from typing import Dict, Optional

import ezdxf

logger = logging.getLogger(__name__)


def get_block_symbol_type(block_def, dxf) -> Optional[str]:
    """Determine equipment symbol type from a DXF block definition's content."""
    texts = []

    for e in block_def:
        if e.dxftype() == "TEXT":
            texts.append(e.dxf.text.strip() if e.dxf.text else "")
        elif e.dxftype() == "MTEXT":
            text = e.text if hasattr(e, "text") else ""
            text = re.sub(r"\\[A-Za-z][^;]*;", "", text)
            text = re.sub(r"\{|\}|\\P", " ", text)
            texts.append(text.strip())
        elif e.dxftype() == "INSERT":
            nested_name = e.dxf.name.upper()
            if "SPEAKER" in nested_name:
                return "SPEAKER"
            elif "TV" in nested_name and "KEYPAD" not in nested_name:
                return "TV"
            elif "TOUCH" in nested_name or nested_name == "AV-TP":
                return "TOUCHPANEL"
            elif "WAP" in nested_name:
                return "WAP"
            elif "CAM" in nested_name:
                return "CAMERA"

    all_text = " ".join(texts).upper()

    # AV symbols
    if "TV" in all_text and ('"' in all_text or "MOUNT" in all_text):
        return "TV"
    elif all_text == "S" or ('"' in all_text and "S" in all_text and "TV" not in all_text):
        return "SPEAKER"
    elif "TP" in all_text or "TOUCH" in all_text:
        return "TOUCHPANEL"
    elif "AMP" in all_text:
        return "AMPLIFIER"

    # NET symbols
    elif "WAP" in all_text or all_text == "AP":
        return "WAP"
    elif "IDF" in all_text:
        return "IDF"
    elif "MDF" in all_text:
        return "MDF"
    elif "DATA" in all_text or "DJ" in all_text:
        return "DATA_OUTLET"

    # AC symbols
    elif "CAM" in all_text or "CCTV" in all_text:
        return "CAMERA"
    elif "CR" in all_text or "CARD" in all_text:
        return "CARD_READER"
    elif "DPS" in all_text or "DOOR" in all_text:
        return "DOOR_POSITION_SWITCH"
    elif "REX" in all_text:
        return "REX_SENSOR"
    elif "VDS" in all_text:
        return "VDS"

    return None


def detect_discipline(filename: str, layers: list) -> str:
    """Detect sheet discipline from filename or layer names."""
    filename_upper = filename.upper()

    # Check filename patterns
    for prefix, disc in [("-AV-", "AV"), ("-AC-", "AC"), ("-NET-", "NET")]:
        if prefix in filename_upper:
            return disc

    # Check layer names
    layer_names = " ".join(layers).upper()
    if "AV-ZONE" in layer_names or "AV-SPEAKER" in layer_names:
        return "AV"
    elif "AC-" in layer_names or "CAMERA" in layer_names:
        return "AC"
    elif "NET-" in layer_names or "WAP" in layer_names:
        return "NET"

    return "ARCH"


def extract_manifest(dxf_path) -> Dict:
    """
    Extract a unified manifest from a DXF file.

    Args:
        dxf_path: Path to the DXF file.

    Returns:
        Dict containing file metadata, equipment counts by type and zone,
        layer information, and block definitions.
    """
    dxf_path = Path(dxf_path)
    dxf = ezdxf.readfile(str(dxf_path))
    msp = dxf.modelspace()

    layers = [layer.dxf.name for layer in dxf.layers]
    discipline = detect_discipline(dxf_path.stem, layers)

    # Build block type mapping
    block_types = {}
    for block in dxf.blocks:
        name_upper = block.name.upper()
        if "SPEAKER" in name_upper:
            block_types[block.name] = "SPEAKER"
        elif "TV" in name_upper and "KEYPAD" not in name_upper:
            block_types[block.name] = "TV"
        elif "TOUCH" in name_upper or name_upper == "AV-TP":
            block_types[block.name] = "TOUCHPANEL"
        elif "WAP" in name_upper:
            block_types[block.name] = "WAP"
        elif "CAM" in name_upper and "DOME" not in name_upper:
            block_types[block.name] = "CAMERA"
        elif "DOME" in name_upper or "CAM-" in name_upper:
            block_types[block.name] = "CAMERA"
        elif "CARD" in name_upper or "CR-" in name_upper:
            block_types[block.name] = "CARD_READER"
        elif "IDF" in name_upper:
            block_types[block.name] = "IDF"
        elif "MDF" in name_upper:
            block_types[block.name] = "MDF"
        elif "2-POST" in name_upper or "4-POST" in name_upper:
            block_types[block.name] = "RACK"
        else:
            symbol_type = get_block_symbol_type(block, dxf)
            if symbol_type:
                block_types[block.name] = symbol_type

    # Count entities
    entity_counts = Counter()
    for e in msp:
        entity_counts[e.dxftype()] += 1

    # Count equipment by type and zone
    equipment_by_type = Counter()
    equipment_by_zone = defaultdict(Counter)
    equipment_details = []

    for e in msp.query("INSERT"):
        block_name = e.dxf.name
        layer = e.dxf.layer
        symbol_type = block_types.get(block_name)

        if symbol_type:
            equipment_by_type[symbol_type] += 1

            zone_match = re.search(r"ZONE[-_]?(\d+)", layer, re.IGNORECASE)
            zone = f"ZONE-{zone_match.group(1)}" if zone_match else layer
            equipment_by_zone[zone][symbol_type] += 1

            equipment_details.append({
                "type": symbol_type,
                "block": block_name,
                "layer": layer,
                "zone": zone,
                "position": [round(e.dxf.insert.x, 2), round(e.dxf.insert.y, 2)],
            })

    # Layer summary
    layer_summary = []
    for layer in dxf.layers:
        layer_summary.append({
            "name": layer.dxf.name,
            "color": layer.dxf.color,
            "is_on": layer.is_on(),
            "is_frozen": layer.is_frozen(),
        })

    manifest = {
        "file": dxf_path.name,
        "extracted_at": datetime.now().isoformat(),
        "discipline": discipline,
        "dxf_version": dxf.dxfversion,
        "summary": {
            "total_equipment": sum(equipment_by_type.values()),
            "equipment_by_type": dict(equipment_by_type),
            "zones": list(equipment_by_zone.keys()),
            "layer_count": len(layers),
            "entity_counts": dict(entity_counts),
        },
        "equipment": {
            "by_type": dict(equipment_by_type),
            "by_zone": {z: dict(c) for z, c in equipment_by_zone.items()},
            "details": equipment_details,
        },
        "layers": layer_summary,
        "blocks": {
            "definitions": list(block_types.keys()),
            "type_mapping": block_types,
        },
    }

    return manifest


def save_manifest(manifest: Dict, output_path=None) -> str:
    """Save manifest to JSON file."""
    if output_path is None:
        filename = Path(manifest["file"]).stem
        output_path = f"{filename}_manifest.json"

    with open(output_path, "w") as f:
        json.dump(manifest, f, indent=2)

    logger.info("Manifest saved: %s", output_path)
    return str(output_path)


def print_summary(manifest: Dict):
    """Print human-readable manifest summary."""
    print("=" * 60)
    print(f"MANIFEST: {manifest['file']}")
    print(f"Discipline: {manifest['discipline']}")
    print(f"Extracted: {manifest['extracted_at']}")
    print("=" * 60)

    summary = manifest["summary"]
    print(f"\nTotal Equipment: {summary['total_equipment']}")

    if summary["equipment_by_type"]:
        print("\nBy Type:")
        for symbol_type, count in sorted(summary["equipment_by_type"].items()):
            print(f"  {symbol_type:20s}: {count}")

    equipment = manifest["equipment"]
    if equipment["by_zone"]:
        print("\nBy Zone:")
        for zone in sorted(equipment["by_zone"].keys()):
            print(f"\n  {zone}:")
            for symbol_type, count in sorted(equipment["by_zone"][zone].items()):
                print(f"    {symbol_type:20s}: {count}")

    print(f"\nLayers: {summary['layer_count']}")
    print(f"Entities: {sum(summary['entity_counts'].values())}")
    print("=" * 60)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m ddi_core.cad.manifest_generator <dxf_file> [output_dir]")
        sys.exit(1)

    dxf_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "."

    manifest = extract_manifest(dxf_path)
    print_summary(manifest)

    output_path = Path(output_dir) / f"{Path(dxf_path).stem}_manifest.json"
    save_manifest(manifest, output_path)
    print(f"\nManifest saved: {output_path}")
