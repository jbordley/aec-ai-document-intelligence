"""
DDI Core — Abstract Vision Interface

Defines the contract for vision analysis providers. Implement this ABC
to add support for new vision APIs (Claude, OpenAI, Gemini, local models, etc.).
"""
from abc import ABC, abstractmethod
from typing import Dict
from pathlib import Path


class VisionAnalyzer(ABC):
    """Base class for vision analysis providers."""

    @abstractmethod
    def analyze_sheet(
        self,
        image_path: Path,
        discipline: str,
        prompt_type: str = "symbol_detection",
    ) -> Dict:
        """
        Analyze a single construction drawing sheet image.

        Args:
            image_path: Path to sheet image (PNG/JPG).
            discipline: Drawing discipline code (AV, NET, AC, ARCH).
            prompt_type: Type of analysis to perform.

        Returns:
            Dict with structured analysis results including detected equipment.
        """
        pass

    @abstractmethod
    def compare_sheets(
        self,
        baseline_image: Path,
        revised_image: Path,
        discipline: str,
    ) -> Dict:
        """
        Compare two versions of the same sheet to detect visual changes.

        Returns:
            Dict with detected changes between baseline and revised.
        """
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return human-readable name of the vision provider."""
        pass
