"""
DDI Core — Symbol Library

Comprehensive catalog of construction drawing symbols organized by discipline.
Extracted from standard AEC symbol legend sheets covering Audio-Visual (AV),
Network Infrastructure (NET), and Access Control (AC) disciplines.

Each symbol entry maps block names and text aliases used across different
architect and engineering firms.
"""

SYMBOL_LIBRARY = {
    "AV": {
        "speakers": {
            "ceiling": [
                "AV-SPEAKER_CEILING",
                "AV-SPEAKER-CEILING-2ftX2ft",
                "AV-SURROUND_SOUND-CEILING",
                "AV-SUBWOOFER-CEILING",
            ],
            "wall": [
                "AV-SPEAKER-WALL",
                "AV-SURROUND_SOUND-WALL",
                "AV-SUBWOOFER-WALL",
            ],
            "surface": [
                "AV-SPEAKER-SURFACE",
                "AV-SPEAKER-JAMES",
            ],
            "landscape": [
                "AV-SPEAKER-LANDSCAPE",
                "AV-SPEAKER-PENDANT",
            ],
            "soundbar": ["AV-SOUNDBAR"],
        },
        "displays": {
            "tv": [
                "AV-TV",
                "AV-TV_FRAME",
                '55"A',
                '85" FRAME TV',
                '100" TV',
            ],
            "projector": [
                "AV-PROJECTOR",
                "PROJECTION SCREEN",
            ],
        },
        "control": {
            "keypad": ["AV-TV_KEYPAD"],
            "touchpanel": ["AV-TP"],
        },
        "infrastructure": {
            "amp": ["AV-AMP-CHANNELS"],
            "junction_box": ["J-BOX", "J-BOX-FLOOR"],
            "poke_through": ["AV-POKETHROUGH"],
            "hdmi": ["AV-HDMI-PLN", "HDMI"],
            "usb": ["USB C"],
        },
    },
    "NET": {
        "waps": {
            "ceiling": ["NET-WAP", "WIRELESS ACCESS POINT CEILING"],
            "exterior": ["WAP EXT", "WIRELESS ACCESS POINT EXTERIOR"],
        },
        "drops": {
            "wall": ["DATA (WALL)", "PHONE-DATA"],
            "floor": ["DATA (FLOOR)", "DATA-FLOOR"],
            "ceiling": ["DATA (CEILING)", "DATA-CEILING"],
            "coax": ["COAX / DATA (WALL)", "PHONE-DATA COAX"],
            "tv_outlet": ["TV_OUTLET-WALL"],
        },
        "distribution": {
            "adp": ["NET-ADP-PLN", "APARTMENT DISTRIBUTION PANEL"],
            "mdf": ["MDF RACK", "NETWORK EQUIP"],
            "idf": ["IDF"],
            "rack_4post": ["NET-4-POST_RACK_PLN", "4-POST RACK", "AV RACK 4 POST RACK"],
            "rack_2post": ["NET-2-POST_RACK", "NETWORK 2-POST RACK"],
        },
        "infrastructure": {
            "pullbox": ["NET-PULLBOX", "PULLBOX 36 X 24", "PULLBOX (NETWORKING)"],
            "hatch": ['HATCH 24" X 24"', "HATCH_24X24"],
            "conduit_sleeve": ["NET-CONDUIT-SLEEVES", "CONDUIT SLEEVE(S)"],
            "conduit_riser": ["NET-CONDUIT-RISER", "CONDUIT RISER(S)"],
        },
    },
    "AC": {
        "cctv": {
            "dome_90": ["CAM-DOME_90", "DOME OR TURRET 90\u00b0"],
            "dome_180": ["CAM-DOME_180", "DOME OR TURRET 180\u00b0"],
            "dome_270": ["CAM-DOME_270", "DOME 270\u00b0"],
            "dome_360": ["CAM-DOME_360", "DOME 360\u00b0"],
            "dome_prewire": ["CAM-DOME_PREWIRE", "DOME OR TURRET PREWIRE"],
            "lpr": ["CAM-LPR", "HIGH SPEED LICENSE PLATE (LPR) CAMERA"],
        },
        "access_control": {
            "panel": ["AC-ACCESS_CONTROL_PANEL", "ACCESS CONTROL PANEL", "ACP"],
            "card_reader": ["AC-CARD-READER", "CARD READER", "CR"],
            "card_reader_keypad": [
                "AC-CARD-READER-w-KEYPAD",
                "CARD READER W/ KEYPAD",
                "CRDRKP",
            ],
            "door_release": ["AC-DOOR-RELEASE", "DOOR RELEASE"],
            "door_position_switch": [
                "AC-DOOR_POSITION_SWITCH",
                "DOOR POSITION SWITCH",
                "DPS",
            ],
            "overhead_door": [
                "AC-OVERHEAD_DOOR_CONTROL",
                "DOOR POSITION SWITCH (OVERHEAD DOOR)",
                "ODPS",
            ],
            "delayed_egress": ["AC-DELAYED_EGRESS", "DELAYED EGRESS SIREN"],
        },
        "vehicle": {
            "vds": ["AC-VDS", "VEHICLE DETECTION SYSTEM", "VDS"],
            "rfid": ["AC-RFID", "VEHICULAR ACCESS - LONG RANGE RFID"],
            "guest_entry": ["AC-GUEST_ENTRY", "GUEST ENTRY", "GUEST ENTRY CPM"],
        },
        "security": {
            "knoxbox_fire": [
                "AC-KNOXBOX_FIRST_RESPONDER",
                "KNOXBOX - FIRST RESPONDER",
                "KB-FR",
            ],
            "knoxbox_postal": [
                "AC-KNOWBOX-POSTAL",
                "KNOXBOX - POSTAL SERVICE",
                "KB-PS",
            ],
            "concierge": ["AC-CONCIERGE_DESK", "CONCIERGE DESK", "CD"],
        },
        "intrusion": {
            "panel": ["INT-ALARM_PANEL", "INTRUSION ALARM - PANEL", "I-AP"],
            "door_contact": ["INT-DOOR_CONTACT", "INTRUSION DOOR CONTACT", "I-DC"],
            "window_contact": ["INT-WINDOW_CONTACT", "INTRUSION WINDOW CONTACT", "I-WC"],
            "glass_break": [
                "INT-ALARM_GLASS_BREAK",
                "INTRUSION ALARM - GLASS BREAK",
                "I-GB",
            ],
            "panic_button": [
                "INT-ALARM_PANIC_BUTTON",
                "INTRUSION ALARM - PANIC BUTTON",
                "I-PB",
            ],
            "motion_detector": ["INT-MOTION_DETECTOR", "MOTION DETECTOR", "MD"],
        },
    },
}


