"""Gera imagens PNG de teste em alta qualidade (HD, Full HD, 4K) usando Cairo + NumPy."""

from __future__ import annotations

import math
from pathlib import Path
import sys

import cairo
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.engine_bridge import save_image_rgb  # noqa: E402


def render_test_scene(width: int, height: int) -> np.ndarray:
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)
    ctx.scale(width / 1920.0, height / 1080.0)

    # 1. Céu em degradê pôr-do-sol / crepúsculo
    sky = cairo.LinearGradient(0, 0, 0, 720)
    sky.add_color_stop_rgb(0.0, 0.05, 0.11, 0.25)
    sky.add_color_stop_rgb(0.45, 0.14, 0.34, 0.58)
    sky.add_color_stop_rgb(0.82, 0.88, 0.48, 0.28)
    sky.add_color_stop_rgb(1.0, 0.98, 0.78, 0.42)
    ctx.rectangle(0, 0, 1920, 720)
    ctx.set_source(sky)
    ctx.fill()

    # 2. Sol com halo suave
    sun = cairo.RadialGradient(1420, 320, 10, 1420, 320, 290)
    sun.add_color_stop_rgba(0.0, 1.0, 0.98, 0.85, 1.0)
    sun.add_color_stop_rgba(0.25, 1.0, 0.82, 0.35, 0.9)
    sun.add_color_stop_rgba(1.0, 1.0, 0.50, 0.15, 0.0)
    ctx.arc(1420, 320, 290, 0, 2 * math.pi)
    ctx.set_source(sun)
    ctx.fill()

    # 3. Camadas de montanhas com variação de contraste
    mountain_layers = [
        (0.18, 0.24, 0.38, [(0, 620), (260, 440), (540, 540), (880, 390), (1210, 520), (1560, 430), (1920, 560), (1920, 720), (0, 720)]),
        (0.10, 0.16, 0.26, [(0, 680), (180, 550), (430, 620), (720, 490), (1050, 600), (1380, 470), (1700, 590), (1920, 530), (1920, 720), (0, 720)]),
    ]
    for r, g, b, pts in mountain_layers:
        ctx.move_to(*pts[0])
        for px, py in pts[1:]:
            ctx.line_to(px, py)
        ctx.close_path()
        ctx.set_source_rgb(r, g, b)
        ctx.fill()

    # 4. Lago inferior com reflexo gradiente
    lake = cairo.LinearGradient(0, 720, 0, 1080)
    lake.add_color_stop_rgb(0.0, 0.12, 0.22, 0.34)
    lake.add_color_stop_rgb(0.5, 0.08, 0.16, 0.28)
    lake.add_color_stop_rgb(1.0, 0.04, 0.08, 0.16)
    ctx.rectangle(0, 720, 1920, 360)
    ctx.set_source(lake)
    ctx.fill()

    # Linhas horizontais de reflexo no lago
    for ry in range(735, 1070, 14):
        alpha = 0.22 * (1.0 - (ry - 735) / 360.0)
        ctx.set_source_rgba(1.0, 0.72, 0.38, alpha)
        ctx.set_line_width(2.5)
        ctx.move_to(1180 - (ry - 735) * 0.4, ry)
        ctx.line_to(1660 + (ry - 735) * 0.4, ry)
        ctx.stroke()

    # 5. Pavilhão arquitetônico com linhas nítidas e janelas luminosas (ideal para Sobel/Sharpen/Emboss)
    buildings = [
        (110, 350, 160, 370, (0.09, 0.13, 0.20)),
        (295, 250, 210, 470, (0.07, 0.11, 0.18)),
        (535, 390, 155, 330, (0.11, 0.15, 0.23)),
        (715, 290, 185, 430, (0.08, 0.12, 0.20)),
    ]
    for bx, by, bw, bh, col in buildings:
        ctx.rectangle(bx, by, bw, bh)
        ctx.set_source_rgb(*col)
        ctx.fill()
        ctx.set_source_rgb(0.28, 0.42, 0.58)
        ctx.set_line_width(2.0)
        ctx.rectangle(bx, by, bw, bh)
        ctx.stroke()

        # Grade de janelas
        for wy in range(by + 18, by + bh - 24, 30):
            for wx in range(bx + 16, bx + bw - 22, 28):
                lit = ((wx * 7 + wy * 13) % 5) != 0
                if lit:
                    ctx.set_source_rgb(0.96, 0.78, 0.36)
                else:
                    ctx.set_source_rgb(0.14, 0.20, 0.30)
                ctx.rectangle(wx, wy, 16, 18)
                ctx.fill()

    # 6. Esferas tridimensionais e formas geométricas para avaliar Gaussian vs Bilateral
    spheres = [
        (1160, 620, 125, (0.15, 0.78, 0.96), (0.02, 0.20, 0.40)),
        (1410, 650, 95, (0.55, 0.88, 0.18), (0.10, 0.28, 0.04)),
        (1640, 635, 110, (0.98, 0.42, 0.32), (0.35, 0.07, 0.06)),
    ]
    for cx, cy, rad, c_light, c_dark in spheres:
        grad = cairo.RadialGradient(cx - rad * 0.35, cy - rad * 0.35, rad * 0.08, cx, cy, rad)
        grad.add_color_stop_rgb(0.0, 1.0, 1.0, 1.0)
        grad.add_color_stop_rgb(0.32, *c_light)
        grad.add_color_stop_rgb(1.0, *c_dark)
        ctx.arc(cx, cy, rad, 0, 2 * math.pi)
        ctx.set_source(grad)
        ctx.fill()

    # Padrão de calibração colorido de alto contraste no canto inferior esquerdo
    palette = [
        (0.95, 0.22, 0.22),
        (0.96, 0.65, 0.12),
        (0.20, 0.80, 0.45),
        (0.18, 0.68, 0.96),
        (0.65, 0.35, 0.95),
        (0.95, 0.95, 0.97),
    ]
    for idx, col in enumerate(palette):
        ctx.rectangle(95 + idx * 72, 820, 64, 150)
        ctx.set_source_rgb(*col)
        ctx.fill()
        ctx.set_source_rgb(0.05, 0.08, 0.12)
        ctx.set_line_width(2.5)
        ctx.rectangle(95 + idx * 72, 820, 64, 150)
        ctx.stroke()

    surface.flush()

    # Converter ARGB32 (little-endian BGRA) para RGB24 + leve ruído de sensor controlado
    buf = np.frombuffer(surface.get_data(), dtype=np.uint8).reshape((height, width, 4))
    rgb = buf[:, :, [2, 1, 0]].astype(np.int16)

    rng = np.random.default_rng(seed=2026)
    noise = rng.normal(0.0, 3.2, size=rgb.shape).astype(np.int16)
    rgb = np.clip(rgb + noise, 0, 255).astype(np.uint8)
    return np.ascontiguousarray(rgb)


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    targets = [
        ("sample_hd_1280x720.png", 1280, 720),
        ("sample_fhd_1920x1080.png", 1920, 1080),
        ("sample_4k_3840x2160.png", 3840, 2160),
    ]
    for filename, w, h in targets:
        out_path = out_dir / filename
        img = render_test_scene(w, h)
        save_image_rgb(img, out_path, "png")
        print(f"Gerado: {out_path} ({w}x{h})")


if __name__ == "__main__":
    main()
