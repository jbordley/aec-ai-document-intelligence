"""
DDI Core — PDF to Image Converter

Converts construction drawing PDFs to PNG images at configurable resolution
for use with the vision analysis pipeline.
"""
import logging
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


def pdf_to_image(
    pdf_path: str,
    output_path: Optional[str] = None,
    dpi: int = 150,
    page_num: int = 0,
) -> str:
    """
    Convert a PDF page to a PNG image.

    Args:
        pdf_path: Path to PDF file.
        output_path: Output PNG path. Auto-generated if None.
        dpi: Resolution in dots per inch (150 is a good quality/size balance).
        page_num: Page index to convert (default: first page).

    Returns:
        Path to the generated PNG image.
    """
    pdf = fitz.open(pdf_path)
    page = pdf.load_page(page_num)

    zoom = dpi / 72  # 72 is PDF's default DPI
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)

    if output_path is None:
        pdf_name = Path(pdf_path).stem
        output_path = f"{pdf_name}.png"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    pix.save(output_path)

    logger.info("Converted: %s (%dx%d px)", output_path, pix.width, pix.height)

    pdf.close()
    return output_path


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m ddi_core.cad.pdf_converter <pdf_path> [dpi]")
        sys.exit(1)

    pdf_path = sys.argv[1]
    dpi = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    pdf_to_image(pdf_path, dpi=dpi)
