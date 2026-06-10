"""
DDI Core — Deterministic Symbol Detector

Detects and counts construction drawing symbols using text pattern matching
against PDF content. Works without ML models — pure deterministic detection.
"""
import re
import logging
from typing import Dict, List, Tuple
from pathlib import Path

import fitz  # PyMuPDF

from ddi_core.vision.symbol_library import SYMBOL_LIBRARY, get_symbol_aliases

logger = logging.getLogger(__name__)


class SymbolDetector:
    """Detect and count symbols in construction drawings using deterministic text search."""

    def __init__(self):
        self.symbol_library = SYMBOL_LIBRARY

    def classify_sheet(self, sheet_number: str, sheet_title: str) -> Dict:
        """
        Classify a sheet and determine which symbols to look for.

        Uses industry-standard sheet numbering conventions:
          - 0-29: General requirements (no symbols)
          - 30-99: Typicals (no symbols)
          - 100-299: Floor plans (symbols)
          - 300-399: Clubhouse / amenity (symbols)
          - 400+: Landscape / site (symbols)

        Args:
            sheet_number: Sheet ID (e.g., "AV-101", "AC-300")
            sheet_title: Sheet title text

        Returns:
            Classification dict with type, discipline, symbols_to_detect.
        """
        # Extract discipline and number from standard formats
        # Supports: AV-101, AC-113, NET-200, etc. (optional short prefix)
        match = re.search(r'(?:[A-Z]{1,3}[-_])?([A-Z]+)-(\d+)', sheet_number)
        if not match:
            return {"type": "unknown", "has_symbols": False}

        discipline = match.group(1)
        number = int(match.group(2))

        is_rcp = "RCP" in sheet_title.upper() or "REFLECTED CEILING" in sheet_title.upper()

        # Determine sheet type by number range
        if number < 30:
            sheet_type = "general_requirements"
            has_symbols = False
        elif 30 <= number < 100:
            sheet_type = "typicals"
            has_symbols = False
        elif 100 <= number < 300:
            sheet_type = "floor_plan"
            has_symbols = True
        elif 300 <= number < 400:
            sheet_type = "clubhouse"
            has_symbols = True
        elif number >= 400:
            sheet_type = "landscape"
            has_symbols = True
        else:
            sheet_type = "unknown"
            has_symbols = False

        # Symbol categories by discipline
        symbols_to_detect = []
        if has_symbols and not is_rcp:
            if discipline == "AC":
                symbols_to_detect = ["cctv", "access_control", "vehicle", "security", "intrusion"]
            elif discipline == "NET":
                symbols_to_detect = ["waps", "drops", "distribution", "infrastructure"]
            elif discipline == "AV":
                symbols_to_detect = ["speakers", "displays", "control", "infrastructure"]

        return {
            "type": sheet_type,
            "discipline": discipline,
            "number": number,
            "has_symbols": has_symbols,
            "is_rcp": is_rcp,
            "symbols_to_detect": symbols_to_detect,
        }

    def extract_text_blocks(self, page: fitz.Page) -> List[Dict]:
        """Extract all text blocks with positions from a PDF page."""
        blocks = []
        text_dict = page.get_text("dict")

        for block in text_dict.get("blocks", []):
            if block.get("type") == 0:  # Text block
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        if text:
                            blocks.append({
                                "text": text,
                                "bbox": span.get("bbox"),
                                "size": span.get("size", 0),
                            })

        return blocks

    def search_symbol_text(
        self, text_blocks: List[Dict], symbol_aliases: List[str]
    ) -> List[Dict]:
        """Search for symbol text in extracted blocks. Returns matches with positions."""
        matches = []

        for block in text_blocks:
            text_upper = block["text"].upper()

            for alias in symbol_aliases:
                alias_upper = alias.upper()

                if text_upper == alias_upper:
                    matches.append({
                        "text": block["text"],
                        "alias_matched": alias,
                        "bbox": block["bbox"],
                        "confidence": 1.0,
                        "method": "exact_text_match",
                    })
                elif alias_upper in text_upper and len(alias_upper) > 5:
                    matches.append({
                        "text": block["text"],
                        "alias_matched": alias,
                        "bbox": block["bbox"],
                        "confidence": 0.8,
                        "method": "partial_text_match",
                    })

        return matches

    def detect_symbols_on_page(
        self, page: fitz.Page, discipline: str, symbols_to_detect: List[str]
    ) -> Dict:
        """Detect and count symbols on a single PDF page."""
        text_blocks = self.extract_text_blocks(page)
        results = {}

        for symbol_category in symbols_to_detect:
            if discipline not in self.symbol_library:
                continue
            if symbol_category not in self.symbol_library[discipline]:
                continue

            aliases = get_symbol_aliases(discipline, symbol_category)
            matches = self.search_symbol_text(text_blocks, aliases)
            unique_matches = self._deduplicate_matches(matches)

            results[symbol_category] = {
                "count": len(unique_matches),
                "matches": unique_matches,
                "avg_confidence": (
                    sum(m["confidence"] for m in unique_matches) / len(unique_matches)
                    if unique_matches
                    else 0.0
                ),
            }

        return results

    def _deduplicate_matches(
        self, matches: List[Dict], distance_threshold: float = 10.0
    ) -> List[Dict]:
        """Remove duplicate matches that are spatially close to each other."""
        if not matches:
            return []

        unique = []
        for match in matches:
            is_duplicate = False
            x0, y0, x1, y1 = match["bbox"]

            for existing in unique:
                ex0, ey0, ex1, ey1 = existing["bbox"]
                cx1, cy1 = (x0 + x1) / 2, (y0 + y1) / 2
                cx2, cy2 = (ex0 + ex1) / 2, (ey0 + ey1) / 2
                distance = ((cx1 - cx2) ** 2 + (cy1 - cy2) ** 2) ** 0.5

                if distance < distance_threshold:
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique.append(match)

        return unique

    def detect_symbols(
        self, pdf_path: Path, sheet_number: str, sheet_title: str
    ) -> Dict:
        """
        Main entry point: detect symbols in a construction drawing PDF.

        Args:
            pdf_path: Path to the PDF file.
            sheet_number: Sheet identifier (e.g., "AV-101").
            sheet_title: Sheet title text.

        Returns:
            Dict with classification, detected symbols, and confidence score.
        """
        doc = fitz.open(str(pdf_path))
        page = doc.load_page(0)

        classification = self.classify_sheet(sheet_number, sheet_title)

        if not classification["has_symbols"]:
            doc.close()
            return {
                "classification": classification,
                "symbols": {},
                "confidence": 1.0,
                "message": "Sheet type does not contain countable symbols",
            }

        symbols = self.detect_symbols_on_page(
            page, classification["discipline"], classification["symbols_to_detect"]
        )

        all_matches = []
        for symbol_data in symbols.values():
            all_matches.extend(symbol_data["matches"])

        avg_confidence = (
            sum(m["confidence"] for m in all_matches) / len(all_matches)
            if all_matches
            else 0.0
        )

        doc.close()

        return {
            "classification": classification,
            "symbols": symbols,
            "confidence": avg_confidence,
            "method": "deterministic_text_search",
        }
