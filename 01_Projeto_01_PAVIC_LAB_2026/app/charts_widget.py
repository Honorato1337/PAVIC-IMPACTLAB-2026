"""Widgets gráficos em Cairo puro (pycairo + Gtk.Image) para PAVIC LAB 2026."""

from __future__ import annotations

from collections import deque
import math
from typing import Deque, List, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from app.engine_bridge import cairo_surface_to_rgb, rgb_to_pixbuf  # noqa: E402


def _hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


def _draw_rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def _draw_text(
    ctx: cairo.Context,
    text: str,
    x: float,
    y_top: float,
    family: str,
    bold: bool,
    size: float,
    color: Tuple[float, float, float],
    align: str = "left",
) -> Tuple[float, float]:
    ctx.save()
    weight = cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL
    ctx.select_font_face(family, cairo.FONT_SLANT_NORMAL, weight)
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    draw_x = x
    if align == "right":
        draw_x = x - ext.width - ext.x_bearing
    elif align == "center":
        draw_x = x - (ext.width * 0.5 + ext.x_bearing)
    baseline_y = y_top + size * 0.92
    ctx.set_source_rgb(*color)
    ctx.move_to(draw_x, baseline_y)
    ctx.show_text(text)
    ctx.restore()
    return ext.width, ext.height


class ComparisonChartRenderer:
    """Renderizador puro em pycairo para gráfico comparativo de tempos e speedup."""

    def __init__(self) -> None:
        self.results: List[dict] = []
        self.filter_title: str = "Nenhum benchmark executado"
        self.resolution_label: str = "-"

    def set_results(self, results: List[dict], filter_title: str, resolution_label: str) -> None:
        self.results = list(results)
        self.filter_title = filter_title
        self.resolution_label = resolution_label

    def render(self, ctx: cairo.Context, width: int, height: int) -> None:
        ctx.set_source_rgb(0.059, 0.090, 0.165)  # #0F172A
        ctx.rectangle(0, 0, width, height)
        ctx.fill()

        _draw_rounded_rect(ctx, 6, 6, max(10, width - 12), max(10, height - 12), 10)
        ctx.set_source_rgb(0.094, 0.137, 0.220)  # #182338
        ctx.fill_preserve()
        ctx.set_source_rgb(0.20, 0.27, 0.38)
        ctx.set_line_width(1.0)
        ctx.stroke()

        _draw_text(
            ctx,
            f"Comparativo de Desempenho — {self.filter_title} ({self.resolution_label})",
            20, 14, "Fira Sans", True, 14.5, (0.94, 0.96, 0.99),
        )

        if not self.results:
            _draw_text(
                ctx,
                "Clique em 'Comparar 4 Abordagens' para medir Sequencial, OpenMP, std::thread e CUDA.",
                width * 0.5, height * 0.5 - 8, "Fira Sans", False, 13.0, (0.58, 0.65, 0.76), align="center",
            )
            return

        bars: List[Tuple[str, float, float, str]] = []
        seq_ms = self.results[0]["total_ms"] if self.results else 1.0
        for item in self.results:
            bars.append((
                item["label"],
                float(item["total_ms"]),
                float(item["speedup_total"]),
                item["color"],
            ))
            if item.get("device") == "GPU" and item.get("kernel_ms", 0.0) > 0.0:
                bars.append((
                    "CUDA (Kernel)",
                    float(item["kernel_ms"]),
                    seq_ms / max(1e-6, float(item["kernel_ms"])),
                    "#22C55E",
                ))

        max_ms = max((b[1] for b in bars), default=1.0)
        max_ms = max(max_ms, 1e-3)

        top_pad = 44
        bottom_pad = 14
        left_label_w = 132
        right_label_w = 152
        avail_h = max(40, height - top_pad - bottom_pad)
        n = len(bars)
        row_h = avail_h / max(1, n)
        bar_h = min(22.0, max(10.0, row_h * 0.58))
        bar_area_w = max(60.0, width - left_label_w - right_label_w - 24)

        for idx, (label, ms, speedup, color_hex) in enumerate(bars):
            cy = top_pad + idx * row_h + (row_h - bar_h) * 0.5

            _draw_text(
                ctx, label, 20, cy + bar_h * 0.5 - 7,
                "Fira Sans", True, 12.0, (0.85, 0.90, 0.96),
            )

            _draw_rounded_rect(ctx, left_label_w, cy, bar_area_w, bar_h, 5)
            ctx.set_source_rgb(0.13, 0.18, 0.27)
            ctx.fill()

            frac = ms / max_ms
            fill_w = max(4.0, bar_area_w * frac)
            r, g, b = _hex_to_rgb(color_hex)
            _draw_rounded_rect(ctx, left_label_w, cy, fill_w, bar_h, 5)
            ctx.set_source_rgb(r, g, b)
            ctx.fill()

            val_str = f"{ms:.2f} ms  ({speedup:.2f}×)"
            _draw_text(
                ctx, val_str, left_label_w + bar_area_w + 12, cy + bar_h * 0.5 - 7,
                "Fira Mono", True, 11.5, (0.92, 0.96, 1.0),
            )


