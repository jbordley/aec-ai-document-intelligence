"""
DDI Core — Diff Engine

Compares two manifests (baseline vs revised) and reports:
- Equipment changes (added, removed, count changes)
- Layer changes
- Zone changes
- Severity scoring

Supports both architect baselines and design sheets.
"""
import json
import logging
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import Dict

logger = logging.getLogger(__name__)


def load_manifest(path) -> Dict:
    """Load manifest from JSON file."""
    with open(path, "r") as f:
        return json.load(f)


def compare_equipment(old_equip: Dict, new_equip: Dict) -> Dict:
    """Compare equipment counts between two manifests."""
    changes = {"added": {}, "removed": {}, "changed": {}, "unchanged": {}}

    old_by_type = old_equip.get("by_type", old_equip.get("totals", {}))
    new_by_type = new_equip.get("by_type", new_equip.get("totals", {}))
    all_types = set(old_by_type.keys()) | set(new_by_type.keys())

    for symbol_type in all_types:
        old_count = old_by_type.get(symbol_type, 0)
        new_count = new_by_type.get(symbol_type, 0)

        if old_count == 0 and new_count > 0:
            changes["added"][symbol_type] = new_count
        elif old_count > 0 and new_count == 0:
            changes["removed"][symbol_type] = old_count
        elif old_count != new_count:
            changes["changed"][symbol_type] = {
                "old": old_count,
                "new": new_count,
                "delta": new_count - old_count,
            }
        else:
            changes["unchanged"][symbol_type] = old_count

    return changes


def compare_zones(old_equip: Dict, new_equip: Dict) -> Dict:
    """Compare equipment by zone."""
    changes = {"added_zones": [], "removed_zones": [], "changed_zones": {}}

    old_by_zone = old_equip.get("by_zone", {})
    new_by_zone = new_equip.get("by_zone", {})

    old_zones = set(old_by_zone.keys())
    new_zones = set(new_by_zone.keys())

    changes["added_zones"] = list(new_zones - old_zones)
    changes["removed_zones"] = list(old_zones - new_zones)

    for zone in old_zones & new_zones:
        old_counts = old_by_zone[zone]
        new_counts = new_by_zone[zone]

        if old_counts != new_counts:
            zone_changes = {}
            all_types = set(old_counts.keys()) | set(new_counts.keys())

            for symbol_type in all_types:
                old_val = old_counts.get(symbol_type, 0)
                new_val = new_counts.get(symbol_type, 0)
                if old_val != new_val:
                    zone_changes[symbol_type] = {
                        "old": old_val,
                        "new": new_val,
                        "delta": new_val - old_val,
                    }

            if zone_changes:
                changes["changed_zones"][zone] = zone_changes

    return changes


def compare_layers(old_manifest: Dict, new_manifest: Dict) -> Dict:
    """Compare layers between manifests."""
    old_layers = {l["name"]: l for l in old_manifest.get("layers", [])}
    new_layers = {l["name"]: l for l in new_manifest.get("layers", [])}

    old_names = set(old_layers.keys())
    new_names = set(new_layers.keys())

    changes = {
        "added": list(new_names - old_names),
        "removed": list(old_names - new_names),
        "modified": [],
    }

    for name in old_names & new_names:
        if old_layers[name] != new_layers[name]:
            changes["modified"].append({
                "name": name,
                "old": old_layers[name],
                "new": new_layers[name],
            })

    return changes


def calculate_severity(equipment_changes: Dict, zone_changes: Dict, layer_changes: Dict) -> Dict:
    """Calculate change severity score."""
    score = 0
    reasons = []

    added_count = sum(equipment_changes["added"].values())
    removed_count = sum(equipment_changes["removed"].values())
    changed_items = len(equipment_changes["changed"])

    if added_count > 0:
        score += added_count * 10
        reasons.append(f"+{added_count} new equipment")

    if removed_count > 0:
        score += removed_count * 15
        reasons.append(f"-{removed_count} removed equipment")

    if changed_items > 0:
        total_delta = sum(abs(c["delta"]) for c in equipment_changes["changed"].values())
        score += total_delta * 5
        reasons.append(f"{changed_items} types with count changes")

    if zone_changes["added_zones"]:
        score += len(zone_changes["added_zones"]) * 20
        reasons.append(f"+{len(zone_changes['added_zones'])} new zones")

    if zone_changes["removed_zones"]:
        score += len(zone_changes["removed_zones"]) * 25
        reasons.append(f"-{len(zone_changes['removed_zones'])} removed zones")

    if layer_changes["added"]:
        score += len(layer_changes["added"]) * 2
    if layer_changes["removed"]:
        score += len(layer_changes["removed"]) * 3

    if score == 0:
        severity = "NO_CHANGE"
    elif score < 20:
        severity = "MINOR"
    elif score < 50:
        severity = "MODERATE"
    else:
        severity = "MAJOR"

    return {"level": severity, "score": score, "reasons": reasons}


