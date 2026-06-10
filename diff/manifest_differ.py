"""
DDI Core — Manifest Differ

Compares baseline and revised drawing set manifests to detect sheet-level changes:
added sheets, removed sheets, modified sheets (with symbol count deltas).
"""
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class SheetChange:
    """Represents a change detected in a drawing sheet."""
    sheet_id: str
    change_type: str  # 'added', 'removed', 'modified', 'unchanged'
    baseline_hash: Optional[str] = None
    revised_hash: Optional[str] = None
    baseline_revision: Optional[str] = None
    revised_revision: Optional[str] = None
    symbol_changes: Optional[Dict] = None


class ManifestDiffer:
    """Compare baseline and revised manifests to generate diff reports."""

    def __init__(self, baseline_manifest_path: Path, revised_manifest_path: Path):
        self.baseline_manifest_path = Path(baseline_manifest_path)
        self.revised_manifest_path = Path(revised_manifest_path)

        self.baseline_data = self._load_manifest(self.baseline_manifest_path)
        self.revised_data = self._load_manifest(self.revised_manifest_path)

    def _load_manifest(self, path: Path) -> Dict:
        """Load and validate manifest file."""
        if not path.exists():
            raise FileNotFoundError(f"Manifest not found: {path}")

        with open(path, "r") as f:
            data = json.load(f)

        version = data.get("version")
        if version and version != "1.0":
            raise ValueError(f"Unsupported manifest version: {version}")

        return data

    def compare(self) -> Dict:
        """
        Compare baseline and revised manifests.

        Returns:
            Dict with changes categorized as added/removed/modified/unchanged.
        """
        changes = {"added": [], "removed": [], "modified": [], "unchanged": []}

        baseline_sheets = {
            s["sheet_number"]: s for s in self.baseline_data.get("sheets", [])
        }
        revised_sheets = {
            s["sheet_number"]: s for s in self.revised_data.get("sheets", [])
        }

        for sheet_num, revised_sheet in revised_sheets.items():
            if sheet_num not in baseline_sheets:
                changes["added"].append(SheetChange(
                    sheet_id=sheet_num,
                    change_type="added",
                    revised_hash=revised_sheet.get("file_hash"),
                    symbol_changes=revised_sheet.get("symbol_counts", {}),
                ))
            else:
                baseline_sheet = baseline_sheets[sheet_num]
                if baseline_sheet.get("file_hash") != revised_sheet.get("file_hash"):
                    symbol_changes = self._compare_symbols(
                        baseline_sheet.get("symbol_counts", {}),
                        revised_sheet.get("symbol_counts", {}),
                    )
                    changes["modified"].append(SheetChange(
                        sheet_id=sheet_num,
                        change_type="modified",
                        baseline_hash=baseline_sheet.get("file_hash"),
                        revised_hash=revised_sheet.get("file_hash"),
                        symbol_changes=symbol_changes,
                    ))
                else:
                    changes["unchanged"].append(SheetChange(
                        sheet_id=sheet_num,
                        change_type="unchanged",
                        baseline_hash=baseline_sheet.get("file_hash"),
                        revised_hash=revised_sheet.get("file_hash"),
                    ))

        for sheet_num, baseline_sheet in baseline_sheets.items():
            if sheet_num not in revised_sheets:
                changes["removed"].append(SheetChange(
                    sheet_id=sheet_num,
                    change_type="removed",
                    baseline_hash=baseline_sheet.get("file_hash"),
                    symbol_changes=baseline_sheet.get("symbol_counts", {}),
                ))

        return changes

    def _compare_symbols(self, baseline_symbols: Dict, revised_symbols: Dict) -> Dict:
        """Compare symbol counts between baseline and revised."""
        changes = {}
        all_types = set(baseline_symbols.keys()) | set(revised_symbols.keys())

        for symbol_type in all_types:
            baseline_count = baseline_symbols.get(symbol_type, 0)
            revised_count = revised_symbols.get(symbol_type, 0)
            if baseline_count != revised_count:
                changes[symbol_type] = {
                    "baseline": baseline_count,
                    "revised": revised_count,
                    "delta": revised_count - baseline_count,
                }

        return changes

    def generate_report(self, changes: Dict, output_dir: Path) -> Tuple[Path, Path]:
        """
        Generate text and JSON diff reports.

        Returns:
            Tuple of (text_report_path, json_report_path).
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Text report
        text_path = output_dir / f"diff_report_{timestamp}.txt"
        with open(text_path, "w", encoding="utf-8") as f:
            f.write("=" * 80 + "\n")
            f.write("DDI DIFF REPORT\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Baseline: {self.baseline_manifest_path.name}\n")
            f.write(f"Revised:  {self.revised_manifest_path.name}\n")
            f.write(f"Generated: {datetime.now().isoformat()}\n\n")
            f.write("-" * 80 + "\nSUMMARY\n" + "-" * 80 + "\n")
            f.write(f"Added sheets:     {len(changes['added'])}\n")
            f.write(f"Removed sheets:   {len(changes['removed'])}\n")
            f.write(f"Modified sheets:  {len(changes['modified'])}\n")
            f.write(f"Unchanged sheets: {len(changes['unchanged'])}\n\n")

            for section, label in [("added", "ADDED"), ("removed", "REMOVED"), ("modified", "MODIFIED")]:
                if changes[section]:
                    f.write("-" * 80 + f"\n{label} SHEETS\n" + "-" * 80 + "\n")
                    for change in changes[section]:
                        f.write(f"\n  {change.sheet_id}\n")
                        if change.symbol_changes:
                            for sym, delta in change.symbol_changes.items():
                                if isinstance(delta, dict):
                                    f.write(f"    {sym}: {delta['baseline']} -> {delta['revised']} ({delta['delta']:+d})\n")
                                else:
                                    f.write(f"    {sym}: {delta}\n")

        # JSON report
        json_path = output_dir / f"diff_report_{timestamp}.json"
        json_data = {
            "baseline_manifest": str(self.baseline_manifest_path),
            "revised_manifest": str(self.revised_manifest_path),
            "generated_at": datetime.now().isoformat(),
            "summary": {k: len(v) for k, v in changes.items()},
            "changes": {
                k: [self._change_to_dict(c) for c in v] for k, v in changes.items()
            },
        }
        with open(json_path, "w") as f:
            json.dump(json_data, f, indent=2)

        return text_path, json_path

    @staticmethod
    def _change_to_dict(change: SheetChange) -> Dict:
        """Convert SheetChange to JSON-serializable dictionary."""
        return {
            "sheet_id": change.sheet_id,
            "change_type": change.change_type,
            "baseline_hash": change.baseline_hash,
            "revised_hash": change.revised_hash,
            "symbol_changes": change.symbol_changes,
        }
