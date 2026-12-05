from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageOps

NAME = "Convert to PDF"
DESCRIPTION = "Combine selected images into one PDF (one page per image)"

# Batch feature: receives every selected file at once and writes one PDF.
OUTPUT_NAME = "imagex_output.pdf"


def run_batch(
    files: list[Path], output_path: Path, args: Optional[dict[str, Any]] = None,
) -> bool:
    if not files:
        msg = "no images to convert"
        raise ValueError(msg)

    pages = [_load_page(Path(f)) for f in files]
    first, rest = pages[0], pages[1:]
    first.save(
        str(output_path),
        format="PDF",
        save_all=True,
        append_images=rest,
        resolution=72.0,  # 1 pixel = 1 point, so each page is the full image
    )
    return True


def run(file: Path, output_path: Path, args: Optional[dict[str, Any]] = None) -> bool:
    return run_batch([file], output_path, args)


def _load_page(path: Path) -> Image.Image:
    """Open an image as a PDF-ready page (RGB or grayscale, no alpha)."""
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGB", "L", "CMYK"):
            return img.copy()
        if img.mode in ("RGBA", "LA", "PA", "P"):
            rgba = img.convert("RGBA")
            page = Image.new("RGB", rgba.size, (255, 255, 255))
            page.paste(rgba, mask=rgba.split()[3])
            return page
        return img.convert("RGB")
