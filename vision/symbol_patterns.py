"""
DDI Core — Symbol Pattern Detection

Real-world pattern matching for symbols as they appear in exported construction PDFs.
Merges IDF room-number deduplication and RACK-based detection into a single module.

Reference-label filtering: text references like "TO IDF 4-2" are classified as
reference_labels (context only) and excluded from equipment_instances (counted).
"""
import re
from typing import Dict, List, Set, Tuple
from collections import defaultdict


# =====================================================================
# Reference Prefix Detection
# =====================================================================

# Text patterns that indicate a reference/routing label, NOT equipment placement
REFERENCE_PREFIXES = {"TO", "FROM", "SEE", "AT", "VIA", "REF", "PER", "THRU", "ROUTE"}

# Max pixel distance to look left/above for a reference prefix block
REFERENCE_PROXIMITY_PX = 120


def _is_reference_label(block: Dict, text_blocks: List[Dict]) -> bool:
    """Check if a matched equipment block is actually a reference label.

    Catches two cases:
    1. Single-block: The block itself starts with a reference prefix
       (e.g., "TO IDF 4-2" extracted as one block)
    2. Split-block: A nearby preceding block contains a reference prefix
       (e.g., "TO" and "IDF 4-2" as separate blocks)

    Returns True if this is a reference label (should NOT be counted as equipment).
    """
    text = block["text"].strip().upper()
    bbox = block["bbox"]

    # Case 1: Single block starts with a reference prefix
    first_word = text.split()[0] if text.split() else ""
    if first_word in REFERENCE_PREFIXES:
        return True

    # Case 2: Look for a nearby preceding text block with a reference prefix
    bx0, by0, _bx1, by1 = bbox
    block_left = bx0
    block_vmid = (by0 + by1) / 2

    for other in text_blocks:
        if other is block:
            continue
        other_text = other["text"].strip().upper()
        if other_text not in REFERENCE_PREFIXES:
            continue

        ox0, oy0, ox1, oy1 = other["bbox"]
        other_right = ox1
        other_vmid = (oy0 + oy1) / 2

        # Must be to the left of our block
        if other_right > block_left:
            continue

        # Must be on roughly the same line (vertical midpoints within tolerance)
        if abs(other_vmid - block_vmid) > 30:
            continue

        # Must be within proximity
        if (block_left - other_right) <= REFERENCE_PROXIMITY_PX:
            return True

    return False


# =====================================================================
# AV Symbol Detection
# =====================================================================

