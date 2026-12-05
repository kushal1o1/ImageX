```
██╗███╗   ███╗ █████╗  ██████╗ ███████╗██╗  ██╗
██║████╗ ████║██╔══██╗██╔════╝ ██╔════╝╚██╗██╔╝
██║██╔████╔██║███████║██║  ███╗█████╗   ╚███╔╝
██║██║╚██╔╝██║██╔══██║██║   ██║██╔══╝   ██╔██╗
██║██║ ╚═╝ ██║██║  ██║╚██████╔╝███████╗██╔╝ ██╗
╚═╝╚═╝     ╚═╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═╝
```

Image processing CLI tool -  right in your terminal.

Runs entirely on your computer. No uploads, no accounts. Interactive menu, no flags to remember.

```bash
pip install imagex
imagex
```

Navigate to any folder with images and run `imagex`.

## Features

| Feature | Description |
|---|---|
| Rotate | Rotate 90° Left, 90° Right, or 180° |
| Flip | Mirror horizontally or vertically |
| Remove Metadata | Strip EXIF/XMP/IPTC (incl. AI generation markers) |
| Convert Format | JPG ↔ PNG ↔ WEBP ↔ TIFF ↔ BMP ↔ GIF ↔ HEIC |
| Compress / Optimize | Shrink to a target size (e.g. `300kb`, `3mb`) or use a quality slider |
| Resize | Percentage, exact dimensions, fit within bounds |
| Rename Batch | Pattern-based renaming (%n, %o) |
| Add Noise | Gaussian or salt & pepper (bypass AI detection) |
| Watermark | Add text/image or remove existing |
| Grayscale / B&W | Convert to grayscale or true black & white |
| Invert Colors | Negative effect, invert all colors |
| Convert to PDF | Combine selected images into one PDF (one page per image) |

Full details in [OPERATIONS.md](https://github.com/kushal1o1/ImageX/blob/main/OPERATIONS.md).

## Install

```bash
pip install imagex            # from PyPI
pip install imagex[heif]      # optional: HEIC support
```

Dev mode from the repo: `pip install -e ".[dev]"`

## Built with

Built on [Pillow](https://python-pillow.org) for image work, [rich](https://github.com/Textualize/rich) for terminal output, and [questionary](https://github.com/tmbo/questionary) for the menus. The math is light  as well :) 

## Contributing

See [CONTRIBUTION.md](https://github.com/kushal1o1/ImageX/blob/main/CONTRIBUTION.md).

## License

MIT
