"""Gera os 7 gráficos e diagramas de alta resolução via pycairo a partir do benchmark real."""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Dict, List, Tuple

import cairo
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.engine_bridge import (  # noqa: E402
    ACTIVE_FILTERS,
    FILTER_META,
    BackendType,
    FilterType,
    PavicEngine,
    load_image_rgb,
)

# Paleta consistente em todo o projeto (gráficos, slides, relatório)
COL_BG = (0.976, 0.984, 0.996)       # #F9FBFE
COL_CARD = (1.0, 1.0, 1.0)
COL_BORDER = (0.82, 0.86, 0.92)
COL_GRID = (0.89, 0.92, 0.96)
COL_TEXT = (0.075, 0.118, 0.212)     # #131E36
COL_MUTED = (0.37, 0.44, 0.55)

COL_SEQ = (0.39, 0.45, 0.55)         # Cinza ardósia
COL_OMP = (0.01, 0.52, 0.78)         # Azul ciano
COL_THR = (0.52, 0.28, 0.85)         # Roxo std::thread
COL_CUDA_TOT = (0.42, 0.68, 0.0)     # Verde NVIDIA (Total)
COL_CUDA_KRN = (0.08, 0.55, 0.30)    # Verde esmeralda (Kernel)
COL_H2D = (0.95, 0.55, 0.10)         # Laranja H2D
COL_D2H = (0.86, 0.26, 0.32)         # Coral D2H


def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw_text(
    ctx: cairo.Context,
    text: str,
    x: float,
    y_top: float,
    size: float = 14.0,
    color: Tuple[float, float, float] = COL_TEXT,
    bold: bool = False,
    family: str = "Fira Sans",
    align: str = "left",
    angle_rad: float = 0.0,
) -> Tuple[float, float]:
    ctx.save()
    ctx.select_font_face(
        family,
        cairo.FONT_SLANT_NORMAL,
        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL,
    )
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    if abs(angle_rad) > 1e-4:
        ctx.translate(x, y_top)
        ctx.rotate(angle_rad)
        dx = -ext.width * 0.5 - ext.x_bearing if align == "center" else 0.0
        ctx.set_source_rgb(*color)
        ctx.move_to(dx, size * 0.4)
        ctx.show_text(text)
    else:
        dx = x
        if align == "right":
            dx = x - ext.width - ext.x_bearing
        elif align == "center":
            dx = x - ext.width * 0.5 - ext.x_bearing
        ctx.set_source_rgb(*color)
        ctx.move_to(dx, y_top + size * 0.9)
        ctx.show_text(text)
    ctx.restore()
    return ext.width, ext.height


def setup_canvas(w: int, h: int, title: str, subtitle: str) -> Tuple[cairo.ImageSurface, cairo.Context]:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(*COL_BG)
    ctx.rectangle(0, 0, w, h)
    ctx.fill()

    rounded_rect(ctx, 24, 20, w - 48, h - 40, 14)
    ctx.set_source_rgb(*COL_CARD)
    ctx.fill_preserve()
    ctx.set_source_rgb(*COL_BORDER)
    ctx.set_line_width(1.6)
    ctx.stroke()

    draw_text(ctx, title, 52, 38, size=27.0, color=COL_TEXT, bold=True)
    draw_text(ctx, subtitle, 52, 74, size=15.5, color=COL_MUTED, bold=False)
    return surf, ctx


def draw_legend(
    ctx: cairo.Context,
    items: List[Tuple[str, Tuple[float, float, float]]],
    x_right: float,
    y_top: float,
) -> None:
    spacing = 24
    item_widths = []
    ctx.save()
    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(14.0)
    for label, _ in items:
        item_widths.append(22 + ctx.text_extents(label).width + spacing)
    ctx.restore()

    cur_x = x_right - sum(item_widths) + spacing
    for (label, col), iw in zip(items, item_widths):
        rounded_rect(ctx, cur_x, y_top + 2, 16, 16, 4)
        ctx.set_source_rgb(*col)
        ctx.fill()
        draw_text(ctx, label, cur_x + 22, y_top, size=14.0, color=COL_TEXT, bold=True)
        cur_x += iw


def fmt_ms(ms: float) -> str:
    if ms >= 100.0:
        return f"{ms:.0f}"
    if ms >= 10.0:
        return f"{ms:.1f}"
    if ms >= 1.0:
        return f"{ms:.2f}"
    return f"{ms:.2f}"


