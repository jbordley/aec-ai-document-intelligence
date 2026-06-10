"""
DDI Core — Vision Results Reader

Load and display vision analysis results from JSON files.
"""
import json
import logging
from pathlib import Path
from typing import Dict

logger = logging.getLogger(__name__)


def load_vision_results(path: Path) -> Dict:
    """Load vision analysis results from JSON."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data.get("schema_version") == "1.0", "Unsupported schema version"
    assert "results" in data, "Missing 'results' key in vision data"

    return data


def print_symbol_counts(vision_data: Dict):
    """Print symbol counts from vision analysis results."""
    print(f"[DIFF] Vision job: {vision_data.get('job_id', 'unknown')}")

    for sheet in vision_data["results"]:
        print(f"\nSheet: {sheet['sheet_id']}")
        for symbol, values in sheet["symbols"].items():
            print(
                f"  {symbol}: {values['count']} "
                f"(avg confidence {values['avg_confidence']})"
            )
