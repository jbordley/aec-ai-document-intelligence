"""
DDI Core — Baseline Manager

Manages baseline lifecycle for architect and design manifests:
- Init: First manifest becomes baseline
- Rotate: Archive old baseline, diff, promote new, generate equipment list
- Query: Find current baseline for a sheet

All paths are passed as arguments — no hardcoded directories.

Folder structure:
    baselines/
      AV-300_AMENITY_architect_baseline.json   <- current architect baseline
      AV-300_AMENITY_design_baseline.json      <- current design baseline
      zones.json                                  <- zone name mapping
      archive/
        AV-300_AMENITY_architect_2026-01-15.json
        diff_AV-300_AMENITY_architect_2026-01-15_vs_2026-02-06.json
"""
import json
import logging
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

from ddi_core.diff.diff_engine import generate_diff, load_manifest, save_diff

logger = logging.getLogger(__name__)


def get_sheet_name(manifest_path) -> str:
    """Extract sheet name from manifest filename."""
    stem = Path(manifest_path).stem
    if stem.endswith("_manifest"):
        stem = stem[:-9]
    return stem


def get_baseline_path(sheet_name: str, baselines_dir, baseline_type: str) -> Path:
    """Get the expected path for a current baseline."""
    return Path(baselines_dir) / f"{sheet_name}_{baseline_type}_baseline.json"


def get_archive_dir(baselines_dir) -> Path:
    """Get or create the archive directory."""
    archive = Path(baselines_dir) / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    return archive


def find_current_baseline(
    sheet_name: str, baselines_dir, baseline_type: str
) -> Optional[Path]:
    """Find the current baseline for a sheet, if it exists."""
    baseline_path = get_baseline_path(sheet_name, baselines_dir, baseline_type)
    if baseline_path.exists():
        return baseline_path
    return None


def init_baseline(manifest_path, baselines_dir, baseline_type: str = "architect") -> Optional[Path]:
    """
    Initialize a baseline from a manifest (first ingestion).

    Args:
        manifest_path: Path to the new manifest JSON.
        baselines_dir: Path to the baselines directory.
        baseline_type: 'architect' or 'design'.

    Returns:
        Path to the new baseline file, or None if already exists.
    """
    manifest_path = Path(manifest_path)
    baselines_dir = Path(baselines_dir)
    baselines_dir.mkdir(parents=True, exist_ok=True)

    sheet_name = get_sheet_name(manifest_path)
    baseline_path = get_baseline_path(sheet_name, baselines_dir, baseline_type)

    if baseline_path.exists():
        logger.warning("Baseline already exists: %s — use rotate instead", baseline_path.name)
        return None

    shutil.copy2(str(manifest_path), str(baseline_path))
    logger.info("Baseline created: %s (type=%s, sheet=%s)", baseline_path.name, baseline_type, sheet_name)
    return baseline_path