def chart_01_fhd_execution_time(summary: dict, out_path: Path) -> None:
    W, H = 1600, 940
    hw = summary["hardware"]
    surf, ctx = setup_canvas(
        W, H,
        "Tempo de Execução por Filtro — Full HD (1920×1080, Escala Logarítmica)",
        f"CPU (Sequencial, OpenMP e std::thread — {hw['cpu_threads']} threads)  |  GPU (CUDA)  |  Menor é melhor",
    )

    records = [r for r in summary["records"] if r["resolution_key"] == "FHD"]
    series = [
        ("Sequencial (1T)", "SEQUENTIAL", "mean_total_ms", COL_SEQ),
        ("OpenMP (12T)", "OPENMP", "mean_total_ms", COL_OMP),
        ("std::thread (12T)", "MULTITHREAD", "mean_total_ms", COL_THR),
        ("CUDA Total (H2D+K+D2H)", "CUDA", "mean_total_ms", COL_CUDA_TOT),
        ("CUDA Kernel (GPU)", "CUDA", "mean_kernel_ms", COL_CUDA_KRN),
    ]
    draw_legend(ctx, [(s[0], s[3]) for s in series], W - 52, 108)

    pad_l, pad_r, pad_t, pad_b = 110, 56, 152, 128
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    log_min, log_max = math.log10(0.05), math.log10(5000.0)
    ticks = [0.1, 0.5, 1.0, 5.0, 10.0, 50.0, 100.0, 500.0, 1000.0, 3000.0]

    for tv in ticks:
        frac = (math.log10(tv) - log_min) / (log_max - log_min)
        gy = pad_t + plot_h * (1.0 - frac)
        ctx.set_source_rgb(*COL_GRID)
        ctx.set_line_width(1.2)
        ctx.move_to(pad_l, gy)
        ctx.line_to(pad_l + plot_w, gy)
        ctx.stroke()
        lbl = f"{tv:g} ms" if tv < 1000 else f"{int(tv)} ms"
        draw_text(ctx, lbl, pad_l - 12, gy - 8, size=13.0, color=COL_MUTED, family="Fira Mono", align="right")

    # Eixos
    ctx.set_source_rgb(0.45, 0.52, 0.62)
    ctx.set_line_width(1.6)
    ctx.move_to(pad_l, pad_t)
    ctx.line_to(pad_l, pad_t + plot_h)
    ctx.line_to(pad_l + plot_w, pad_t + plot_h)
    ctx.stroke()

    n_groups = len(records)
    group_w = plot_w / n_groups
    n_bars = len(series)
    inner_w = group_w * 0.80
    bar_w = inner_w / n_bars - 3.0

    for gi, rec in enumerate(records):
        gx = pad_l + gi * group_w + (group_w - inner_w) * 0.5
        for bi, (_lbl, bkey, field, col) in enumerate(series):
            val = max(0.05, float(rec["backends"][bkey][field]))
            frac = (math.log10(val) - log_min) / (log_max - log_min)
            frac = max(0.02, min(1.0, frac))
            bh = frac * plot_h
            bx = gx + bi * (bar_w + 3.0)
            by = pad_t + plot_h - bh

            rounded_rect(ctx, bx, by, bar_w, bh, 4)
            ctx.set_source_rgb(*col)
            ctx.fill()

            draw_text(
                ctx, fmt_ms(val), bx + bar_w * 0.5, by - 18,
                size=10.5, color=col, bold=True, family="Fira Mono", align="center",
            )

        draw_text(
            ctx, rec["filter_short"], pad_l + (gi + 0.5) * group_w, pad_t + plot_h + 16,
            size=14.5, color=COL_TEXT, bold=True, align="center",
        )
        draw_text(
            ctx, rec["filter_category"], pad_l + (gi + 0.5) * group_w, pad_t + plot_h + 39,
            size=12.0, color=COL_MUTED, align="center",
        )

    draw_text(
        ctx, "Nota: Valores em ms (média de 3–5 execuções após warmup). Escala logarítmica destaca diferenças de ~0,1 ms a >1.500 ms.",
        52, H - 56, size=12.5, color=COL_MUTED,
    )
    surf.write_to_png(str(out_path))


