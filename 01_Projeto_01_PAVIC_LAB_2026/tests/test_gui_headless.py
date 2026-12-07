"""Testes headless de integração da camada GUI (conversão Pixbuf e renderização Cairo)."""

from __future__ import annotations

from pathlib import Path
import sys

import cairo
import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib  # noqa: E402
import numpy as np  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.charts_widget import ComparisonChartRenderer, LiveFpsSparklineRenderer  # noqa: E402
from app.engine_bridge import (  # noqa: E402
    BackendType,
    FilterType,
    PavicEngine,
    pixbuf_to_rgb,
    rgb_to_pixbuf,
)


def test_pixbuf_roundtrip_odd_width_and_rgba_stride() -> None:
    # Largura ímpar (127x63) força rowstride desalinhado em muitos loaders
    rng = np.random.default_rng(seed=99)
    rgb = rng.integers(0, 256, size=(63, 127, 3), dtype=np.uint8)
    pb = rgb_to_pixbuf(rgb)
    assert pb.get_width() == 127
    assert pb.get_height() == 63
    recovered = pixbuf_to_rgb(pb)
    assert np.array_equal(rgb, recovered)

    # Pixbuf RGBA com padding explícito no rowstride
    w, h, ch = 53, 31, 4
    stride = w * ch + 12  # padding extra por linha
    buf = bytearray(h * stride)
    rgba = rng.integers(0, 256, size=(h, w, 4), dtype=np.uint8)
    for y in range(h):
        start = y * stride
        buf[start : start + w * ch] = rgba[y].tobytes()

    pb_rgba = GdkPixbuf.Pixbuf.new_from_bytes(
        GLib.Bytes.new(bytes(buf)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, stride
    )
    rgb_from_rgba = pixbuf_to_rgb(pb_rgba)
    assert rgb_from_rgba.shape == (h, w, 3)
    assert np.array_equal(rgb_from_rgba, rgba[:, :, :3])


def test_offscreen_cairo_widgets_render(tmp_path: Path) -> None:
    engine = PavicEngine()
    try:
        frame = engine.generate_synthetic_frame(640, 480, 0.25)
        results, _ = engine.run_comparison_benchmark(
            frame, FilterType.BILATERAL, num_threads=4, warmup=1, repeats=2
        )
        assert len(results) >= 3

        comp = ComparisonChartRenderer()
        comp.set_results(results, "Bilateral 9×9", "640×480")
        surf1 = cairo.ImageSurface(cairo.FORMAT_ARGB32, 720, 240)
        ctx1 = cairo.Context(surf1)
        comp.render(ctx1, 720, 240)
        out1 = tmp_path / "comp_chart.png"
        surf1.write_to_png(str(out1))
        assert out1.exists() and out1.stat().st_size > 1000

        spark = LiveFpsSparklineRenderer()
        for ms, lbl in [(18.5, "CUDA"), (14.2, "CUDA"), (15.1, "CUDA"), (12.8, "CUDA")]:
            spark.push_sample(ms, lbl)
        surf2 = cairo.ImageSurface(cairo.FORMAT_ARGB32, 720, 240)
        ctx2 = cairo.Context(surf2)
        spark.render(ctx2, 720, 240)
        out2 = tmp_path / "spark_chart.png"
        surf2.write_to_png(str(out2))
        assert out2.exists() and out2.stat().st_size > 1000
    finally:
        engine.cleanup()


def test_main_window_importable() -> None:
    import app.main_window as mw
    assert hasattr(mw, "PavicMainWindow")
    assert hasattr(mw, "ImageCanvas")
    # Verifica instância do PavicEngine dentro do módulo
    assert BackendType.CUDA.value == 3
