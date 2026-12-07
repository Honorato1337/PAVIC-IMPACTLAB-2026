"""Executa a suíte completa de benchmarks (3 resoluções × 8 filtros × 4 abordagens)."""

from __future__ import annotations

import csv
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Dict, List

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.engine_bridge import (  # noqa: E402
    ACTIVE_FILTERS,
    BACKEND_META,
    FILTER_META,
    BackendType,
    FilterType,
    PavicEngine,
    load_image_rgb,
)


def main() -> None:
    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    engine = PavicEngine()
    hw = engine.get_hardware_info()
    print("=== Hardware Detectado ===")
    print(f"CPU: {hw.cpu_model} ({hw.cpu_threads} threads lógicas, OpenMP max={hw.omp_max_threads})")
    print(f"GPU: {hw.gpu_name} (CC {hw.gpu_cc_major}.{hw.gpu_cc_minor}, {hw.gpu_sm_count} SMs, {hw.gpu_vram_mb:.0f} MiB)")

    if hw.cuda_available:
        assert engine.warmup_cuda(), "Falha no warmup CUDA"

    resolutions = [
        ("HD", "1280x720", PROJECT_ROOT / "assets" / "sample_hd_1280x720.png"),
        ("FHD", "1920x1080", PROJECT_ROOT / "assets" / "sample_fhd_1920x1080.png"),
        ("4K", "3840x2160", PROJECT_ROOT / "assets" / "sample_4k_3840x2160.png"),
    ]

    backends = [
        BackendType.SEQUENTIAL,
        BackendType.OPENMP,
        BackendType.MULTITHREAD,
        BackendType.CUDA,
    ]

    num_threads = hw.cpu_threads
    csv_rows: List[dict] = []
    structured_records: List[dict] = []

    try:
        for res_key, res_label, img_path in resolutions:
            img = load_image_rgb(img_path)
            h, w, _ = img.shape
            mpix = (w * h) / 1e6
            print(f"\n--- Benchmarking {res_key} ({w}x{h}, {mpix:.2f} MP) ---")

            for ftype in ACTIVE_FILTERS:
                f_short, f_full, f_cat, _ = FILTER_META[ftype]
                seq_mean_ms = None
                filter_entry = {
                    "resolution_key": res_key,
                    "resolution_label": res_label,
                    "width": w,
                    "height": h,
                    "megapixels": mpix,
                    "filter_id": int(ftype),
                    "filter_name": ftype.name,
                    "filter_short": f_short,
                    "filter_full": f_full,
                    "filter_category": f_cat,
                    "backends": {},
                }

                for btype in backends:
                    b_short, b_full, dev, color = BACKEND_META[btype]
                    # Warmup inicial + medição adaptativa
                    _, warm_m = engine.apply_filter(img, ftype, btype, num_threads=num_threads, intensity=1.0)
                    if warm_m.total_ms > 500.0:
                        warmups, repeats = 1, 3
                    else:
                        warmups, repeats = 2, 5

                    for _ in range(warmups - 1):
                        engine.apply_filter(img, ftype, btype, num_threads=num_threads, intensity=1.0)

                    totals, kernels, h2ds, d2hs = [], [], [], []
                    threads_used = 1
                    for _ in range(repeats):
                        _, m = engine.apply_filter(img, ftype, btype, num_threads=num_threads, intensity=1.0)
                        totals.append(m.total_ms)
                        kernels.append(m.kernel_ms)
                        h2ds.append(m.h2d_ms)
                        d2hs.append(m.d2h_ms)
                        threads_used = m.threads_used

                    mean_total = float(np.mean(totals))
                    std_total = float(np.std(totals))
                    min_total = float(np.min(totals))
                    mean_kernel = float(np.mean(kernels))
                    mean_h2d = float(np.mean(h2ds))
                    mean_d2h = float(np.mean(d2hs))

                    if btype == BackendType.SEQUENTIAL:
                        seq_mean_ms = mean_total

                    speedup_total = (seq_mean_ms / mean_total) if (seq_mean_ms and mean_total > 0) else 1.0
                    speedup_kernel = (seq_mean_ms / mean_kernel) if (seq_mean_ms and mean_kernel > 0) else 1.0
                    cpu_eff_pct = (
                        (speedup_total / threads_used) * 100.0
                        if dev == "CPU" and threads_used > 0
                        else None
                    )
                    mpix_s = mpix / (mean_total / 1000.0) if mean_total > 0 else 0.0
                    fps_eq = 1000.0 / mean_total if mean_total > 0 else 0.0
                    pcie_pct = (
                        ((mean_h2d + mean_d2h) / mean_total) * 100.0
                        if btype == BackendType.CUDA and mean_total > 0
                        else 0.0
                    )

                    rec = {
                        "backend_id": int(btype),
                        "backend_name": btype.name,
                        "backend_short": b_short,
                        "backend_full": b_full,
                        "device": dev,
                        "color": color,
                        "threads_used": threads_used,
                        "repeats": repeats,
                        "mean_total_ms": round(mean_total, 4),
                        "std_total_ms": round(std_total, 4),
                        "min_total_ms": round(min_total, 4),
                        "mean_kernel_ms": round(mean_kernel, 4),
                        "mean_h2d_ms": round(mean_h2d, 4),
                        "mean_d2h_ms": round(mean_d2h, 4),
                        "speedup_total": round(speedup_total, 3),
                        "speedup_kernel": round(speedup_kernel, 3),
                        "cpu_efficiency_pct": round(cpu_eff_pct, 2) if cpu_eff_pct is not None else None,
                        "mpix_per_sec": round(mpix_s, 2),
                        "equivalent_fps": round(fps_eq, 2),
                        "pcie_overhead_pct": round(pcie_pct, 2),
                    }
                    filter_entry["backends"][btype.name] = rec

                    csv_rows.append({
                        "resolution_key": res_key,
                        "resolution": res_label,
                        "width": w,
                        "height": h,
                        "filter_name": ftype.name,
                        "filter_label": f_short,
                        "category": f_cat,
                        "backend_name": btype.name,
                        "backend_label": b_short,
                        "device": dev,
                        "threads_used": threads_used,
                        "repeats": repeats,
                        "mean_total_ms": rec["mean_total_ms"],
                        "std_total_ms": rec["std_total_ms"],
                        "min_total_ms": rec["min_total_ms"],
                        "mean_kernel_ms": rec["mean_kernel_ms"],
                        "mean_h2d_ms": rec["mean_h2d_ms"],
                        "mean_d2h_ms": rec["mean_d2h_ms"],
                        "speedup_total": rec["speedup_total"],
                        "speedup_kernel": rec["speedup_kernel"],
                        "cpu_efficiency_pct": rec["cpu_efficiency_pct"] if rec["cpu_efficiency_pct"] is not None else "",
                        "mpix_per_sec": rec["mpix_per_sec"],
                        "equivalent_fps": rec["equivalent_fps"],
                        "pcie_overhead_pct": rec["pcie_overhead_pct"],
                    })

                b_map = filter_entry["backends"]
                print(
                    f"  {f_short:<15} | Seq={b_map['SEQUENTIAL']['mean_total_ms']:8.2f}ms | "
                    f"OMP={b_map['OPENMP']['mean_total_ms']:7.2f}ms ({b_map['OPENMP']['speedup_total']:5.2f}x) | "
                    f"Thr={b_map['MULTITHREAD']['mean_total_ms']:7.2f}ms ({b_map['MULTITHREAD']['speedup_total']:5.2f}x) | "
                    f"CUDA={b_map['CUDA']['mean_total_ms']:6.2f}ms (K={b_map['CUDA']['mean_kernel_ms']:5.2f}ms, "
                    f"{b_map['CUDA']['speedup_total']:6.2f}x / K:{b_map['CUDA']['speedup_kernel']:7.1f}x)"
                )
                structured_records.append(filter_entry)

    finally:
        engine.cleanup()

    csv_path = results_dir / "benchmark_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "hardware": asdict(hw),
        "cpu_threads_benchmarked": num_threads,
        "records": structured_records,
    }
    json_path = results_dir / "benchmark_summary.json"
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    print(f"\nSalvo CSV: {csv_path}")
    print(f"Salvo JSON: {json_path}")


if __name__ == "__main__":
    main()