def chart_02_4k_speedup(summary: dict, out_path: Path) -> None:
    W, H = 1600, 940
    surf, ctx = setup_canvas(
        W, H,
        "Fator de Aceleração (Speedup vs CPU Sequencial) — 4K UHD (3840×2160)",
        "Comparação do ganho de desempenho em 8,29 Megapixels (OpenMP, std::thread, CUDA Total e CUDA Kernel; Maior é melhor)",
    )

    records = [r for r in summary["records"] if r["resolution_key"] == "4K"]
    series = [
        ("OpenMP (12T)", "OPENMP", "speedup_total", COL_OMP),
        ("std::thread (12T)", "MULTITHREAD", "speedup_total", COL_THR),
        ("CUDA Total (c/ PCIe)", "CUDA", "speedup_total", COL_CUDA_TOT),
        ("CUDA Kernel (GPU puro)", "CUDA", "speedup_kernel", COL_CUDA_KRN),
    ]
    draw_legend(ctx, [(s[0], s[3]) for s in series], W - 52, 108)

    pad_l, pad_r, pad_t, pad_b = 110, 56, 152, 128
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    max_sp = max(
        float(rec["backends"][bkey][fld])
        for rec in records
        for _, bkey, fld, _ in series
    )
    log_min = math.log10(1.0)
    log_max = math.log10(max(1000.0, max_sp * 1.6))

    for tv in [1, 2, 5, 10, 20, 50, 100, 250, 500, 1000, 2000]:
        if math.log10(tv) > log_max:
            continue
        frac = (math.log10(tv) - log_min) / (log_max - log_min)
        gy = pad_t + plot_h * (1.0 - frac)
        ctx.set_source_rgb(*COL_GRID)
        ctx.set_line_width(1.2)
        ctx.move_to(pad_l, gy)
        ctx.line_to(pad_l + plot_w, gy)
        ctx.stroke()
        draw_text(ctx, f"{tv}×", pad_l - 12, gy - 8, size=13.0, color=COL_MUTED, family="Fira Mono", align="right")

    ctx.set_source_rgb(0.45, 0.52, 0.62)
    ctx.set_line_width(1.6)
    ctx.move_to(pad_l, pad_t)
    ctx.line_to(pad_l, pad_t + plot_h)
    ctx.line_to(pad_l + plot_w, pad_t + plot_h)
    ctx.stroke()

    n_groups = len(records)
    group_w = plot_w / n_groups
    n_bars = len(series)
    inner_w = group_w * 0.78
    bar_w = inner_w / n_bars - 4.0

    for gi, rec in enumerate(records):
        gx = pad_l + gi * group_w + (group_w - inner_w) * 0.5
        for bi, (_lbl, bkey, field, col) in enumerate(series):
            val = max(1.0, float(rec["backends"][bkey][field]))
            frac = (math.log10(val) - log_min) / (log_max - log_min)
            bh = max(8.0, min(1.0, frac) * plot_h)
            bx = gx + bi * (bar_w + 4.0)
            by = pad_t + plot_h - bh

            rounded_rect(ctx, bx, by, bar_w, bh, 4)
            ctx.set_source_rgb(*col)
            ctx.fill()

            txt = f"{val:.0f}×" if val >= 50 else f"{val:.1f}×"
            draw_text(
                ctx, txt, bx + bar_w * 0.5, by - 19,
                size=11.5, color=col, bold=True, family="Fira Mono", align="center",
            )

        draw_text(
            ctx, rec["filter_short"], pad_l + (gi + 0.5) * group_w, pad_t + plot_h + 16,
            size=14.5, color=COL_TEXT, bold=True, align="center",
        )
        draw_text(
            ctx, rec["filter_category"], pad_l + (gi + 0.5) * group_w, pad_t + plot_h + 39,
            size=12.0, color=COL_MUTED, align="center",
        )

    draw_text(
        ctx, "Baseline 1× = CPU Sequencial (1 Thread). Em filtros 9×9 intensivos, o kernel GPU ultrapassa dezenas/centenas de vezes o desempenho sequencial.",
        52, H - 56, size=12.5, color=COL_MUTED,
    )
    surf.write_to_png(str(out_path))