class ComparisonChartWidget(Gtk.Box):
    """Widget GTK 3 baseado em Gtk.Image renderizado via pycairo offscreen."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.renderer = ComparisonChartRenderer()
        self._image = Gtk.Image()
        self._alloc_w = 720
        self._alloc_h = 180
        self.set_size_request(360, 175)
        self.pack_start(self._image, True, True, 0)
        self.connect("size-allocate", self._on_size_allocate)

    def set_results(self, results: List[dict], filter_title: str, resolution_label: str) -> None:
        self.renderer.set_results(results, filter_title, resolution_label)
        self._redraw()

    def _on_size_allocate(self, _widget: Gtk.Widget, alloc: Gdk.Rectangle) -> None:
        nw = max(320, alloc.width - 4)
        nh = max(160, alloc.height - 4)
        if abs(nw - self._alloc_w) >= 4 or abs(nh - self._alloc_h) >= 4:
            self._alloc_w = nw
            self._alloc_h = nh
            self._redraw()

    def _redraw(self) -> None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self._alloc_w, self._alloc_h)
        ctx = cairo.Context(surf)
        self.renderer.render(ctx, self._alloc_w, self._alloc_h)
        rgb = cairo_surface_to_rgb(surf)
        self._image.set_from_pixbuf(rgb_to_pixbuf(rgb))


class LiveFpsSparklineRenderer:
    """Renderizador pycairo para histórico em tempo real de FPS e latência."""

    def __init__(self, max_samples: int = 60) -> None:
        self.samples: Deque[Tuple[float, float, str]] = deque(maxlen=max_samples)

    def push_sample(self, total_ms: float, backend_label: str) -> None:
        fps = min(240.0, 1000.0 / max(0.05, total_ms))
        self.samples.append((total_ms, fps, backend_label))

    def clear(self) -> None:
        self.samples.clear()

    def render(self, ctx: cairo.Context, width: int, height: int) -> None:
        ctx.set_source_rgb(0.059, 0.090, 0.165)
        ctx.rectangle(0, 0, width, height)
        ctx.fill()

        _draw_rounded_rect(ctx, 6, 6, max(10, width - 12), max(10, height - 12), 10)
        ctx.set_source_rgb(0.094, 0.137, 0.220)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.20, 0.27, 0.38)
        ctx.set_line_width(1.0)
        ctx.stroke()

        _draw_text(
            ctx, "Monitor de Tempo Real — FPS e Latência (Webcam)",
            20, 14, "Fira Sans", True, 14.5, (0.94, 0.96, 0.99),
        )

        if len(self.samples) < 2:
            _draw_text(
                ctx,
                "Ative a Webcam para visualizar a curva de FPS e latência quadro a quadro.",
                width * 0.5, height * 0.5 - 8, "Fira Sans", False, 13.0, (0.58, 0.65, 0.76), align="center",
            )
            return

        fps_vals = [s[1] for s in self.samples]
        ms_vals = [s[0] for s in self.samples]
        curr_ms, curr_fps, curr_backend = self.samples[-1]
        avg_fps = sum(fps_vals) / len(fps_vals)
        avg_ms = sum(ms_vals) / len(ms_vals)

        _draw_text(
            ctx,
            f"Backend: {curr_backend}  |  Atual: {curr_fps:.1f} FPS ({curr_ms:.2f} ms)  |  Média: {avg_fps:.1f} FPS ({avg_ms:.2f} ms)",
            width - 20, 16, "Fira Mono", False, 11.5, (0.46, 0.78, 0.98), align="right",
        )

        pad_l, pad_r, pad_t, pad_b = 52, 24, 48, 22
        plot_w = max(40.0, width - pad_l - pad_r)
        plot_h = max(40.0, height - pad_t - pad_b)
        max_fps = max(75.0, max(fps_vals) * 1.15)

        for ref_fps, ref_col in [(30.0, (0.96, 0.62, 0.12)), (60.0, (0.22, 0.78, 0.45))]:
            if ref_fps <= max_fps:
                ry = pad_t + plot_h * (1.0 - ref_fps / max_fps)
                ctx.save()
                ctx.set_dash([5.0, 5.0])
                ctx.set_source_rgba(*ref_col, 0.55)
                ctx.set_line_width(1.2)
                ctx.move_to(pad_l, ry)
                ctx.line_to(pad_l + plot_w, ry)
                ctx.stroke()
                ctx.restore()
                _draw_text(ctx, f"{int(ref_fps)}", pad_l - 8, ry - 6, "Fira Mono", False, 10.5, ref_col, align="right")

        n = len(fps_vals)
        pts = [
            (
                pad_l + (i / max(1, n - 1)) * plot_w,
                pad_t + plot_h * (1.0 - min(1.0, val / max_fps)),
            )
            for i, val in enumerate(fps_vals)
        ]

        ctx.move_to(pts[0][0], pad_t + plot_h)
        for px, py in pts:
            ctx.line_to(px, py)
        ctx.line_to(pts[-1][0], pad_t + plot_h)
        ctx.close_path()
        grad = cairo.LinearGradient(0, pad_t, 0, pad_t + plot_h)
        grad.add_color_stop_rgba(0.0, 0.22, 0.74, 0.97, 0.35)
        grad.add_color_stop_rgba(1.0, 0.22, 0.74, 0.97, 0.02)
        ctx.set_source(grad)
        ctx.fill()

        ctx.move_to(*pts[0])
        for px, py in pts[1:]:
            ctx.line_to(px, py)
        ctx.set_source_rgb(0.22, 0.74, 0.97)
        ctx.set_line_width(2.2)
        ctx.stroke()


class LiveFpsSparklineWidget(Gtk.Box):
    """Widget GTK 3 para monitor de FPS da webcam."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.renderer = LiveFpsSparklineRenderer()
        self._image = Gtk.Image()
        self._alloc_w = 720
        self._alloc_h = 180
        self.set_size_request(360, 175)
        self.pack_start(self._image, True, True, 0)
        self.connect("size-allocate", self._on_size_allocate)

    def push_sample(self, total_ms: float, backend_label: str) -> None:
        self.renderer.push_sample(total_ms, backend_label)
        self._redraw()

    def clear(self) -> None:
        self.renderer.clear()
        self._redraw()

    def _on_size_allocate(self, _widget: Gtk.Widget, alloc: Gdk.Rectangle) -> None:
        nw = max(320, alloc.width - 4)
        nh = max(160, alloc.height - 4)
        if abs(nw - self._alloc_w) >= 4 or abs(nh - self._alloc_h) >= 4:
            self._alloc_w = nw
            self._alloc_h = nh
            self._redraw()

    def _redraw(self) -> None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self._alloc_w, self._alloc_h)
        ctx = cairo.Context(surf)
        self.renderer.render(ctx, self._alloc_w, self._alloc_h)
        rgb = cairo_surface_to_rgb(surf)
        self._image.set_from_pixbuf(rgb_to_pixbuf(rgb))