# Symbols that rotate with room orientation
ROTATABLE_SYMBOLS = {
    "AV": ["AV-TV", "AV-TV_FRAME", "AV-TV_KEYPAD", "AV-TP"],
    "AC": ["AC-CARD-READER", "AC-GUEST_ENTRY"],
    "NET": [],
}

# Symbols that appear in multiples (need counting)
COUNT_SYMBOLS = [
    "speakers", "waps", "cctv", "card_reader", "keypads",
    "touchpanels", "network_drops", "displays",
]

# Symbols that are typically singular per sheet (detect presence only)
PRESENCE_SYMBOLS = [
    "mdf", "idf", "access_control_panel", "vehicle_gates",
]


def get_symbol_aliases(
    discipline: str, symbol_category: str, symbol_type: str = None
):
    """
    Get all possible text aliases for a symbol.

    Args:
        discipline: "AV", "NET", or "AC"
        symbol_category: e.g., "speakers", "waps", "cctv"
        symbol_type: Optional specific sub-type, e.g., "ceiling", "wall"

    Returns:
        List of text strings that represent this symbol on drawings.
    """
    try:
        category_data = SYMBOL_LIBRARY[discipline][symbol_category]

        if symbol_type and isinstance(category_data, dict):
            return category_data.get(symbol_type, [])
        elif isinstance(category_data, dict):
            aliases = []
            for type_list in category_data.values():
                aliases.extend(type_list)
            return aliases
        else:
            return category_data
    except KeyError:
        return []


def is_rotatable(block_name: str) -> bool:
    """Check if a symbol typically rotates with room orientation."""
    for _discipline, symbols in ROTATABLE_SYMBOLS.items():
        if any(symbol in block_name for symbol in symbols):
            return True
    return False
