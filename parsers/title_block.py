"""
DDI Core — Title Block Parser

Extracts structured data from construction drawing title blocks using
coordinate presets with Vision API fallback. Also includes the data
extractor that parses raw text into structured fields.
"""
import json
import re
import logging
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


# =====================================================================
# Data Classes
# =====================================================================

@dataclass
class BoundingBox:
    """Coordinate bounding box for a title block field."""
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass
class TitleBlockPreset:
    """Title block coordinate preset for a specific page layout."""
    dimensions: Dict[str, int]
    orientation: str
    title_block_position: str
    fields: Dict[str, BoundingBox]
    sample_files: List[str]


# =====================================================================
# Title Block Parser
# =====================================================================

class TitleBlockParser:
    """Parse title blocks using coordinate presets with Vision API fallback."""

    # Industry-standard discipline code mapping
    DISCIPLINE_MAP = {
        "AC": "Architectural",
        "AV": "Audio-Visual",
        "NET": "Network/IT",
        "E": "Electrical",
        "M": "Mechanical",
        "P": "Plumbing",
        "S": "Structural",
        "L": "Landscape",
        "C": "Civil",
    }

    def __init__(self, preset_file: Optional[Path] = None):
        """
        Initialize parser.

        Args:
            preset_file: Path to title block presets JSON. If None, presets
                        must be loaded separately or parser operates in
                        Vision-only mode.
        """
        self.presets: Dict[str, TitleBlockPreset] = {}
        if preset_file and Path(preset_file).exists():
            self.load_presets(preset_file)

    def load_presets(self, preset_file: Path):
        """Load coordinate presets from JSON file."""
        with open(preset_file) as f:
            data = json.load(f)

        for key, preset_data in data.items():
            fields = {}
            for field_name, coords in preset_data["fields"].items():
                fields[field_name] = BoundingBox(**coords)

            self.presets[key] = TitleBlockPreset(
                dimensions=preset_data["dimensions"],
                orientation=preset_data["orientation"],
                title_block_position=preset_data["title_block_position"],
                fields=fields,
                sample_files=preset_data["sample_files"],
            )

        logger.info("Loaded %d title block presets", len(self.presets))

    def detect_title_block_position(self, page: fitz.Page) -> str:
        """Detect title block position by text density in page regions."""
        width = page.rect.width
        height = page.rect.height

        regions = {
            "bottom": fitz.Rect(0, height * 0.9, width, height),
            "right": fitz.Rect(width * 0.9, 0, width, height),
            "left": fitz.Rect(0, 0, width * 0.1, height),
            "top": fitz.Rect(0, 0, width, height * 0.1),
        }

        densities = {}
        for position, rect in regions.items():
            text = page.get_text("text", clip=rect)
            densities[position] = len(text.strip())

        if densities["bottom"] > max(densities["right"], densities["left"]) * 1.5:
            return "bottom"
        elif densities["right"] > max(densities["bottom"], densities["left"]) * 1.5:
            return "right"
        elif densities["left"] > max(densities["bottom"], densities["right"]) * 1.5:
            return "left"
        return "unknown"

    def select_preset(self, page: fitz.Page) -> Optional[TitleBlockPreset]:
        """Select appropriate preset based on page dimensions and layout."""
        width = int(page.rect.width)
        height = int(page.rect.height)
        orientation = "landscape" if width > height else "portrait"
        tb_position = self.detect_title_block_position(page)

        key = f"{orientation}_{width}x{height}_{tb_position}"
        if key in self.presets:
            return self.presets[key]

        for _key, preset in self.presets.items():
            if (preset.dimensions["width"] == width and
                    preset.dimensions["height"] == height):
                return preset

        return None

    def extract_text_from_bbox(self, page: fitz.Page, bbox: BoundingBox) -> str:
        """Extract text from a bounding box region."""
        rect = fitz.Rect(bbox.x0, bbox.y0, bbox.x1, bbox.y1)
        return page.get_text("text", clip=rect).strip()

    def parse_revisions(self, text: str) -> List[Dict]:
        """Parse revision block text into structured entries."""
        if not text or len(text) < 3:
            return []

        revisions = []
        lines = [line.strip() for line in text.split("\n") if line.strip()]

        skip_patterns = [
            r"^DATE$", r"^REV.*DESCRIPTION$", r"^DESCRIPTION$",
            r"^NO\s+REV", r"^-+$", r"^\s*$",
        ]

        filtered = [
            line for line in lines
            if not any(re.match(p, line, re.IGNORECASE) for p in skip_patterns)
        ]

        if not filtered:
            return []

        i = 0
        while i < len(filtered):
            line = filtered[i]
            rev_match = re.match(r"^REV[#\.\s]*(\d+|[A-Z])", line, re.IGNORECASE)
            pr_match = re.match(r"^(PR|ASI)[\s\-]*(\d+)", line, re.IGNORECASE)

            if rev_match:
                rev_num = rev_match.group(1)
                description_parts = []
                j = i + 1
                while j < len(filtered):
                    next_line = filtered[j]
                    if re.match(r"^REV[#\.\s]*(\d+|[A-Z])", next_line, re.IGNORECASE):
                        break
                    if re.match(r"^(PR|ASI)[\s\-]*(\d+)", next_line, re.IGNORECASE):
                        break
                    description_parts.append(next_line)
                    j += 1

                revisions.append({
                    "number": rev_num,
                    "description": " ".join(description_parts).strip(),
                    "raw_text": line,
                })
                i = j

            elif pr_match:
                revisions.append({
                    "number": f"{pr_match.group(1)}{pr_match.group(2)}",
                    "description": "",
                    "raw_text": line,
                })
                i += 1
            else:
                i += 1

        return revisions

    def parse_with_preset(self, page: fitz.Page, preset: TitleBlockPreset) -> Dict:
        """Parse title block using a coordinate preset."""
        result = {
            "preset_used": f"{preset.orientation}_{preset.dimensions['width']}x{preset.dimensions['height']}_{preset.title_block_position}",
            "method": "preset",
        }

        for field_name, bbox in preset.fields.items():
            text = self.extract_text_from_bbox(page, bbox)
            if field_name == "revisions":
                result["revisions"] = self.parse_revisions(text)
                result["revisions_raw"] = text
            else:
                result[field_name] = text

        return result

    def parse(self, pdf_path: Path, page_num: int = 0) -> Dict:
        """
        Parse title block from a PDF page.

        Uses presets if available, falls back to Vision API placeholder.
        """
        doc = fitz.open(str(pdf_path))
        page = doc.load_page(page_num)

        preset = self.select_preset(page)
        if preset:
            result = self.parse_with_preset(page, preset)
            result["confidence"] = "high"
        else:
            result = {
                "method": "vision_api",
                "confidence": "medium",
                "message": "No matching preset found — would use Vision API",
            }

        result["page_dimensions"] = {
            "width": int(page.rect.width),
            "height": int(page.rect.height),
        }
        result["detected_tb_position"] = self.detect_title_block_position(page)

        doc.close()
        return result


