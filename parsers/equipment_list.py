"""
DDI Core — Equipment List Generator

Generates AV Equipment Schedule Excel files from manifest data.
Produces zone-by-zone breakdown with standard device descriptions.

The device catalog uses industry-standard AEC equipment. Firms can
extend or override the catalog entries as needed.
"""
import re
import json
import logging
from pathlib import Path
from typing import Dict, Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

logger = logging.getLogger(__name__)


# =====================================================================
# Device Catalog — Standard AEC equipment descriptions
# =====================================================================

DEVICE_CATALOG = {
    "SPEAKER": {
        "device": '70-Volt Shallow Depth In-Ceiling Speaker with 6.5" Woofer',
        "example": "QSC Commercial 70-Volt",
        "url": "https://www.qsc.com/",
        "comments": "black or white per ID",
    },
    "SPEAKER_SURFACE": {
        "device": '70v 8" Surface Mount Loudspeaker',
        "example": "Klipsch Commercial 70-Volt",
        "url": "https://www.snapav.com/",
        "comments": "black or white per ID",
    },
    "SPEAKER_BOLLARD": {
        "device": "70V Directional Bollard Speaker",
        "example": "QSC AD-WL.180",
        "url": "https://www.qsys.com/",
        "comments": "",
    },
    "TV": {
        "device": '75" TV',
        "example": "LG-Samsung-Sony",
        "url": "http://www.samsung.com/us/video/tvs/",
        "comments": "",
    },
    "TV_MOUNT": {
        "device": "Ultra Low Profile TV Mount - Fixed Wall",
        "example": "Strong Razor",
        "url": "https://www.snapav.com/",
        "comments": "",
    },
    "TOUCHPANEL": {
        "device": '7" or 8" Touchpanel',
        "example": "Contractor Choice",
        "url": "",
        "comments": "Must be Control 4, Crestron, QSC, Aurora or Kramer",
    },
    "AMPLIFIER": {
        "device": "Multi-source/Multi-zone Amplifier",
        "example": "Contractor's Choice",
        "url": "",
        "comments": "Must be Control 4, Crestron, QSC, Aurora or Kramer",
    },
    "WAP": {
        "device": "Wireless Access Point",
        "example": "Cisco/Aruba",
        "url": "",
        "comments": "",
    },
    "IDF": {
        "device": "Network Equipment Rack (IDF)",
        "example": "Mid-Atlantic",
        "url": "http://www.middleatlantic.com/",
        "comments": "",
    },
    "MDF": {
        "device": "Network Equipment Rack (MDF)",
        "example": "Mid-Atlantic",
        "url": "http://www.middleatlantic.com/",
        "comments": "",
    },
    "CAMERA": {
        "device": "IP Dome Camera",
        "example": "Verkada/Axis",
        "url": "",
        "comments": "",
    },
    "CARD_READER": {
        "device": "Card Reader with Keypad",
        "example": "HID",
        "url": "",
        "comments": "",
    },
    "DOOR_POSITION_SWITCH": {
        "device": "Door Position Switch",
        "example": "GE/Honeywell",
        "url": "",
        "comments": "",
    },
    "RACK": {
        "device": "Network Equipment Rack",
        "example": "Mid-Atlantic",
        "url": "http://www.middleatlantic.com/",
        "comments": "",
    },
}

