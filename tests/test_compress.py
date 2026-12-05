from PIL import Image

from imagex.features.compress import _fmt_size, run


def test_compress_jpeg_reduces_size(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"
    out = tmp_path / "compressed.jpg"
    assert run(src, out, {"quality": 20})
    assert out.stat().st_size < src.stat().st_size


def test_compress_png(tmp_images, tmp_path):
    src = tmp_images / "with_alpha.png"
    out = tmp_path / "compressed.png"
    assert run(src, out, {"quality": 80})
    assert out.exists()
    reopened = Image.open(out)
    assert reopened.format == "PNG"


def test_compress_webp(tmp_images, tmp_path):
    src = tmp_images / "image.webp"
    out = tmp_path / "compressed.webp"
    assert run(src, out, {"quality": 50})
    assert out.exists()
    reopened = Image.open(out)
    assert reopened.format == "WEBP"


def test_higher_quality_produces_larger_file(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"

    out_low = tmp_path / "low.jpg"
    run(src, out_low, {"quality": 10})

    out_high = tmp_path / "high.jpg"
    run(src, out_high, {"quality": 95})

    assert out_low.stat().st_size < out_high.stat().st_size


def test_png_low_quality_quantizes(tmp_images, tmp_path):
    from PIL import Image

    src = tmp_path / "rgb.png"
    Image.new("RGB", (50, 50), color="red").save(str(src))

    out = tmp_path / "quantized.png"
    assert run(src, out, {"quality": 10})

    reopened = Image.open(out)
    assert reopened.mode == "P"


def test_compress_bmp_works(tmp_images, tmp_path):
    src = tmp_images / "small.bmp"
    out = tmp_path / "compressed.bmp"
    assert run(src, out, {"quality": 50})
    reopened = Image.open(out)
    assert reopened.format == "BMP"


def test_run_without_args_raises(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"
    out = tmp_path / "out.jpg"
    try:
        run(src, out, None)
        assert False, "should have raised"
    except ValueError as e:
        assert "quality" in str(e).lower()


def test_fmt_size():
    assert _fmt_size(500) == "500 B"
    assert _fmt_size(2048) == "2 KB"
    assert _fmt_size(2_500_000) == "2 MB"
    assert _fmt_size(2_500_000_000) == "2.3 GB"


def test_target_size_jpeg_fits_under_target(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"
    out = tmp_path / "target.jpg"
    target = 40_000
    assert run(src, out, {"target_bytes": target})
    assert out.stat().st_size <= target


def test_target_size_generous_target_keeps_original(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"
    out = tmp_path / "big_target.jpg"
    assert run(src, out, {"target_bytes": 10_000_000})
    # Already under a generous target: the file is copied, not re-encoded.
    assert out.read_bytes() == src.read_bytes()


def test_target_size_unreachable_still_writes_smallest(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"
    out = tmp_path / "impossible.jpg"
    assert run(src, out, {"target_bytes": 1})
    assert out.exists()
    assert Image.open(out).format == "JPEG"


def test_target_size_png_fits_under_target(tmp_path):
    src = tmp_path / "noisy.png"
    import random

    rnd = random.Random(0)
    img = Image.new("RGB", (200, 200))
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
                 for _ in range(200 * 200)])
    img.save(src)
    out = tmp_path / "noisy_out.png"
    target = src.stat().st_size // 4
    assert run(src, out, {"target_bytes": target})
    assert out.stat().st_size <= target
    assert Image.open(out).format == "PNG"


def test_ask_args_target_mode(monkeypatch):
    import imagex.features.compress as compress

    class Fake:
        def __init__(self, value):
            self.value = value

        def ask(self):
            return self.value

    monkeypatch.setattr(compress.questionary, "select",
                        lambda *a, **kw: Fake(compress.MODE_TARGET))
    monkeypatch.setattr(compress.questionary, "text",
                        lambda *a, **kw: Fake("300"))
    assert compress.ask_args([]) == {"target_bytes": 300 * 1024}


class TestParseSize:
    def test_plain_number_is_kb(self):
        from imagex.features.compress import parse_size
        assert parse_size("300") == 300 * 1024

    def test_kb_and_mb_units(self):
        from imagex.features.compress import parse_size
        assert parse_size("300kb") == 300 * 1024
        assert parse_size("3mb") == 3 * 1024 * 1024
        assert parse_size("3 MB") == 3 * 1024 * 1024
        assert parse_size("1.5mb") == int(1.5 * 1024 * 1024)

    def test_gb_and_bytes(self):
        from imagex.features.compress import parse_size
        assert parse_size("1gb") == 1024**3
        assert parse_size("500b") == 500

    def test_invalid_returns_none(self):
        from imagex.features.compress import parse_size
        for bad in ("", "abc", "0", "-5mb", "3 tb", "mb"):
            assert parse_size(bad) is None, bad


def test_target_larger_than_file_leaves_it_unchanged(tmp_images, tmp_path):
    src = tmp_images / "test.jpg"
    out = tmp_path / "same.jpg"
    assert run(src, out, {"target_bytes": src.stat().st_size * 10})
    assert out.read_bytes() == src.read_bytes()


def test_target_larger_than_file_in_place_is_noop(tmp_images):
    src = tmp_images / "test.jpg"
    before = src.read_bytes()
    assert run(src, src, {"target_bytes": src.stat().st_size * 10})
    assert src.read_bytes() == before