# =====================================================================
# Title Block Data Extractor
# =====================================================================

# US state abbreviations for address parsing
_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}


def parse_project_info(raw_text: str) -> Dict:
    """Extract structured project info from raw title block text."""
    result = {
        "project_name": None, "address": None,
        "city": None, "state": None, "zip": None,
        "drawing_title": None, "raw": raw_text,
    }

    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
    skip_patterns = ["PROJECT:", "DRAWING TITLE", "ZIP"]

    state_idx = -1
    address_idx = -1

    for i, line in enumerate(lines):
        if line in skip_patterns:
            continue
        if re.match(r"^\d{3}\s+\d{1,2}:\d{2}:\d{2}", line) or line.endswith(("AM", "PM")):
            continue
        if re.match(r"^[A-Z]{2}$", line) and line in _US_STATES:
            result["state"] = line
            state_idx = i
        if re.match(r"^\d+\s+\w+.*(?:STREET|ST|AVE|AVENUE|BLVD|BOULEVARD|ROAD|RD|WAY|DR|DRIVE)", line, re.IGNORECASE):
            result["address"] = line
            address_idx = i

    # City is right before state
    if state_idx > 0:
        check_idx = state_idx - 1
        potential_city = lines[check_idx].strip()
        if potential_city == "ZIP" and check_idx > 0:
            check_idx -= 1
            potential_city = lines[check_idx].strip()
        if (potential_city not in skip_patterns and potential_city.isupper()
                and len(potential_city) > 2 and not potential_city.endswith(("AM", "PM"))
                and not re.match(r"^\d", potential_city)):
            result["city"] = potential_city

    # Drawing title and project name
    used = {result["city"], result["address"], result["state"]} | set(skip_patterns)
    for i, line in enumerate(lines):
        if line in used or not line:
            continue
        if re.match(r"^\d{3}\s+\d{1,2}:\d{2}:\d{2}", line) or line.endswith(("AM", "PM")):
            continue
        if any(x in line.upper() for x in ["LEVEL", "FLOOR", "PLAN", "AMENITY", "CLUBHOUSE", "BUILDING", "EQUIPMENT LIST", "SITE"]):
            result["drawing_title"] = line
            continue
        if i > state_idx >= 0 and line.isupper() and len(line) > 3:
            if not re.match(r"^\d+\s+", line) and not any(x in line for x in ["STREET", "AVE", "BLVD", "LEVEL", "FLOOR", "PROJECT", "DRAWING", "DATE", "SCALE", "TITLE", "ZIP", "PLAN"]):
                if not result["project_name"]:
                    result["project_name"] = line

    return result