def detect_speakers(text_blocks: List[Dict]) -> List[Dict]:
    """Detect speakers: patterns like 6" S, 8" S, or standalone S."""
    speakers = []
    for block in text_blocks:
        text = block["text"].strip()
        if text == "S" or re.match(r'\d+"\s*S$', text):
            speakers.append({
                "type": "ceiling_speaker",
                "text": text,
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return speakers


def detect_tvs(text_blocks: List[Dict]) -> List[Dict]:
    """Detect TVs: only standard commercial display sizes."""
    tvs = []
    valid_sizes = {"32", "43", "50", "55", "65", "75", "85", "98", "100"}

    for block in text_blocks:
        text = block["text"].strip()
        match = re.search(r'(\d+)"?\s*TV', text, re.IGNORECASE)
        if match and match.group(1) in valid_sizes:
            tvs.append({
                "type": "display",
                "text": text,
                "size": match.group(1),
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return tvs


def detect_touchpanels(text_blocks: List[Dict]) -> List[Dict]:
    """Detect touchpanels: TP 8\", TP 10\" patterns."""
    panels = []
    for block in text_blocks:
        text = block["text"].strip()
        if re.match(r'TP\s+\d+"?', text, re.IGNORECASE):
            panels.append({
                "type": "touchpanel",
                "text": text,
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return panels


def detect_all_av_symbols(text_blocks: List[Dict]) -> Dict[str, List[Dict]]:
    """Detect all AV symbols from text blocks."""
    return {
        "speakers": detect_speakers(text_blocks),
        "displays": detect_tvs(text_blocks),
        "control": detect_touchpanels(text_blocks),
    }


# =====================================================================
# NET Symbol Detection
# =====================================================================

def detect_waps(text_blocks: List[Dict]) -> List[Dict]:
    """Detect WAPs: WAP, XWAP, AP patterns."""
    waps = []
    for block in text_blocks:
        text = block["text"].strip().upper()
        if text == "WAP" or (("WAP" in text or "AP" in text) and len(text) <= 8):
            waps.append({
                "type": "wap",
                "text": text,
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return waps


def detect_idfs(text_blocks: List[Dict], page_height: float = 3000.0) -> Dict[str, List[Dict]]:
    """
    Detect unique IDF/MDF/ER/AV/TR rooms.

    Uses a two-pass approach:
    1. First pass: collect all matches, classify each as equipment or reference
    2. Second pass: for each room_id, if ANY occurrence is equipment (not a
       reference), the room counts as equipment. This prevents processing-order
       bugs where a reference block processed first would "claim" the room_id.

    Args:
        text_blocks: Extracted text blocks from PDF page.
        page_height: Approximate page height for notes-section filtering.

    Returns:
        dict with:
        - equipment_instances: actual IDF/MDF closets (counted for equipment totals)
        - reference_labels: text references like "TO IDF 4-2" (context only, not counted)
    """
    # First pass: collect all candidates grouped by room_id
    # Each candidate: (entry_dict, is_ref)
    candidates: Dict[str, List[Tuple[Dict, bool]]] = defaultdict(list)

    for block in text_blocks:
        text = block["text"].strip().upper()
        bbox = block["bbox"]

        # Pattern 1: Room number (IDF 4-1, MDF 2, etc.)
        room_match = re.search(r"(IDF|MDF|ER|AV|TR)[-\s]*(\d+[-\d]*)", text)
        if room_match:
            room_type = room_match.group(1)
            room_num = room_match.group(2)
            room_id = f"{room_type}_{room_num}"
            is_ref = _is_reference_label(block, text_blocks)

            candidates[room_id].append(({
                "text": f"{room_type} {room_num}",
                "bbox": bbox,
                "confidence": 1.0,
            }, is_ref))
            continue

        # Pattern 2: RACK indicator (IDF RACK, MDF RACK)
        rack_match = re.search(r"(IDF|MDF|AV|ER)\s+RACK", text)
        if rack_match:
            room_type = rack_match.group(1)
            rack_id = f"RACK_{room_type}"

            candidates[rack_id].append(({
                "text": f"{room_type} RACK",
                "bbox": bbox,
                "confidence": 1.0,
            }, False))  # RACK labels are always equipment
            continue

        # Pattern 3: Standalone label (not in bottom 20% notes section)
        if text in ("IDF", "MDF", "ER", "AV", "TR"):
            if bbox[1] < page_height * 0.8:
                location_key = f"STANDALONE_{int(bbox[0] / 100)}_{int(bbox[1] / 100)}"
                is_ref = _is_reference_label(block, text_blocks)

                candidates[location_key].append(({
                    "text": text,
                    "bbox": bbox,
                    "confidence": 1.0,
                }, is_ref))

    # Second pass: for each room_id, pick the best representative
    # If ANY occurrence is NOT a reference, the room is equipment
    equipment_instances = []
    reference_labels = []

    for room_id, entries in candidates.items():
        # Find first non-reference entry if one exists
        equipment_entry = None
        first_ref_entry = None

        for entry, is_ref in entries:
            if not is_ref and equipment_entry is None:
                equipment_entry = entry
            elif is_ref and first_ref_entry is None:
                first_ref_entry = entry

        if equipment_entry is not None:
            equipment_entry["type"] = "distribution"
            equipment_instances.append(equipment_entry)
        elif first_ref_entry is not None:
            first_ref_entry["type"] = "distribution_ref"
            reference_labels.append(first_ref_entry)

    return {
        "equipment_instances": equipment_instances,
        "reference_labels": reference_labels,
    }


def detect_data_jacks(text_blocks: List[Dict]) -> List[Dict]:
    """Detect data jacks: DJ, DATA, D, RJ45."""
    jacks = []
    for block in text_blocks:
        text = block["text"].strip().upper()
        if text in ("DJ", "DATA", "D", "RJ45"):
            jacks.append({
                "type": "data_jack",
                "text": text,
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return jacks


def detect_all_net_symbols(text_blocks: List[Dict]) -> Dict[str, List[Dict]]:
    """Detect all NET symbols from text blocks.

    distribution includes only equipment_instances (actual closets).
    distribution_refs includes reference labels (context only, not counted).
    """
    idf_results = detect_idfs(text_blocks)
    return {
        "waps": detect_waps(text_blocks),
        "distribution": idf_results["equipment_instances"],
        "distribution_refs": idf_results["reference_labels"],
        "data_jacks": detect_data_jacks(text_blocks),
    }


# =====================================================================
# AC Symbol Detection
# =====================================================================

def detect_cameras(text_blocks: List[Dict]) -> List[Dict]:
    """Detect CCTV cameras."""
    cameras = []
    for block in text_blocks:
        text = block["text"].strip().upper()
        if text in ("CAM", "CAMERA", "CCTV", "IP CAM", "IPCAM"):
            cameras.append({
                "type": "camera",
                "text": text,
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return cameras


def detect_access_control(text_blocks: List[Dict]) -> List[Dict]:
    """Detect access control devices: card readers, DPS, REX, etc."""
    devices = []
    patterns = {"CR", "DPS", "CRDRKP", "REX", "MAG", "RTE"}
    for block in text_blocks:
        text = block["text"].strip().upper()
        if text in patterns:
            devices.append({
                "type": "access_control",
                "text": text,
                "bbox": block["bbox"],
                "confidence": 1.0,
            })
    return devices


def detect_all_ac_symbols(text_blocks: List[Dict]) -> Dict[str, List[Dict]]:
    """Detect all AC (Access Control) symbols from text blocks."""
    return {
        "cameras": detect_cameras(text_blocks),
        "access_control": detect_access_control(text_blocks),
    }