# Standard AV Rack items (always included in equipment schedules)
AV_RACK_ITEMS = [
    {"device": "Multi-source/Multi-zone Controller", "example": "Contractor's Choice", "qty": "#", "url": "", "comments": "Must be Control 4, Crestron, QSC, Aurora or Kramer"},
    {"device": "Multi-source/Multi-zone Amplifier", "example": "Contractor's Choice", "qty": "#", "url": "", "comments": "Must be Control 4, Crestron, QSC, Aurora or Kramer"},
    {"device": "HDMI Extenders/Baluns/Switch", "example": "Contractor's Choice", "qty": "#", "url": "http://www.snapav.com", "comments": ""},
    {"device": "Commercial Music License/Source", "example": "Contractor's Choice", "qty": 2, "url": "", "comments": "purchase 36 months license/service"},
    {"device": "IR Extender", "example": "Contractor's Choice", "qty": "#", "url": "http://www.control4.com/", "comments": "Must be Control 4, Crestron, QSC, Aurora or Kramer"},
    {"device": "Network Music Player", "example": "Sonos Port", "qty": 2, "url": "http://www.sonos.com/", "comments": ""},
    {"device": "Equipment Rack", "example": "Mid-Atlantic", "qty": "#", "url": "http://www.middleatlantic.com/", "comments": ""},
    {"device": "Blank Security Panels", "example": "Mid-Atlantic", "qty": "#", "url": "http://www.middleatlantic.com/", "comments": "no access needed by management/residents"},
    {"device": "Custom Security Panels", "example": "Mid-Atlantic", "qty": "#", "url": "http://www.middleatlantic.com/", "comments": "access needed by management/residents"},
    {"device": "Cable HD Receiver Rack Shelf", "example": "Mid-Atlantic", "qty": "#", "url": "http://www.middleatlantic.com/", "comments": "HD Receivers provided by owner"},
    {"device": "Ultra Quiet Fan Panel", "example": "Mid-Atlantic", "qty": "#", "url": "http://www.middleatlantic.com/", "comments": ""},
    {"device": "Power Controller", "example": "Watt Box", "qty": "#", "url": "http://www.snapav.com", "comments": "installer will fill out and submit warranty information"},
]

# Standard Other items
OTHER_ITEMS = [
    {"device": "Control System License", "example": "", "qty": 1, "url": "", "comments": ""},
    {"device": "Control System App for iPad", "example": "", "qty": 1, "url": "", "comments": ""},
    {"device": "System Set-up and programming", "example": "", "qty": 1, "url": "", "comments": ""},
    {"device": "Training", "example": "", "qty": 1, "url": "", "comments": ""},
    {"device": "Installation Materials", "example": "", "qty": 1, "url": "", "comments": ""},
    {"device": "Installation Labor", "example": "", "qty": 1, "url": "", "comments": ""},
    {"device": "One Year Warranty", "example": "", "qty": 1, "url": "", "comments": ""},
]


def _extract_zone_number(zone_key: str) -> Optional[int]:
    """Extract zone number from zone key string."""
    match = re.search(r"(\d+)", zone_key)
    return int(match.group(1)) if match else None


def _get_zone_area_name(zone_key: str, zone_mapping: Dict) -> str:
    """Look up area name from zone mapping."""
    if not zone_mapping:
        return ""

    if zone_key in zone_mapping:
        return zone_mapping[zone_key]

    zone_num = _extract_zone_number(zone_key)
    if zone_num is None:
        return ""

    for key_format in [str(zone_num), f"ZONE-{zone_num:02d}", f"ZONE-{zone_num}", f"{zone_num:02d}"]:
        if key_format in zone_mapping:
            return zone_mapping[key_format]

    return ""


def _load_zone_mapping(manifest_path) -> Dict:
    """Load zone mapping JSON if it exists alongside the manifest."""
    manifest_dir = Path(manifest_path).parent
    manifest_stem = Path(manifest_path).stem.replace("_manifest", "")

    for zones_file in [
        manifest_dir / f"{manifest_stem}_zones.json",
        manifest_dir / "zones.json",
    ]:
        if zones_file.exists():
            with open(zones_file, "r") as f:
                logger.info("Loaded zone mapping: %s", zones_file)
                return json.load(f)

    return {}