def parse_sheet_meta(raw_text: str) -> Dict:
    """Extract sheet metadata (number, scale, date, issue)."""
    result = {
        "sheet_number": None, "scale": None,
        "date": None, "issue_name": None,
        "last_saved": None, "raw": raw_text,
    }

    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]

    for line in lines:
        if re.match(r"^(?:[A-Z]{1,3}[-_])?(?:AV|AC|NET|E|M|P)-?\d+", line, re.IGNORECASE):
            result["sheet_number"] = line
        if re.match(r'^\d+["/].*=.*\'', line) or line in ("NTS", "SEE VIEWPORT"):
            result["scale"] = line
        date_match = re.match(r"^(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})$", line)
        if date_match:
            result["date"] = date_match.group(1)
        if "SET" in line.upper() and len(line) < 25:
            result["issue_name"] = line

    full_text = " ".join(lines)
    if not result["sheet_number"]:
        sheet_match = re.search(r"DRAWING NO[:\s]*([A-Z0-9\-_]+)", full_text, re.IGNORECASE)
        if sheet_match and len(sheet_match.group(1)) > 2:
            result["sheet_number"] = sheet_match.group(1)

    saved_match = re.search(r"SAVED[:\s]*(\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2}:\d{2}\s*[AP]M)", full_text, re.IGNORECASE)
    if saved_match:
        result["last_saved"] = saved_match.group(1)

    return result


def extract_title_block_data(parser_result: Dict) -> Dict:
    """Take raw parser result and extract fully structured data."""
    structured = {
        "extraction_method": parser_result.get("method"),
        "confidence": parser_result.get("confidence"),
        "preset_used": parser_result.get("preset_used"),
        "page_dimensions": parser_result.get("page_dimensions"),
    }

    if "project_info" in parser_result:
        structured["project"] = parse_project_info(parser_result["project_info"])

    if "sheet_meta" in parser_result:
        structured["sheet"] = parse_sheet_meta(parser_result["sheet_meta"])

    if "revisions" in parser_result:
        structured["revisions"] = {
            "count": len(parser_result["revisions"]),
            "latest": parser_result["revisions"][0] if parser_result["revisions"] else None,
            "history": parser_result["revisions"],
            "raw": parser_result.get("revisions_raw", ""),
        }

    return structured
