# Document Design Intelligence (DDI)

**Automated Construction Drawing Analysis Pipeline**

DDI is a modular Python toolkit that analyzes construction drawings (DXF, DWG, PDF) to extract equipment counts, detect changes between revisions, and generate structured reports. Built for AEC firms that need to track what's on their drawings without manual counting.

## Why this exists

Construction drawings change constantly. Every revision means someone manually recounting equipment, comparing it against the last version, and flagging what moved. On a large project that's hours of tedious, error-prone work per revision cycle, and the errors are expensive when they reach procurement.

DDI automates the count-and-compare. It reads the drawings, extracts equipment by type and zone, diffs each revision against a tracked baseline, and scores how significant the change is. What took hours of manual checking runs in a deterministic pass, with AI used only where deterministic methods can't answer.

That last point is the design principle: cheap, reliable text matching does the work; Vision AI is the optional fallback, not the engine. The result is faster revision cycles without trusting a black box to count for you.

## What It Does

DDI takes construction drawings as input and produces structured data:

- **Symbol Detection** — Identifies AV, network, and access control equipment on floor plans using deterministic text matching and optional Vision AI
- **Manifest Generation** — Extracts equipment counts by type and zone from DXF files into JSON manifests
- **Revision Diffing** — Compares baseline vs revised drawings and reports what changed, with severity scoring
- **Baseline Management** — Tracks drawing revisions over time with automatic archiving and diff generation
- **Equipment Lists** — Generates Excel equipment schedules from manifests
- **Title Block Parsing** — Extracts project metadata from drawing title blocks using coordinate presets

## Architecture

```
ddi_core/
  vision/          # Image analysis — symbol detection, color zones, Vision API
  cad/             # CAD file processing — DXF manifest extraction, PDF conversion
  diff/            # Change detection — manifest comparison, severity scoring
  baseline/        # Revision tracking — init, rotate, archive, diff
  parsers/         # Data extraction — title blocks, equipment lists
  models/          # Shared types — Manifest, SheetClassification, Discipline
  config.py        # Environment-based configuration (no hardcoded paths)
```

## Quick Start

```bash
pip install -e .
```

Set your environment (copy `.env.example` to `.env`):
```bash
cp .env.example .env
# Edit .env with your ANTHROPIC_API_KEY and directory paths
```

### Extract a manifest from DXF
```python
from ddi_core.cad import extract_manifest, save_manifest

manifest = extract_manifest("AV-300_AMENITY.dxf")
save_manifest(manifest, "AV-300_manifest.json")
```

### Detect symbols in a PDF
```python
from ddi_core.vision import SymbolDetector

detector = SymbolDetector()
result = detector.detect_symbols("AV-101.pdf", "AV-101", "FIRST FLOOR PLAN")
print(f"Found {len(result['symbols'])} symbol categories")
```

### Diff two manifests
```python
from ddi_core.diff import generate_diff, print_diff_report, load_manifest

baseline = load_manifest("baseline_AV-300.json")
revised = load_manifest("revised_AV-300.json")
diff = generate_diff(baseline, revised)
print_diff_report(diff)
# Output: SEVERITY: MODERATE (score: 35) — +3 new equipment, 2 types with count changes
```

### Manage baselines
```python
from ddi_core.baseline import on_ingestion_complete, on_design_complete

# First architect drawing — creates baseline
on_ingestion_complete("AV-300_manifest.json", "./baselines")

# Revised drawing — archives old, diffs, promotes new
on_ingestion_complete("AV-300_manifest_rev2.json", "./baselines")
```

### Generate equipment list
```python
from ddi_core.parsers import generate_equipment_list

generate_equipment_list("AV-300_manifest.json", "equipment_schedule.xlsx")
```

## Supported Disciplines

| Code | Discipline | Symbols Detected |
|------|-----------|-----------------|
| AV | Audio-Visual | Speakers, TVs, touchpanels, amplifiers, keypads |
| NET | Network/IT | WAPs, IDFs/MDFs, data jacks, racks, conduit |
| AC | Access Control | Cameras, card readers, DPS, REX, VDS, intrusion |
| ARCH | Architectural | Baseline geometry only (no equipment symbols) |

## Configuration

All configuration is via environment variables or the `DDIConfig` class — no hardcoded paths:

```python
from ddi_core.config import DDIConfig

config = DDIConfig(
    data_dir="/my/project/data",
    baselines_dir="/my/project/baselines",
    anthropic_api_key="sk-ant-...",
)
```

See `.env.example` for the full list of environment variables.

## Integration

DDI Core is the portable engine. To integrate with your firm's project management, file storage, or task tracking systems, build an integration layer on top:

```python
from ddi_core.cad import extract_manifest
from ddi_core.baseline import on_ingestion_complete

# Your integration code
manifest = extract_manifest(dxf_from_your_system)
on_ingestion_complete(manifest_path, your_baselines_dir)
# Push results to your PM tool, SharePoint, etc.
```

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
mypy ddi_core/
```

## License

MIT License. See LICENSE for terms.
