import re
from pathlib import Path

from PIL import Image

from imagex.features import get_features
from imagex.features.to_pdf import run, run_batch
from imagex.utils.file_ops import get_batch_output_path


def _page_count(pdf: Path) -> int:
    data = pdf.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?!s)\b", data))


def test_single_image_makes_one_page(tmp_images, tmp_path):
    out = tmp_path / "one.pdf"
    assert run(tmp_images / "test.jpg", out)
    assert out.read_bytes().startswith(b"%PDF")
    assert _page_count(out) == 1


def test_multiple_images_make_one_page_each(tmp_images, tmp_path):
    files = sorted(tmp_images.iterdir())
    out = tmp_path / "all.pdf"
    assert run_batch(files, out)
    assert _page_count(out) == len(files)


def test_alpha_and_palette_images_are_flattened(tmp_path):
    rgba = tmp_path / "alpha.png"
    Image.new("RGBA", (40, 40), (255, 0, 0, 0)).save(rgba)
    palette = tmp_path / "pal.gif"
    Image.new("P", (40, 40)).save(palette)
    out = tmp_path / "mixed.pdf"
    assert run_batch([rgba, palette], out)
    assert _page_count(out) == 2


def test_empty_selection_raises(tmp_path):
    try:
        run_batch([], tmp_path / "x.pdf")
        assert False, "should have raised"
    except ValueError:
        pass


def test_pdf_feature_is_registered_as_batch():
    info = get_features()["Convert to PDF"]
    assert info["run_batch"] is not None
    assert info["output_name"].endswith(".pdf")


def test_batch_output_path_modes(tmp_path):
    files = [tmp_path / "a.jpg", tmp_path / "b.jpg"]
    assert get_batch_output_path(files, "overwrite", "x.pdf") == tmp_path / "x.pdf"
    assert get_batch_output_path(files, "output", "x.pdf") == tmp_path / "output" / "x.pdf"
    custom = tmp_path / "elsewhere"
    assert get_batch_output_path(files, "custom", "x.pdf", custom) == custom / "x.pdf"