def chart_03_resolution_scaling(summary: dict, out_path: Path) -> None:
    W, H = 1600, 940
    surf, ctx = setup_canvas(
        W, H,
        "Escalabilidade por Resolução: HD (0,92 MP) → Full HD (2,07 MP) → 4K (8,29 MP)",
        "Crescimento do tempo de execução em filtros de convolução pesada 9×9 (81 taps/pixel) — Escala Logarítmica",
    )

    series = [
        ("Sequencial (1T)", "SEQUENTIAL", "mean_total_ms", COL_SEQ),
        ("OpenMP (12T)", "OPENMP", "mean_total_ms", COL_OMP),
        ("std::thread (12T)", "MULTITHREAD", "mean_total_ms", COL_THR),
        ("CUDA Total", "CUDA", "mean_total_ms", COL_CUDA_TOT),
        ("CUDA Kernel", "CUDA", "mean_kernel_ms", COL_CUDA_KRN),
    ]
    draw_legend(ctx, [(s[0], s[3]) for s in series], W - 52, 108)

    panels = [
        ("GAUSSIAN_BLUR", "Filtro Gaussiano 9×9 (Convolução Linear)", 62, 770),
        ("BILATERAL", "Filtro Bilateral 9×9 (Não-Linear c/ exp())", 830, 1538),
    ]
    res_order = [("HD", "HD\n(1280×720)"), ("FHD", "Full HD\n(1920×1080)"), ("4K", "4K UHD\n(3840×2160)")]

    by_key: Dict[Tuple[str, str], dict] = {
        (r["resolution_key"], r["filter_name"]): r for r in summary["records"]
    }

    pad_t, pad_b = 180, 120
    plot_h = H - pad_t - pad_b
    log_min, log_max = math.log10(0.2), math.log10(12000.0)

    for fkey, ptitle, x0, x1 in panels:
        rounded_rect(ctx, x0, 146, x1 - x0, H - 208, 10)
        ctx.set_source_rgb(0.985, 0.990, 0.998)
        ctx.fill_preserve()
        ctx.set_source_rgb(*COL_BORDER)
        ctx.set_line_width(1.2)
        ctx.stroke()

        draw_text(ctx, ptitle, (x0 + x1) * 0.5, 160, size=17.0, color=COL_TEXT, bold=True, align="center")

        pl, pr = x0 + 82, x1 - 48
        pw = pr - pl
        pt = 212
        ph = H - pt - 132

        for tv in [0.5, 1, 5, 10, 50, 100, 500, 1000, 5000, 10000]:
            frac = (math.log10(tv) - log_min) / (log_max - log_min)
            if 0.0 <= frac <= 1.0:
                gy = pt + ph * (1.0 - frac)
                ctx.set_source_rgb(*COL_GRID)
                ctx.set_line_width(1.0)
                ctx.move_to(pl, gy)
                ctx.line_to(pr, gy)
                ctx.stroke()
                draw_text(ctx, f"{tv:g}", pl - 10, gy - 7, size=12.0, color=COL_MUTED, family="Fira Mono", align="right")

        ctx.set_source_rgb(0.45, 0.52, 0.62)
        ctx.set_line_width(1.4)
        ctx.move_to(pl, pt)
        ctx.line_to(pl, pt + ph)
        ctx.line_to(pr, pt + ph)
        ctx.stroke()

        xs = [pl + 45, pl + pw * 0.5, pr - 45]
        for idx, (rk, rlbl) in enumerate(res_order):
            lines = rlbl.split("\n")
            draw_text(ctx, lines[0], xs[idx], pt + ph + 14, size=14.0, color=COL_TEXT, bold=True, align="center")
            draw_text(ctx, lines[1], xs[idx], pt + ph + 34, size=11.5, color=COL_MUTED, align="center")

        for _lbl, bkey, fld, col in series:
            pts = []
            for idx, (rk, _) in enumerate(res_order):
                val = float(by_key[(rk, fkey)]["backends"][bkey][fld])
                frac = max(0.0, min(1.0, (math.log10(max(0.2, val)) - log_min) / (log_max - log_min)))
                py = pt + ph * (1.0 - frac)
                pts.append((xs[idx], py, val))

            ctx.set_source_rgb(*col)
            ctx.set_line_width(3.2)
            ctx.move_to(pts[0][0], pts[0][1])
            for px, py, _ in pts[1:]:
                ctx.line_to(px, py)
            ctx.stroke()

            for i_pt, (px, py, val) in enumerate(pts):
                ctx.arc(px, py, 6.0, 0, 2 * math.pi)
                ctx.set_source_rgb(*col)
                ctx.fill()
                ctx.arc(px, py, 2.5, 0, 2 * math.pi)
                ctx.set_source_rgb(1.0, 1.0, 1.0)
                ctx.fill()

                x_off = 0.0
                y_off = -22.0
                if _lbl == "OpenMP (12T)":
                    x_off = -34.0
                    y_off = 11.0
                elif _lbl == "std::thread (12T)":
                    x_off = 34.0
                    y_off = -19.0
                draw_text(
                    ctx, f"{fmt_ms(val)} ms", px + x_off, py + y_off,
                    size=11.0, color=col, bold=True, family="Fira Mono", align="center",
                )

    draw_text(
        ctx, "Eixo Y em milissegundos (log10). Mesmo em 4K UHD (8,29 MP), a GPU CUDA executa ambos os filtros abaixo de 20 ms.",
        52, H - 50, size=12.5, color=COL_MUTED,
    )
    surf.write_to_png(str(out_path))


