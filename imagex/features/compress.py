import io
import re
import shutil
from pathlib import Path
from typing import Any, Optional

import questionary
from PIL import Image
from rich.console import Console

NAME = "Compress / Optimize"
DESCRIPTION = "Reduce file size (quality slider or target size in KB)"

console = Console()

MODE_QUALITY = "Quality slider (1-100)"
MODE_TARGET = "Target size (e.g. under 300 KB)"


def ask_args(files: list[Path]) -> dict[str, Any]:
    mode = questionary.select(
        "How do you want to compress?",
        choices=[MODE_TARGET, MODE_QUALITY],
    ).ask()

    if mode == MODE_TARGET:
        size = questionary.text(
            "Max size per image (e.g. 300kb, 3mb, 1.5 MB; no unit = KB):",
            default="300kb",
            validate=lambda v: parse_size(v) is not None or "Try 300kb, 3mb or 1.5mb",
        ).ask()
        return {"target_bytes": parse_size(size)}

    quality = questionary.text(
        "Quality (1-100):",
        default="80",
        validate=lambda v: v.isdigit() and 1 <= int(v) <= 100 or "Enter a number 1-100",
    ).ask()

    return {"quality": max(1, min(100, int(quality)))}


def run(file: Path, output_path: Path, args: Optional[dict[str, Any]] = None) -> bool:
    if args is None:
        msg = "args required for compress (quality or target_bytes)"
        raise ValueError(msg)

    img = Image.open(file)
    meta = {}
    if exif := img.info.get("exif"):
        meta["exif"] = exif
    if icc := img.info.get("icc_profile"):
        meta["icc_profile"] = icc
    fmt = img.format
    original_size = file.stat().st_size

    target = args.get("target_bytes")
    note = ""
    if target and original_size <= target:
        # Already under the target: don't re-encode (that would only lose quality).
        if output_path.resolve() != file.resolve():
            shutil.copyfile(file, output_path)
        note = "already under target, left unchanged"
    elif target:
        note = _fit_to_target(img, output_path, fmt, meta, target)
    else:
        _encode(img, output_path, fmt, args.get("quality", 80), meta)

    new_size = output_path.stat().st_size
    saved = original_size - new_size
    pct = (1 - new_size / original_size) * 100 if original_size else 0
    console.print(
        f"  [dim]{file.name}: {_fmt_size(original_size)} → {_fmt_size(new_size)} "
        f"({'−' if saved >= 0 else '+'}{abs(pct):.0f}%)[/dim]"
        + (f" [yellow]{note}[/yellow]" if note else "")
    )

    return True


def _encode(img: Image.Image, dest, fmt: Optional[str], quality: int, meta: dict):
    if fmt == "JPEG":
        _compress_jpeg(img, dest, quality, meta)
    elif fmt == "PNG":
        _compress_png(img, dest, quality, meta)
    elif fmt == "WEBP":
        _compress_webp(img, dest, quality, meta)
    else:
        _compress_other(img, dest, fmt, quality, meta)


def _fit_to_target(
    img: Image.Image, output_path: Path, fmt: Optional[str], meta: dict, target: int,
) -> str:
    """Write the image as small as possible while staying <= target bytes.

    Lossy formats (JPEG, WEBP) get a binary search over quality, and PNG
    falls back to palette reduction if lossless is too big. Returns a note
    for the console if the target could not be met.
    """
    if fmt in ("JPEG", "WEBP"):
        def encode(q: int) -> bytes:
            buf = io.BytesIO()
            _encode(img, buf, fmt, q, meta)
            return buf.getvalue()

        data, best = _search_largest(encode, lo=1, hi=95, target=target)
        output_path.write_bytes(data)
        if len(data) > target:
            return f"can't reach target, smallest possible (quality {best})"
        return f"quality {best}"

    if fmt == "PNG":
        data = _encode_bytes(img, fmt, 100, meta)
        if len(data) <= target:
            output_path.write_bytes(data)
            return ""

        def encode_colors(c: int) -> bytes:
            return _png_palette_bytes(img, c, meta)

        data, colors = _search_largest(encode_colors, lo=2, hi=256, target=target)
        output_path.write_bytes(data)
        if len(data) > target:
            return f"can't reach target, smallest possible ({colors} colors)"
        return f"{colors} colors"

    # BMP, GIF, TIFF, ...: no quality knob to turn.
    _encode(img, output_path, fmt, 80, meta)
    if output_path.stat().st_size > target:
        return f"{fmt} has no quality setting, can't reach target"
    return ""


def _search_largest(encode, lo: int, hi: int, target: int):
    """Return (bytes, param) for the largest param in [lo, hi] whose output fits.

    Assumes output size grows with the parameter. If even ``lo`` is too big,
    returns the ``lo`` encoding so the caller can still write the smallest
    result.
    """
    smallest = encode(lo)
    if len(smallest) > target:
        return smallest, lo

    best_data, best = smallest, lo
    while lo <= hi:
        mid = (lo + hi) // 2
        data = encode(mid)
        if len(data) <= target:
            best_data, best = data, mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best_data, best


def _encode_bytes(img: Image.Image, fmt: str, quality: int, meta: dict) -> bytes:
    buf = io.BytesIO()
    _encode(img, buf, fmt, quality, meta)
    return buf.getvalue()


def _png_palette_bytes(img: Image.Image, colors: int, meta: dict) -> bytes:
    flat = _flatten(img)
    buf = io.BytesIO()
    flat.quantize(colors=colors, method=Image.Quantize.MEDIANCUT).save(
        buf, format="PNG", optimize=True, **meta,
    )
    return buf.getvalue()


def _flatten(img: Image.Image) -> Image.Image:
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _compress_jpeg(img: Image.Image, dest, quality: int, meta: dict):
    img = _flatten(img)
    img.save(dest, format="JPEG", quality=quality, optimize=True, **meta)


def _compress_png(img: Image.Image, dest, quality: int, meta: dict):
    if quality < 50:
        colors = max(quality * 2, 16)
        img = _flatten(img).quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
        img.save(dest, format="PNG", optimize=True, **meta)
    else:
        img.save(dest, format="PNG", optimize=True, **meta)


def _compress_webp(img: Image.Image, dest, quality: int, meta: dict):
    img.save(dest, format="WEBP", quality=quality, **meta)


def _compress_other(img: Image.Image, dest, fmt: Optional[str], quality: int, meta: dict):
    params = {"format": fmt, **meta}
    if fmt == "GIF":
        params["save_all"] = True
    img.save(dest, **params)


_SIZE_UNITS = {
    "b": 1,
    "kb": 1024,
    "k": 1024,
    "mb": 1024**2,
    "m": 1024**2,
    "gb": 1024**3,
}
_SIZE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([a-zA-Z]*)\s*$")


def parse_size(text: str) -> Optional[int]:
    """Turn '300kb', '3 MB', '1.5mb' or '300' (KB) into bytes. None if invalid."""
    match = _SIZE_RE.match(text or "")
    if not match:
        return None
    number, unit = match.groups()
    multiplier = _SIZE_UNITS.get(unit.lower() or "kb")
    if multiplier is None or float(number) <= 0:
        return None
    return int(float(number) * multiplier)


def _fmt_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB"):
        if value < 1024:
            return f"{value:.0f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"