def generate_diff(old_manifest: Dict, new_manifest: Dict) -> Dict:
    """Generate complete diff between two manifests."""
    diff = {
        "generated_at": datetime.now().isoformat(),
        "baseline": {
            "file": old_manifest.get("file", "unknown"),
            "extracted_at": old_manifest.get("extracted_at", "unknown"),
            "discipline": old_manifest.get("discipline", "unknown"),
        },
        "new": {
            "file": new_manifest.get("file", "unknown"),
            "extracted_at": new_manifest.get("extracted_at", "unknown"),
            "discipline": new_manifest.get("discipline", "unknown"),
        },
    }

    old_equip = old_manifest.get("equipment", {})
    new_equip = new_manifest.get("equipment", {})

    diff["equipment_changes"] = compare_equipment(old_equip, new_equip)
    diff["zone_changes"] = compare_zones(old_equip, new_equip)
    diff["layer_changes"] = compare_layers(old_manifest, new_manifest)

    old_total = (
        old_manifest.get("summary", {}).get("total_equipment", 0)
        or old_equip.get("symbol_count", 0)
        or sum(old_equip.get("totals", {}).values(), 0)
    )
    new_total = (
        new_manifest.get("summary", {}).get("total_equipment", 0)
        or new_equip.get("symbol_count", 0)
        or sum(new_equip.get("totals", {}).values(), 0)
    )

    diff["totals"] = {"old": old_total, "new": new_total, "delta": new_total - old_total}
    diff["severity"] = calculate_severity(
        diff["equipment_changes"], diff["zone_changes"], diff["layer_changes"]
    )

    return diff


def print_diff_report(diff: Dict):
    """Print human-readable diff report."""
    print("=" * 70)
    print("DDI CHANGE REPORT")
    print("=" * 70)
    print(f"Generated: {diff['generated_at']}")
    print(f"\nBaseline: {diff['baseline']['file']}")
    print(f"New:      {diff['new']['file']}")
    print(f"Discipline: {diff['baseline']['discipline']}")

    severity = diff["severity"]
    print(f"\n{'=' * 70}")
    print(f"SEVERITY: {severity['level']} (score: {severity['score']})")
    for reason in severity.get("reasons", []):
        print(f"  - {reason}")
    print("=" * 70)

    totals = diff["totals"]
    delta_str = f"+{totals['delta']}" if totals["delta"] > 0 else str(totals["delta"])
    print(f"\nTotal Equipment: {totals['old']} -> {totals['new']} ({delta_str})")

    equip = diff["equipment_changes"]
    if equip["added"]:
        print("\n[+] ADDED EQUIPMENT:")
        for sym, count in equip["added"].items():
            print(f"  + {sym}: {count}")

    if equip["removed"]:
        print("\n[-] REMOVED EQUIPMENT:")
        for sym, count in equip["removed"].items():
            print(f"  - {sym}: {count}")

    if equip["changed"]:
        print("\n[~] COUNT CHANGES:")
        for sym, change in equip["changed"].items():
            d = change["delta"]
            ds = f"+{d}" if d > 0 else str(d)
            print(f"  ~ {sym}: {change['old']} -> {change['new']} ({ds})")

    zones = diff["zone_changes"]
    if zones["added_zones"]:
        print("\n[Z+] NEW ZONES:")
        for z in zones["added_zones"]:
            print(f"  + {z}")

    if zones["removed_zones"]:
        print("\n[Z-] REMOVED ZONES:")
        for z in zones["removed_zones"]:
            print(f"  - {z}")

    if zones["changed_zones"]:
        print("\n[Z~] ZONE CHANGES:")
        for zone, changes in zones["changed_zones"].items():
            print(f"\n  {zone}:")
            for sym, change in changes.items():
                d = change["delta"]
                ds = f"+{d}" if d > 0 else str(d)
                print(f"    {sym}: {change['old']} -> {change['new']} ({ds})")

    layers = diff["layer_changes"]
    layer_parts = []
    if layers["added"]:
        layer_parts.append(f"+{len(layers['added'])} added")
    if layers["removed"]:
        layer_parts.append(f"-{len(layers['removed'])} removed")
    if layers["modified"]:
        layer_parts.append(f"~{len(layers['modified'])} modified")
    if layer_parts:
        print(f"\n[L] LAYERS: {', '.join(layer_parts)}")

    if severity["level"] == "NO_CHANGE":
        print("\n[OK] No changes detected between baseline and new revision.")

    print("\n" + "=" * 70)


def save_diff(diff: Dict, output_path):
    """Save diff to JSON file."""
    with open(output_path, "w") as f:
        json.dump(diff, f, indent=2)
    logger.info("Diff saved: %s", output_path)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python -m ddi_core.diff.diff_engine <baseline.json> <new.json> [output_dir]")
        sys.exit(1)

    baseline = load_manifest(sys.argv[1])
    new = load_manifest(sys.argv[2])
    output_dir = sys.argv[3] if len(sys.argv) > 3 else "."

    diff = generate_diff(baseline, new)
    print_diff_report(diff)

    baseline_name = Path(sys.argv[1]).stem.replace("_manifest", "")
    new_name = Path(sys.argv[2]).stem.replace("_manifest", "")
    output_path = Path(output_dir) / f"diff_{baseline_name}_vs_{new_name}.json"
    save_diff(diff, output_path)