def chart_04_cuda_pcie_breakdown(summary: dict, out_path: Path) -> None:
    W, H = 1600, 940
    surf, ctx = setup_canvas(
        W, H,
        "Análise do Gargalo PCIe na GPU CUDA — Decomposição H2D, Kernel e D2H (4K UHD)",
        "Proporção do tempo gasto em transferência PCI Express (Host / Device) versus computação real nos SMs da GPU",
    )

    draw_legend(
        ctx,
        [
            ("Host -> Device (H2D PCIe)", COL_H2D),
            ("Execução Kernel CUDA (GPU)", COL_CUDA_KRN),
            ("Device -> Host (D2H PCIe)", COL_D2H),
        ],
        W - 52, 108,
    )

    records = [r for r in summary["records"] if r["resolution_key"] == "4K"]
    pad_l, pad_r, pad_t, pad_b = 230, 330, 165, 86
    bar_w = W - pad_l - pad_r
    avail_h = H - pad_t - pad_b
    row_h = avail_h / len(records)
    bh = row_h * 0.56

    for idx, rec in enumerate(records):
        cuda = rec["backends"]["CUDA"]
        h2d = float(cuda["mean_h2d_ms"])
        krn = float(cuda["mean_kernel_ms"])
        d2h = float(cuda["mean_d2h_ms"])
        tot_gpu = max(1e-6, h2d + krn + d2h)

        cy = pad_t + idx * row_h + (row_h - bh) * 0.5

        draw_text(ctx, rec["filter_short"], pad_l - 18, cy + bh * 0.5 - 14, size=16.0, color=COL_TEXT, bold=True, align="right")
        draw_text(ctx, rec["filter_category"], pad_l - 18, cy + bh * 0.5 + 6, size=12.0, color=COL_MUTED, align="right")

        w_h2d = bar_w * (h2d / tot_gpu)
        w_krn = bar_w * (krn / tot_gpu)
        w_d2h = bar_w * (d2h / tot_gpu)

        segs = [
            (pad_l, w_h2d, COL_H2D, f"H2D {100*h2d/tot_gpu:.0f}%"),
            (pad_l + w_h2d, w_krn, COL_CUDA_KRN, f"Kernel {100*krn/tot_gpu:.0f}%"),
            (pad_l + w_h2d + w_krn, w_d2h, COL_D2H, f"D2H {100*d2h/tot_gpu:.0f}%"),
        ]
        for sx, sw, col, label in segs:
            ctx.set_source_rgb(*col)
            ctx.rectangle(sx, cy, sw, bh)
            ctx.fill()
            if sw > 95:
                draw_text(ctx, label, sx + sw * 0.5, cy + bh * 0.5 - 8, size=12.5, color=(1, 1, 1), bold=True, align="center")

        ctx.set_source_rgb(*COL_BORDER)
        ctx.set_line_width(1.2)
        ctx.rectangle(pad_l, cy, bar_w, bh)
        ctx.stroke()

        summary_txt = f"H2D {h2d:.2f} | K {krn:.2f} | D2H {d2h:.2f} ms"
        draw_text(ctx, summary_txt, pad_l + bar_w + 16, cy + bh * 0.5 - 9, size=13.0, color=COL_TEXT, bold=True, family="Fira Mono")

    draw_text(
        ctx, "Insight chave: Mesmo em 4K UHD, o barramento PCIe representa >80% do tempo total CUDA; nos filtros 9×9 o kernel sobe para 16–18%.",
        52, H - 50, size=13.0, color=COL_MUTED,
    )
    surf.write_to_png(str(out_path))