def rotate_baseline(
    new_manifest_path,
    baselines_dir,
    baseline_type: str = "design",
    run_diff: bool = True,
) -> Dict:
    """
    Rotate a baseline: archive old, diff, promote new.

    Args:
        new_manifest_path: Path to the new manifest JSON.
        baselines_dir: Path to the baselines directory.
        baseline_type: 'architect' or 'design'.
        run_diff: Whether to generate a diff report.

    Returns:
        Dict with paths to all generated files.
    """
    new_manifest_path = Path(new_manifest_path)
    baselines_dir = Path(baselines_dir)
    archive_dir = get_archive_dir(baselines_dir)

    sheet_name = get_sheet_name(new_manifest_path)
    current_baseline = find_current_baseline(sheet_name, baselines_dir, baseline_type)
    today = datetime.now().strftime("%Y-%m-%d")

    result = {
        "sheet": sheet_name,
        "type": baseline_type,
        "archived": None,
        "diff": None,
        "new_baseline": None,
    }

    # No existing baseline — initialize
    if current_baseline is None:
        logger.info("No existing %s baseline for %s — initializing", baseline_type, sheet_name)
        new_baseline = init_baseline(new_manifest_path, baselines_dir, baseline_type)
        result["new_baseline"] = str(new_baseline) if new_baseline else None
        return result

    # Archive current baseline
    archive_name = f"{sheet_name}_{baseline_type}_{today}.json"
    archive_path = archive_dir / archive_name
    if archive_path.exists():
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        archive_name = f"{sheet_name}_{baseline_type}_{timestamp}.json"
        archive_path = archive_dir / archive_name

    shutil.copy2(str(current_baseline), str(archive_path))
    logger.info("Archived: %s", archive_name)
    result["archived"] = str(archive_path)

    # Run diff
    if run_diff:
        try:
            old_data = load_manifest(current_baseline)
            new_data = load_manifest(new_manifest_path)
            diff = generate_diff(old_data, new_data)

            diff_name = f"diff_{sheet_name}_{baseline_type}_{today}.json"
            diff_path = archive_dir / diff_name
            if diff_path.exists():
                timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
                diff_name = f"diff_{sheet_name}_{baseline_type}_{timestamp}.json"
                diff_path = archive_dir / diff_name

            save_diff(diff, diff_path)
            result["diff"] = str(diff_path)
        except Exception as e:
            logger.error("Diff failed: %s", e)

    # Promote new manifest as baseline
    baseline_path = get_baseline_path(sheet_name, baselines_dir, baseline_type)
    shutil.copy2(str(new_manifest_path), str(baseline_path))
    logger.info("New baseline: %s", baseline_path.name)
    result["new_baseline"] = str(baseline_path)

    return result


def on_ingestion_complete(manifest_path, baselines_dir) -> Dict:
    """
    Pipeline hook: called after architect drawings are processed.
    Auto-detects init vs rotate.
    """
    sheet_name = get_sheet_name(manifest_path)
    existing = find_current_baseline(sheet_name, baselines_dir, "architect")

    if existing:
        logger.info("Architect revision detected for %s", sheet_name)
        return rotate_baseline(manifest_path, baselines_dir, "architect", run_diff=True)
    else:
        logger.info("First architect ingestion for %s", sheet_name)
        baseline = init_baseline(manifest_path, baselines_dir, "architect")
        return {"new_baseline": str(baseline) if baseline else None}


def on_design_complete(manifest_path, baselines_dir) -> Dict:
    """
    Pipeline hook: called after design drawings are processed.
    Diffs against architect baseline if available, then rotates design baseline.
    """
    sheet_name = get_sheet_name(manifest_path)
    results = {}

    # Diff against architect baseline
    arch_baseline = find_current_baseline(sheet_name, baselines_dir, "architect")
    if arch_baseline:
        logger.info("Comparing design vs architect baseline...")
        try:
            archive_dir = get_archive_dir(baselines_dir)
            today = datetime.now().strftime("%Y-%m-%d")
            old_data = load_manifest(arch_baseline)
            new_data = load_manifest(manifest_path)
            diff = generate_diff(old_data, new_data)
            diff_path = archive_dir / f"diff_{sheet_name}_design_vs_architect_{today}.json"
            save_diff(diff, diff_path)
        except Exception as e:
            logger.error("Design vs architect diff failed: %s", e)

    # Rotate design baseline
    existing = find_current_baseline(sheet_name, baselines_dir, "design")
    if existing:
        results = rotate_baseline(manifest_path, baselines_dir, "design", run_diff=True)
    else:
        baseline = init_baseline(manifest_path, baselines_dir, "design")
        results = {"new_baseline": str(baseline) if baseline else None}

    return results