def generate_equipment_list(
    manifest_path,
    output_path=None,
    device_catalog: Optional[Dict] = None,
) -> Path:
    """
    Generate an equipment list Excel file from a manifest.

    Args:
        manifest_path: Path to the manifest JSON.
        output_path: Output .xlsx path (auto-generated if None).
        device_catalog: Optional custom device catalog (defaults to DEVICE_CATALOG).

    Returns:
        Path to the generated Excel file.
    """
    catalog = device_catalog or DEVICE_CATALOG

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    zone_mapping = _load_zone_mapping(manifest_path)

    if output_path is None:
        stem = Path(manifest_path).stem.replace("_manifest", "")
        output_path = Path(manifest_path).parent / f"{stem}_equipment_list.xlsx"
    output_path = Path(output_path)

    wb = Workbook()
    ws = wb.active
    ws.title = "Equipment Schedule"

    # Styles
    header_fill = PatternFill("solid", fgColor="366092")
    header_font_white = Font(bold=True, size=11, color="FFFFFF")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    # Column widths
    widths = {"A": 3, "B": 12, "C": 18, "D": 5, "E": 55, "F": 28, "G": 8, "H": 8, "I": 35, "J": 55}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    # Header row
    headers = ["", "Audio Zone", "Area", "#", "Device", "Example", "Unit", "Cost", "Product Information", "Comments"]
    header_row = 2
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=header_row, column=col, value=header)
        if col > 1:
            cell.font = header_font_white
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

    # Data rows
    row = header_row + 2
    equipment = manifest.get("equipment", {})
    by_zone = equipment.get("by_zone", {})

    zone_keys = sorted(by_zone.keys(), key=lambda x: (_extract_zone_number(x) or 999))

    for zone_key in zone_keys:
        zone_num = _extract_zone_number(zone_key)
        zone_equipment = by_zone[zone_key]
        area_name = _get_zone_area_name(zone_key, zone_mapping)

        first_in_zone = True
        for symbol_type, count in sorted(zone_equipment.items()):
            device_info = catalog.get(symbol_type, {"device": symbol_type, "example": "", "url": "", "comments": ""})

            ws.cell(row=row, column=2, value=zone_num if first_in_zone else None).border = thin_border
            ws.cell(row=row, column=3, value=area_name if first_in_zone else None).border = thin_border
            ws.cell(row=row, column=4, value=count).border = thin_border
            ws.cell(row=row, column=4).alignment = Alignment(horizontal="center")
            ws.cell(row=row, column=5, value=device_info.get("device", symbol_type)).border = thin_border
            ws.cell(row=row, column=6, value=device_info.get("example", "")).border = thin_border
            ws.cell(row=row, column=7, value=None).border = thin_border
            ws.cell(row=row, column=8, value=None).border = thin_border
            ws.cell(row=row, column=9, value=device_info.get("url", "")).border = thin_border
            ws.cell(row=row, column=10, value=device_info.get("comments", "")).border = thin_border

            if symbol_type == "TV":
                row += 1
                mount = catalog.get("TV_MOUNT", {})
                for c, v in [(2, None), (3, None), (5, mount.get("device", "")), (6, mount.get("example", "")), (7, None), (8, None), (9, mount.get("url", "")), (10, mount.get("comments", ""))]:
                    ws.cell(row=row, column=c, value=v).border = thin_border
                ws.cell(row=row, column=4, value=count).border = thin_border
                ws.cell(row=row, column=4).alignment = Alignment(horizontal="center")

            first_in_zone = False
            row += 1
        row += 1

    # AV Rack section
    row += 1
    for i, item in enumerate(AV_RACK_ITEMS):
        ws.cell(row=row, column=2, value=None).border = thin_border
        ws.cell(row=row, column=3, value="AV Rack(s)" if i == 0 else None).border = thin_border
        ws.cell(row=row, column=4, value=item["qty"]).border = thin_border
        ws.cell(row=row, column=4).alignment = Alignment(horizontal="center")
        ws.cell(row=row, column=5, value=item["device"]).border = thin_border
        ws.cell(row=row, column=6, value=item["example"]).border = thin_border
        ws.cell(row=row, column=7, value=None).border = thin_border
        ws.cell(row=row, column=8, value=None).border = thin_border
        ws.cell(row=row, column=9, value=item["url"]).border = thin_border
        ws.cell(row=row, column=10, value=item["comments"]).border = thin_border
        row += 1

    row += 1
    for i, item in enumerate(OTHER_ITEMS):
        ws.cell(row=row, column=2, value=None).border = thin_border
        ws.cell(row=row, column=3, value="Other" if i == 0 else None).border = thin_border
        ws.cell(row=row, column=4, value=item["qty"]).border = thin_border
        ws.cell(row=row, column=4).alignment = Alignment(horizontal="center")
        ws.cell(row=row, column=5, value=item["device"]).border = thin_border
        ws.cell(row=row, column=6, value=item["example"]).border = thin_border
        ws.cell(row=row, column=7, value=None).border = thin_border
        ws.cell(row=row, column=8, value=None).border = thin_border
        ws.cell(row=row, column=9, value=item["url"]).border = thin_border
        ws.cell(row=row, column=10, value=item["comments"]).border = thin_border
        row += 1

    wb.save(output_path)
    logger.info("Equipment list saved: %s", output_path)
    return output_path


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m ddi_core.parsers.equipment_list <manifest.json> [output.xlsx]")
        sys.exit(1)

    manifest_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    generate_equipment_list(manifest_path, output_path)
