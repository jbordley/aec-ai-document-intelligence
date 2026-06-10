"""
DDI Core — AV Zone Color Detection

Detects color-coded zones on construction drawings by sampling pixel colors
around symbol text labels. Used to group equipment by zone when color coding
is present on AV floor plans.
"""
import math
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF


# Standard zone colors used in AEC construction drawings.
# Firms can extend this palette via configuration.
ZONE_COLORS = {
    "dark_blue": (0, 0, 255),
    "dark_green": (10, 103, 52),
    "orange": (205, 105, 40),
    "olive_green": (114, 116, 48),
    "dark_purple": (147, 39, 143),
    "light_purple": (209, 156, 199),
    "purple_blue": (68, 84, 165),
    "aqua_blue": (39, 118, 187),
    "fuscia": (255, 0, 255),
    "red": (255, 0, 0),
}


def color_distance(c1: Tuple[int, ...], c2: Tuple[int, ...]) -> float:
    """Euclidean distance between two RGB colors."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))


def identify_zone_color(
    rgb: Tuple[int, int, int],
    threshold: float = 60.0,
    palette: Optional[Dict[str, Tuple[int, int, int]]] = None,
) -> Optional[str]:
    """
    Match an RGB value to the closest known zone color.

    Args:
        rgb: Sampled (R, G, B) tuple.
        threshold: Maximum distance to accept a match.
        palette: Custom color palette. Defaults to ZONE_COLORS.

    Returns:
        Color name string or None if no match within threshold.
    """
    palette = palette or ZONE_COLORS
    r, g, b = rgb
    brightness = r + g + b

    # Skip white and near-black
    if brightness < 50 or brightness > 700:
        return None

    closest_color = None
    min_distance = float("inf")

    for color_name, color_rgb in palette.items():
        dist = color_distance(rgb, color_rgb)
        if dist < min_distance:
            min_distance = dist
            closest_color = color_name

    if min_distance < threshold:
        return closest_color

    return None


def get_symbol_color(
    page: fitz.Page, bbox: Tuple[float, float, float, float]
) -> Optional[Tuple[int, int, int]]:
    """
    Sample pixel colors around a text bounding box to find the zone color.

    Samples in a ring around the text center to capture the colored shape
    behind the label, not the text itself.
    """
    text_x = (bbox[0] + bbox[2]) / 2
    text_y = (bbox[1] + bbox[3]) / 2

    offsets = [
        (-15, 0), (15, 0), (0, -15), (0, 15),
        (-10, -10), (10, -10), (-10, 10), (10, 10),
    ]

    pix = page.get_pixmap()
    color_samples = []

    for dx, dy in offsets:
        x = int(text_x + dx)
        y = int(text_y + dy)

        if 0 <= x < pix.width and 0 <= y < pix.height:
            rgb = tuple(pix.pixel(x, y)[:3])
            brightness = sum(rgb)
            if 50 < brightness < 700:
                color_samples.append(rgb)

    if not color_samples:
        return None

    return color_samples[0]


def group_symbols_by_color(
    symbols: List[Dict], page: fitz.Page
) -> Dict[str, Dict]:
    """
    Group detected symbols by their background zone color.

    Args:
        symbols: List of symbol dicts, each with a 'bbox' key.
        page: The fitz.Page to sample colors from.

    Returns:
        Dict keyed by color name, each containing a list of symbols.
    """
    color_groups: Dict[str, Dict] = {}
    unmatched = []

    for symbol in symbols:
        rgb = get_symbol_color(page, symbol["bbox"])
        if not rgb:
            unmatched.append(symbol)
            continue

        zone_color = identify_zone_color(rgb)
        if not zone_color:
            symbol["sampled_rgb"] = rgb
            unmatched.append(symbol)
            continue

        if zone_color not in color_groups:
            color_groups[zone_color] = {
                "color_rgb": ZONE_COLORS[zone_color],
                "color_name": zone_color,
                "symbols": [],
            }

        color_groups[zone_color]["symbols"].append(symbol)

    if unmatched:
        color_groups["unmatched"] = {
            "color_rgb": None,
            "color_name": "unmatched",
            "symbols": unmatched,
        }

    return color_groups