def show_status(sheet_name: str, baselines_dir):
    """Print current baseline status for a sheet."""
    baselines_dir = Path(baselines_dir)

    print(f"\n{'=' * 60}")
    print(f"BASELINE STATUS: {sheet_name}")
    print(f"{'=' * 60}")

    for btype in ["architect", "design"]:
        baseline = find_current_baseline(sheet_name, baselines_dir, btype)
        if baseline:
            stat = baseline.stat()
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            with open(baseline, "r") as f:
                manifest = json.load(f)
            equipment = manifest.get("equipment", {})
            symbol_count = equipment.get("symbol_count", sum(equipment.get("totals", {}).values(), 0))
            zones = len(equipment.get("by_zone", {}))
            print(f"\n  [{btype.upper()}]")
            print(f"    File: {baseline.name}")
            print(f"    Modified: {modified}")
            print(f"    Symbols: {symbol_count}")
            print(f"    Zones: {zones}")
        else:
            print(f"\n  [{btype.upper()}]")
            print(f"    No baseline found")

    archive_dir = baselines_dir / "archive"
    if archive_dir.exists():
        archives = sorted(archive_dir.glob(f"{sheet_name}_*.json"))
        diffs = sorted(archive_dir.glob(f"diff_{sheet_name}_*.json"))
        if archives or diffs:
            print(f"\n  [ARCHIVE]")
            for a in archives:
                print(f"    {a.name}")
            for d in diffs:
                print(f"    {d.name}")
    print(f"{'=' * 60}")


def show_history(sheet_name: str, baselines_dir):
    """Print revision history for a sheet."""
    baselines_dir = Path(baselines_dir)
    archive_dir = baselines_dir / "archive"

    print(f"\n{'=' * 60}")
    print(f"REVISION HISTORY: {sheet_name}")
    print(f"{'=' * 60}")

    if not archive_dir.exists():
        print("  No archive found")
        return

    all_files = sorted(archive_dir.glob(f"*{sheet_name}*"), key=lambda f: f.name)
    if not all_files:
        print(f"  No history for {sheet_name}")
        return

    for f in all_files:
        stat = f.stat()
        modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        size_kb = stat.st_size / 1024
        prefix = "  [DIFF]    " if f.name.startswith("diff_") else "  [BASELINE]"
        print(f"{prefix} {f.name}  ({size_kb:.1f} KB, {modified})")

    print(f"\n  [CURRENT]")
    for btype in ["architect", "design"]:
        baseline = find_current_baseline(sheet_name, baselines_dir, btype)
        if baseline:
            print(f"    {btype}: {baseline.name}")

    print(f"{'=' * 60}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("DDI Baseline Manager")
        print()
        print("Usage:")
        print("  python -m ddi_core.baseline.manager init <manifest.json> <baselines_dir> [--type architect|design]")
        print("  python -m ddi_core.baseline.manager rotate <manifest.json> <baselines_dir> [--type design]")
        print("  python -m ddi_core.baseline.manager ingest <manifest.json> <baselines_dir>")
        print("  python -m ddi_core.baseline.manager design <manifest.json> <baselines_dir>")
        print("  python -m ddi_core.baseline.manager status <sheet_name> <baselines_dir>")
        print("  python -m ddi_core.baseline.manager history <sheet_name> <baselines_dir>")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command in ("init", "rotate") and len(sys.argv) >= 4:
        btype = "architect" if command == "init" else "design"
        if "--type" in sys.argv:
            idx = sys.argv.index("--type")
            btype = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else btype

        if command == "init":
            init_baseline(sys.argv[2], sys.argv[3], btype)
        else:
            rotate_baseline(sys.argv[2], sys.argv[3], btype)

    elif command == "ingest" and len(sys.argv) >= 4:
        on_ingestion_complete(sys.argv[2], sys.argv[3])

    elif command == "design" and len(sys.argv) >= 4:
        on_design_complete(sys.argv[2], sys.argv[3])

    elif command == "status" and len(sys.argv) >= 4:
        show_status(sys.argv[2], sys.argv[3])

    elif command == "history" and len(sys.argv) >= 4:
        show_history(sys.argv[2], sys.argv[3])

    else:
        print(f"Unknown command or missing args: {command}")
        sys.exit(1)
