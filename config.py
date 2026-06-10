"""
DDI Core Configuration

All paths and credentials are resolved from environment variables or explicit arguments.
No hardcoded paths. No company-specific defaults.
"""
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DDIConfig:
    """
    Central configuration for the DDI pipeline.

    All values can be set via:
      1. Constructor arguments (highest priority)
      2. Environment variables (DDI_ prefix)
      3. Sensible defaults where safe (lowest priority)

    Environment variables:
      DDI_DATA_DIR        — Root directory for DDI working data
      DDI_BASELINES_DIR   — Where baselines are stored
      DDI_OUTPUT_DIR      — Where outputs (diffs, equipment lists, manifests) land
      DDI_PRESETS_DIR     — Title block preset JSON files
      DDI_AUTOCAD_PATH    — Path to accoreconsole.exe (CAD processing only)
      DDI_VISION_PROVIDER — Vision provider name (default: "claude")
      DDI_VISION_MODEL    — Vision model identifier
      ANTHROPIC_API_KEY   — API key for Anthropic Claude Vision
    """

    # Directory paths — no defaults that assume a specific machine
    data_dir: Optional[Path] = None
    baselines_dir: Optional[Path] = None
    output_dir: Optional[Path] = None
    presets_dir: Optional[Path] = None

    # CAD processing
    autocad_path: Optional[Path] = None

    # Vision provider
    vision_provider: str = "claude"
    vision_model: str = "claude-sonnet-4-20250514"
    anthropic_api_key: Optional[str] = None

    def __post_init__(self):
        """Resolve from environment variables where constructor args are None."""
        self.data_dir = self._resolve_path("data_dir", "DDI_DATA_DIR")
        self.baselines_dir = self._resolve_path("baselines_dir", "DDI_BASELINES_DIR")
        self.output_dir = self._resolve_path("output_dir", "DDI_OUTPUT_DIR")
        self.presets_dir = self._resolve_path("presets_dir", "DDI_PRESETS_DIR")
        self.autocad_path = self._resolve_path("autocad_path", "DDI_AUTOCAD_PATH")

        self.vision_provider = self.vision_provider or os.environ.get("DDI_VISION_PROVIDER", "claude")
        self.vision_model = self.vision_model or os.environ.get("DDI_VISION_MODEL", "claude-sonnet-4-20250514")
        self.anthropic_api_key = self.anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY")

    def _resolve_path(self, attr: str, env_var: str) -> Optional[Path]:
        """Resolve a path from the instance attribute or environment variable."""
        val = getattr(self, attr)
        if val is not None:
            return Path(val)
        env_val = os.environ.get(env_var)
        if env_val:
            return Path(env_val)
        return None

    def ensure_dirs(self):
        """Create configured directories if they don't exist."""
        for d in [self.data_dir, self.baselines_dir, self.output_dir]:
            if d is not None:
                d.mkdir(parents=True, exist_ok=True)


# Module-level convenience: create a default config from environment
def get_default_config(**overrides) -> DDIConfig:
    """Create a DDIConfig populated from environment variables with optional overrides."""
    return DDIConfig(**overrides)
