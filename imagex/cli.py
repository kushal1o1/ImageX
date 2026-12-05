import argparse
import json
import sys
import urllib.request
from pathlib import Path
from typing import Optional

import questionary
from rich.console import Console
from rich.panel import Panel

from imagex import __version__
from imagex.features import get_features
from imagex.utils.file_ops import find_images
from imagex.utils.progress import process_batch, process_files
from imagex.utils.wizard import BACK, run_steps

console = Console()

USAGE = """
Image processing CLI tool — right in your terminal.

Run without arguments to launch the interactive menu:

    imagex

Features:
  • Remove Metadata    Strip EXIF/XMP/IPTC (incl. AI generation markers)
  • Convert Format     JPG ↔ PNG ↔ WEBP ↔ TIFF ↔ BMP ↔ GIF ↔ HEIC
  • Compress/Optimize  Reduce file size with quality slider
  • Resize             Percentage, exact dimensions, fit within bounds
  • Rename Batch       Pattern-based renaming (%%n, %%o)
  • Add Noise          Gaussian or salt & pepper (bypass AI detection)
  • Watermark          Add text/image or remove existing
"""


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="imagex",
        description="Image processing CLI tool — right in your terminal",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Run without arguments to launch the interactive menu.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"imagex v{__version__}",
    )
    return parser.parse_args(argv)


def fmt_size(size: int) -> str:
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def show_banner():
    art = """[bold cyan]
██╗███╗   ███╗ █████╗  ██████╗ ███████╗██╗  ██╗
██║████╗ ████║██╔══██╗██╔════╝ ██╔════╝╚██╗██╔╝
██║██╔████╔██║███████║██║  ███╗█████╗   ╚███╔╝
██║██║╚██╔╝██║██╔══██║██║   ██║██╔══╝   ██╔██╗
██║██║ ╚═╝ ██║██║  ██║╚██████╔╝███████╗██╔╝ ██╗
╚═╝╚═╝     ╚═╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═╝
[/bold cyan]"""

    text = (
        f"{art}"
        f"[white]v{__version__}[/white]\n"
        "[dim]Image processing, right in ur CLI[/dim]"
    )
    console.print(Panel(text, width=60))


def select_features() -> Optional[list[str]]:
    features = get_features()

    if not features:
        console.print("[red]No features found! Add a .py file to imagex/features/.[/red]")
        return None

    choices = []
    for name, info in features.items():
        label = f"{info['name']:<30} {info['description']}"
        choices.append(questionary.Choice(title=label, value=name))

    choices.append(questionary.Choice(title="[Done] Quit", value="__quit__"))

    selected = questionary.checkbox(
        "What do you want to do? (↑↓ to move, Space to toggle, Enter to confirm)",
        choices=choices,
    ).ask()

    if not selected:
        return None

    if "__quit__" in selected:
        return None

    return selected


def ask_output_mode() -> tuple[str, Optional[Path]] | str | None:
    mode = questionary.select(
        "Where should the processed images go?",
        choices=[
            questionary.Choice(
                title="Overwrite originals (backup created in .imagex_backup/)",
                value="overwrite",
            ),
            questionary.Choice(
                title="Save to ./output/ folder",
                value="output",
            ),
            questionary.Choice(
                title="Save to custom folder",
                value="custom",
            ),
            questionary.Separator(),
            questionary.Choice(title="← Back", value=BACK),
        ],
    ).ask()

    if mode in (BACK, None):
        return mode

    output_dir = None
    if mode == "custom":
        custom = questionary.text(
            "Enter output folder path:",
            validate=lambda p: len(p.strip()) > 0 or "Path cannot be empty",
        ).ask()
        if custom is None:  # Ctrl+C / Esc on the prompt: cancel the flow
            return None
        output_dir = Path(custom.strip())

    return mode, output_dir


def select_files(all_files: list[Path]) -> list[Path] | str | None:
    if not all_files:
        return None

    if len(all_files) == 1:
        return all_files

    all_choice = questionary.Choice(
        title=f"All images ({len(all_files)} files)",
        value="__all__",
    )

    file_choices = []
    for f in all_files:
        size_str = fmt_size(f.stat().st_size)
        label = f"{f.name:<50} {size_str:>8}"
        file_choices.append(questionary.Choice(title=label, value=str(f)))

    selected = questionary.checkbox(
        "Which images to process? (Space to toggle, Enter to confirm)",
        choices=[all_choice, *file_choices, questionary.Separator(),
                 questionary.Choice(title="← Back", value=BACK)],
    ).ask()

    if selected and BACK in selected:
        return BACK

    if not selected:
        return None

    if "__all__" in selected:
        return all_files

    return [Path(f) for f in selected]


PYPI_URL = "https://pypi.org/pypi/imagex/json"


def _check_version():
    try:
        req = urllib.request.Request(PYPI_URL, headers={"Accept": "application/json"})
        resp = urllib.request.urlopen(req, timeout=2)
        latest = json.loads(resp.read())["info"]["version"]
        if latest != __version__:
            console.print(
                f"  [dim] New version available :) : {latest} → "
                f"pip install --upgrade imagex[/dim]"
            )
    except Exception:
        pass


def main():
    _parse_args()

    try:
        show_banner()

        features = get_features()

        all_files = find_images(Path.cwd())
        if not all_files:
            console.print("[red]No image files found in current directory.[/red]")
            console.print(
                "[dim]Supported: .jpg .jpeg .png .webp .tiff .tif .bmp .gif .ico[/dim]"
            )
            return

        def step_features(_results):
            return select_features()

        def step_files(_results):
            files = select_files(all_files)
            if files not in (None, BACK):
                console.print(f"[green]Selected {len(files)} image(s)[/green]")
            return files

        def step_output(results):
            selected = results[0]
            needs_output = any(
                features.get(name, {}).get("needs_output", True)
                for name in selected
            )
            return ask_output_mode() if needs_output else ("overwrite", None)

        result = run_steps([step_features, step_files, step_output])
        if result is None:
            console.print("[yellow]Nothing to do. Exiting.[/yellow]")
            return

        selected, files, (mode, output_dir) = result

        for feature_name in selected:
            info = features[feature_name]
            ask_args = info.get("ask_args")
            feature_args = ask_args(files) if ask_args else {}
            console.print(f"\n[bold]→ {info['name']}[/bold]")
            if info.get("run_batch"):
                process_batch(
                    files=files,
                    batch_func=info["run_batch"],
                    feature_name=info["name"],
                    output_mode=mode,
                    output_name=info["output_name"],
                    output_dir=output_dir,
                    args=feature_args,
                )
            else:
                process_files(
                    files=files,
                    process_func=info["run"],
                    feature_name=info["name"],
                    output_mode=mode,
                    output_dir=output_dir,
                    args=feature_args,
                )

        console.print("\n[bold green]✓ All done![/bold green]")
        _check_version()

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted. Exiting.[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        sys.exit(1)
