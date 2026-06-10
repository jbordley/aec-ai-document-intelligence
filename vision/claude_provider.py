"""
DDI Core — Claude Vision Provider

Implements VisionAnalyzer using the Anthropic Claude Vision API.
API key is resolved from config or ANTHROPIC_API_KEY environment variable.
"""
import anthropic
import base64
import json
import logging
from pathlib import Path
from typing import Dict, Optional

from ddi_core.vision.interface import VisionAnalyzer

logger = logging.getLogger(__name__)


# Discipline-specific analysis prompts — industry-standard AEC equipment
_PROMPTS = {
    "AV": """Analyze this audio-visual floor plan and extract all equipment with precise locations.

Return a JSON object with this structure:
{
  "speakers": [
    {"type": "6\\" ceiling speaker", "location": "Conference Room A", "coordinates": "approximate grid location", "quantity": 1}
  ],
  "displays": [
    {"size": "65\\"", "type": "TV", "location": "Lobby", "mounting": "wall", "quantity": 1}
  ],
  "control": [
    {"type": "8\\" touchpanel", "location": "Conference Room A", "quantity": 1}
  ],
  "zones": [
    {"name": "Conference Rooms", "color": "dark blue", "equipment_count": 5}
  ]
}

Focus on:
- Exact equipment types and sizes
- Room/zone locations
- Color-coded zones if visible
- Any revision clouds or markup""",

    "NET": """Analyze this network floor plan and extract all network infrastructure.

Return a JSON object with this structure:
{
  "waps": [
    {"location": "Corridor", "type": "WAP", "coverage_area": "description", "quantity": 1}
  ],
  "distribution": [
    {"type": "IDF", "room": "IDF-4-2", "serves": "Level 4 East Wing", "quantity": 1}
  ],
  "data_jacks": [
    {"location": "Office 401", "type": "data jack", "quantity": 2}
  ]
}

Focus on:
- Distribution room locations (IDF/MDF)
- WAP coverage areas
- Data jack concentrations
- Any revision clouds or markup""",

    "AC": """Analyze this access control floor plan and extract all security devices.

Return a JSON object with this structure:
{
  "cameras": [
    {"type": "IP camera", "location": "Main Entrance", "view_direction": "north", "quantity": 1}
  ],
  "access_control": [
    {"type": "card reader", "location": "Door 101", "door_id": "101", "quantity": 1}
  ],
  "other_devices": [
    {"type": "REX sensor", "location": "Door 101", "quantity": 1}
  ]
}

Focus on:
- Device types and exact locations
- Door associations
- Coverage areas for cameras
- Any revision clouds or markup""",
}


class ClaudeVisionAnalyzer(VisionAnalyzer):
    """Claude Vision API implementation for construction drawing analysis."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize Claude Vision analyzer.

        Args:
            api_key: Anthropic API key. Falls back to ANTHROPIC_API_KEY env var.
            model: Model identifier. Defaults to claude-sonnet-4-20250514.
        """
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model or "claude-sonnet-4-20250514"

    def get_provider_name(self) -> str:
        return f"Claude Vision ({self.model})"

    def _image_to_base64(self, image_path: Path) -> str:
        """Convert image file to base64 string."""
        with open(image_path, "rb") as f:
            return base64.standard_b64encode(f.read()).decode("utf-8")

    def _get_prompt(self, discipline: str) -> str:
        """Get the analysis prompt for a given discipline."""
        return _PROMPTS.get(discipline.upper(), _PROMPTS["AV"])

    def analyze_sheet(
        self,
        image_path: Path,
        discipline: str,
        prompt_type: str = "symbol_detection",
    ) -> Dict:
        """
        Analyze a single sheet using Claude Vision.

        Args:
            image_path: Path to sheet image (PNG/JPG).
            discipline: AV, NET, AC, or ARCH.
            prompt_type: Type of analysis.

        Returns:
            Dict with structured analysis results.
        """
        logger.info("Analyzing %s with Claude Vision...", image_path.name)

        image_data = self._image_to_base64(image_path)
        prompt = self._get_prompt(discipline)

        message = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_data,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )

        response_text = message.content[0].text

        # Parse JSON from response (handles markdown code blocks)
        try:
            json_str = response_text.strip()
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0].strip()
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0].strip()

            result = json.loads(json_str)

            item_count = sum(
                len(v) if isinstance(v, list) else 0 for v in result.values()
            )
            logger.info("Analysis complete — found %d items", item_count)

            return {
                "provider": self.get_provider_name(),
                "discipline": discipline,
                "analysis": result,
                "raw_response": response_text,
                "tokens_used": message.usage.input_tokens + message.usage.output_tokens,
            }

        except json.JSONDecodeError as e:
            logger.warning("Failed to parse JSON response: %s", e)
            return {
                "provider": self.get_provider_name(),
                "discipline": discipline,
                "analysis": {},
                "raw_response": response_text,
                "error": str(e),
            }

    def compare_sheets(
        self,
        baseline_image: Path,
        revised_image: Path,
        discipline: str,
    ) -> Dict:
        """Compare two sheet versions (not yet implemented)."""
        raise NotImplementedError("Sheet comparison not yet implemented")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python -m ddi_core.vision.claude_provider <image_path> <discipline>")
        print("Example: python -m ddi_core.vision.claude_provider test.png AV")
        sys.exit(1)

    analyzer = ClaudeVisionAnalyzer()
    result = analyzer.analyze_sheet(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(result, indent=2))