def chart_05_throughput_mpix(summary: dict, out_path: Path) -> None:
    W, H = 1600, 940
    surf, ctx = setup_canvas(
        W, H,
        "Viabilidade em Tempo Real — FPS Equivalente em Full HD (1920×1080)",
        "Taxa de quadros por segundo alcançada por abordagem (linhas tracejadas indicam limiares de 30 FPS e 60 FPS; Maior é melhor)",
    )

    records = [r for r in summary["records"] if r["resolution_key"] == "FHD"]
    series = [
        ("Sequencial (1T)", "SEQUENTIAL", COL_SEQ),
        ("OpenMP (12T)", "OPENMP", COL_OMP),
        ("std::thread (12T)", "MULTITHREAD", COL_THR),
        ("CUDA GPU (Total)", "CUDA", COL_CUDA_TOT),
    ]
    draw_legend(ctx, [(s[0], s[2]) for s in series], W - 52, 108)

    pad_l, pad_r, pad_t, pad_b = 110, 56, 152, 128
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    log_min, log_max = math.log10(0.3), math.log10(600.0)
    for tv in [0.5, 1, 5, 10, 30, 60, 120, 240, 500]:
        frac = (math.log10(tv) - log_min) / (log_max - log_min)
        gy = pad_t + plot_h * (1.0 - frac)
        if tv in (30, 60):
            ctx.save()
            ctx.set_dash([8.0, 6.0])
            ctx.set_source_rgb(0.85, 0.35, 0.08) if tv == 30 else ctx.set_source_rgb(0.05, 0.62, 0.28)
            ctx.set_line_width(2.2)
            ctx.move_to(pad_l, gy)
            ctx.line_to(pad_l + plot_w, gy)
            ctx.stroke()
            ctx.restore()
            lbl_col = (0.85, 0.35, 0.08) if tv == 30 else (0.05, 0.62, 0.28)
            draw_text(ctx, f"{tv} FPS", pad_l - 12, gy - 8, size=13.5, color=lbl_col, bold=True, family="Fira Mono", align="right")
        else:
            ctx.set_source_rgb(*COL_GRID)
            ctx.set_line_width(1.1)
            ctx.move_to(pad_l, gy)
            ctx.line_to(pad_l + plot_w, gy)
            ctx.stroke()
            draw_text(ctx, f"{tv:g}", pad_l - 12, gy - 8, size=12.5, color=COL_MUTED, family="Fira Mono", align="right")

    ctx.set_source_rgb(0.45, 0.52, 0.62)
    ctx.set_line_width(1.6)
    ctx.move_to(pad_l, pad_t)
    ctx.line_to(pad_l, pad_t + plot_h)
    ctx.line_to(pad_l + plot_w, pad_t + plot_h)
    ctx.stroke()

    n_groups = len(records)
    group_w = plot_w / n_groups
    inner_w = group_w * 0.78
    bar_w = inner_w / len(series) - 4.0

    for gi, rec in enumerate(records):
        gx = pad_l + gi * group_w + (group_w - inner_w) * 0.5
        for bi, (_lbl, bkey, col) in enumerate(series):
            fps = max(0.3, float(rec["backends"][bkey]["equivalent_fps"]))
            frac = max(0.02, min(1.0, (math.log10(fps) - log_min) / (log_max - log_min)))
            bh = frac * plot_h
            bx = gx + bi * (bar_w + 4.0)
            by = pad_t + plot_h - bh

            rounded_rect(ctx, bx, by, bar_w, bh, 4)
            ctx.set_source_rgb(*col)
            ctx.fill()

            txt = f"{fps:.0f}" if fps >= 20 else f"{fps:.1f}"
            draw_text(ctx, txt, bx + bar_w * 0.5, by - 18, size=11.0, color=col, bold=True, family="Fira Mono", align="center")

        draw_text(ctx, rec["filter_short"], pad_l + (gi + 0.5) * group_w, pad_t + plot_h + 16, size=14.5, color=COL_TEXT, bold=True, align="center")
        draw_text(ctx, rec["filter_category"], pad_l + (gi + 0.5) * group_w, pad_t + plot_h + 39, size=12.0, color=COL_MUTED, align="center")

    draw_text(
        ctx, "Somente a GPU CUDA mantém >60 FPS em Full HD mesmo nos filtros 9×9 (Gaussian e Bilateral).",
        52, H - 56, size=13.0, color=COL_MUTED,
    )
    surf.write_to_png(str(out_path))


def chart_06_filter_showcase(out_path: Path) -> None:
    W, H = 1600, 980
    surf, ctx = setup_canvas(
        W, H,
        "Catálogo Visual dos 8 Filtros Implementados na Engine Nativa",
        "Resultados reais processados em CUDA na imagem de teste HD (1280×720) — equivalência validada com CPU (diff ≤ 1)",
    )

    img = load_image_rgb(PROJECT_ROOT / "assets" / "sample_hd_1280x720.png")
    # Subamostra 2x (640x360) mantendo nitidez para o mosaico 3x3
    sub = np.ascontiguousarray(img[::2, ::2])

    engine = PavicEngine()
    engine.warmup_cuda()
    try:
        items = [FilterType.NONE] + ACTIVE_FILTERS
        cols, rows = 3, 3
        pad_x, pad_y = 48, 128
        gap_x, gap_y = 22, 22
        cell_w = (W - 2 * pad_x - (cols - 1) * gap_x) / cols
        cell_h = (H - pad_y - 38 - (rows - 1) * gap_y) / rows
        img_h_area = cell_h - 36

        for idx, ftype in enumerate(items):
            r_idx = idx // cols
            c_idx = idx % cols
            cx = pad_x + c_idx * (cell_w + gap_x)
            cy = pad_y + r_idx * (cell_h + gap_y)

            rounded_rect(ctx, cx, cy, cell_w, cell_h, 8)
            ctx.set_source_rgb(0.08, 0.12, 0.21)
            ctx.fill_preserve()
            ctx.set_source_rgb(*COL_BORDER)
            ctx.set_line_width(1.4)
            ctx.stroke()

            out_rgb, _ = engine.apply_filter(sub, ftype, BackendType.CUDA)
            sh, sw, _ = out_rgb.shape
            bgra = np.empty((sh, sw, 4), dtype=np.uint8)
            bgra[:, :, 0] = out_rgb[:, :, 2]
            bgra[:, :, 1] = out_rgb[:, :, 1]
            bgra[:, :, 2] = out_rgb[:, :, 0]
            bgra[:, :, 3] = 255
            img_surf = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, sw, sh, sw * 4)

            scale = min((cell_w - 8) / sw, (img_h_area - 6) / sh)
            dw, dh = sw * scale, sh * scale
            ox = cx + (cell_w - dw) * 0.5
            oy = cy + 6 + (img_h_area - dh) * 0.5

            ctx.save()
            ctx.translate(ox, oy)
            ctx.scale(scale, scale)
            ctx.set_source_surface(img_surf, 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
            ctx.paint()
            ctx.restore()

            f_short, _f_full, f_cat, _ = FILTER_META[ftype]
            draw_text(ctx, f_short, cx + 12, cy + img_h_area + 6, size=15.0, color=(0.95, 0.97, 1.0), bold=True)
            draw_text(ctx, f_cat, cx + cell_w - 12, cy + img_h_area + 8, size=12.5, color=(0.55, 0.78, 0.98), align="right")
    finally:
        engine.cleanup()

    surf.write_to_png(str(out_path))


def chart_07_architecture_diagram(summary: dict, out_path: Path) -> None:
    W, H = 1600, 920
    hw = summary["hardware"]
    surf, ctx = setup_canvas(
        W, H,
        "Arquitetura em Camadas do Aplicativo — PAVIC LAB 2026",
        "Separação limpa entre interface gráfica GTK 3, captura V4L2 em tempo real, ponte ABI C e backends paralelos CPU/GPU",
    )

    # 4 Camadas verticais
    layers = [
        (135, 150, (0.93, 0.96, 1.0), (0.01, 0.52, 0.78), "CAMADA 1 — INTERFACE GRÁFICA & AQUISIÇÃO (Python 3.14 + PyGObject GTK 3.24)"),
        (320, 145, (0.95, 0.94, 1.0), (0.45, 0.25, 0.80), "CAMADA 2 — CAMADA DE INTEGRAÇÃO C-ABI (app/engine_bridge.py via ctypes)"),
        (500, 215, (0.93, 0.99, 0.95), (0.10, 0.58, 0.32), "CAMADA 3 — ENGINE NATIVA DE ALTO DESEMPENHO (build/libpavic_engine.so)"),
        (750, 120, (0.95, 0.96, 0.98), (0.25, 0.33, 0.45), "CAMADA 4 — HARDWARE & DISPOSITIVOS DO SISTEMA"),
    ]

    for ly, lh, fill_c, border_c, ltitle in layers:
        rounded_rect(ctx, 56, ly, W - 112, lh, 12)
        ctx.set_source_rgb(*fill_c)
        ctx.fill_preserve()
        ctx.set_source_rgb(*border_c)
        ctx.set_line_width(2.0)
        ctx.stroke()
        draw_text(ctx, ltitle, 78, ly + 12, size=15.0, color=border_c, bold=True)

    # Blocos Camada 1
    c1_boxes = [
        (80, 185, 340, 82, "Controles & Filtros GTK 3", "Seletor CPU/GPU, 4 abordagens,\n8 filtros + intensidade (0–100%)"),
        (445, 185, 340, 82, "Visualizador Dual & Gráficos", "Original vs Filtrada em tempo real\n+ gráficos pycairo comparativos"),
        (810, 185, 340, 82, "Thread de Webcam Ao Vivo", "Leitura assíncrona V4L2 + fallback\nsimulado sem travar UI (GLib)"),
        (1175, 185, 345, 82, "Exportação & Benchmarks", "Comparativo automático 4x + CSV\n+ captura de foto instantânea"),
    ]
    for bx, by, bw, bh, bt, bd in c1_boxes:
        rounded_rect(ctx, bx, by, bw, bh, 8)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.70, 0.80, 0.92)
        ctx.set_line_width(1.3)
        ctx.stroke()
        draw_text(ctx, bt, bx + 14, by + 10, size=14.0, color=COL_TEXT, bold=True)
        for li, line in enumerate(bd.split("\n")):
            draw_text(ctx, line, bx + 14, by + 35 + li * 18, size=12.0, color=COL_MUTED)

    # Bloco Camada 2
    rounded_rect(ctx, 80, 368, W - 160, 78, 8)
    ctx.set_source_rgb(1, 1, 1)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.68, 0.60, 0.88)
    ctx.set_line_width(1.3)
    ctx.stroke()
    draw_text(
        ctx,
        "pavic_apply_filter()   |   pavic_get_hardware_info()   |   pavic_cuda_warmup()   |   pavic_cam_open/read_rgb/close()",
        W * 0.5, 380, size=15.0, color=COL_TEXT, bold=True, family="Fira Mono", align="center",
    )
    draw_text(
        ctx,
        "Arrays NumPy RGB24 contíguos passados por ponteiro direto (zero cópia extra Python) + struct ExecutionMetrics (total_ms, kernel_ms, h2d_ms, d2h_ms)",
        W * 0.5, 412, size=13.0, color=COL_MUTED, align="center",
    )

    # Blocos Camada 3 (4 backends + V4L2)
    c3_boxes = [
        (80, 548, 270, 145, "1. CPU Sequencial", COL_SEQ, "C++17 Single-Thread\nLoops determinísticos\nBaseline 1× (steady_clock)"),
        (370, 548, 270, 145, "2. CPU OpenMP", COL_OMP, f"g++ -O3 -fopenmp\n#pragma omp parallel for\nschedule(static) ({hw['cpu_threads']}T)"),
        (660, 548, 270, 145, "3. std::thread Pool", COL_THR, f"Pool Persistente C++17\nmutex + condition_variable\nZero fork overhead ({hw['cpu_threads']}T)"),
        (950, 548, 290, 145, "4. CUDA GPU (nvcc)", COL_CUDA_TOT, "CUDA C++ | Shared Mem 24×24\n__constant__ kernels 9×9\ncudaEvent_t H2D/K/D2H"),
        (1260, 548, 260, 145, "Captura V4L2", (0.85, 0.45, 0.08), "V4L2_MEMORY_MMAP (4 bufs)\nYUYV 4:2:2 → RGB24\n+ Modo Simulado 60 FPS"),
    ]
    for bx, by, bw, bh, bt, col, bd in c3_boxes:
        rounded_rect(ctx, bx, by, bw, bh, 8)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(*col)
        ctx.set_line_width(2.0)
        ctx.stroke()
        rounded_rect(ctx, bx, by, bw, 34, 8)
        ctx.set_source_rgb(*col)
        ctx.fill()
        draw_text(ctx, bt, bx + bw * 0.5, by + 8, size=14.0, color=(1, 1, 1), bold=True, align="center")
        for li, line in enumerate(bd.split("\n")):
            draw_text(ctx, line, bx + 14, by + 50 + li * 26, size=13.0, color=COL_TEXT)

    # Blocos Camada 4
    c4_boxes = [
        (80, 792, 540, 62, f"CPU Host (Execução Sequencial e Multi-Core — {hw['cpu_threads']} Threads)"),
        (640, 792, 540, 62, "GPU Device (Aceleração Paralela CUDA via PCIe)"),
        (1200, 792, 320, 62, "Webcam V4L2: /dev/video0 (UVC)"),
    ]
    for bx, by, bw, bh, bt in c4_boxes:
        rounded_rect(ctx, bx, by, bw, bh, 8)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.38, 0.45, 0.55)
        ctx.set_line_width(1.3)
        ctx.stroke()
        draw_text(ctx, bt, bx + bw * 0.5, by + 20, size=13.5, color=COL_TEXT, bold=True, align="center")

    # Setas conectoras entre camadas
    for ax in [350, 800, 1250]:
        for y_top, y_bot in [(285, 320), (465, 500), (715, 750)]:
            ctx.set_source_rgb(0.35, 0.42, 0.54)
            ctx.set_line_width(2.2)
            ctx.move_to(ax, y_top)
            ctx.line_to(ax, y_bot - 6)
            ctx.stroke()
            ctx.move_to(ax - 6, y_bot - 12)
            ctx.line_to(ax, y_bot - 2)
            ctx.line_to(ax + 6, y_bot - 12)
            ctx.close_path()
            ctx.fill()

    surf.write_to_png(str(out_path))


def main() -> None:
    summary_path = PROJECT_ROOT / "results" / "benchmark_summary.json"
    with open(summary_path, "r", encoding="utf-8") as fh:
        summary = json.load(fh)

    charts_dir = PROJECT_ROOT / "results" / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    chart_01_fhd_execution_time(summary, charts_dir / "chart_01_fhd_execution_time.png")
    chart_02_4k_speedup(summary, charts_dir / "chart_02_4k_speedup.png")
    chart_03_resolution_scaling(summary, charts_dir / "chart_03_resolution_scaling.png")
    chart_04_cuda_pcie_breakdown(summary, charts_dir / "chart_04_cuda_pcie_breakdown.png")
    chart_05_throughput_mpix(summary, charts_dir / "chart_05_throughput_mpix.png")
    chart_06_filter_showcase(charts_dir / "chart_06_filter_showcase.png")
    chart_07_architecture_diagram(summary, charts_dir / "chart_07_architecture_diagram.png")

    for p in sorted(charts_dir.glob("*.png")):
        print(f"Gráfico gerado: {p} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
