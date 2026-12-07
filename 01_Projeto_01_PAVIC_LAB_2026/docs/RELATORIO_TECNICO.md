# Relatório Técnico — PROJETO 01: PAVIC LAB 2026

**Aplicativo de Processamento de Imagens e Análise Comparativa de Desempenho (Sequencial, OpenMP, `std::thread` e CUDA)**

**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco  
**Professor:** Antonio Souto Rodriguez

## Ambiente de Execução
- **CPU Host:** CPU Multi-Core (12 threads lógicas — Sequencial, OpenMP e `std::thread`)
- **GPU Device:** Aceleração Paralela via CUDA
- **Toolchain:** `g++ (-O3 -fopenmp)`, `nvcc (-O3)`, Python 3.14 + GTK 3.24 + pycairo + V4L2

## Arquitetura e Resultados Visuais
![Arquitetura do Aplicativo](../results/charts/chart_07_architecture_diagram.png)

![Catálogo dos 8 Filtros](../results/charts/chart_06_filter_showcase.png)

## Resultados Experimentais — Full HD (1920×1080)

| Filtro | Seq (ms) | OpenMP 12T (ms / ×) | std::thread 12T (ms / ×) | CUDA Total (ms / ×) | CUDA Kernel (ms / ×) |
|---|---:|---:|---:|---:|---:|
| Escala de Cinza | 4.18 | 1.72 (2.43×) | 1.95 (2.15×) | 3.66 (1.14×) | 0.16 (26.8×) |
| Negativo | 1.86 | 0.85 (2.18×) | 1.25 (1.49×) | 3.74 (0.50×) | 0.10 (17.8×) |
| Sépia | 8.23 | 9.23 (0.89×) | 4.76 (1.73×) | 3.29 (2.50×) | 0.11 (74.7×) |
| Sobel 3×3 | 27.38 | 9.36 (2.92×) | 10.86 (2.52×) | 3.60 (7.61×) | 0.43 (63.1×) |
| Nitidez | 44.90 | 6.17 (7.28×) | 7.23 (6.21×) | 3.18 (14.12×) | 0.16 (288.1×) |
| Relevo | 48.41 | 9.63 (5.03×) | 9.51 (5.09×) | 2.78 (17.43×) | 0.15 (318.3×) |
| Gaussian 9×9 | 240.47 | 116.89 (2.06×) | 142.05 (1.69×) | 3.74 (64.36×) | 0.60 (398.6×) |
| Bilateral 9×9 | 2028.62 | 973.65 (2.08×) | 1329.82 (1.52×) | 3.95 (512.95×) | 0.73 (2795.0×) |

![Tempo Full HD](../results/charts/chart_01_fhd_execution_time.png)

## Resultados Experimentais — 4K UHD (3840×2160)

| Filtro | Seq (ms) | OpenMP 12T (ms / ×) | std::thread 12T (ms / ×) | CUDA Total (ms / ×) | CUDA Kernel (ms / ×) |
|---|---:|---:|---:|---:|---:|
| Escala de Cinza | 32.32 | 31.24 (1.03×) | 27.90 (1.16×) | 11.58 (2.79×) | 0.50 (64.9×) |
| Negativo | 5.44 | 3.52 (1.54×) | 3.17 (1.72×) | 13.68 (0.40×) | 0.61 (9.0×) |
| Sépia | 56.11 | 55.93 (1.00×) | 12.13 (4.63×) | 43.52 (1.29×) | 0.35 (159.1×) |
| Sobel 3×3 | 134.10 | 28.42 (4.72×) | 35.46 (3.78×) | 11.89 (11.28×) | 0.57 (237.3×) |
| Nitidez | 81.72 | 29.25 (2.79×) | 26.23 (3.12×) | 11.61 (7.04×) | 0.52 (156.2×) |
| Relevo | 126.50 | 31.19 (4.06×) | 31.28 (4.04×) | 10.56 (11.98×) | 0.52 (243.6×) |
| Gaussian 9×9 | 1719.87 | 674.62 (2.55×) | 400.29 (4.30×) | 13.95 (123.26×) | 2.20 (782.4×) |
| Bilateral 9×9 | 8832.62 | 1565.92 (5.64×) | 1732.68 (5.10×) | 16.60 (532.24×) | 3.06 (2889.3×) |

![Speedup 4K](../results/charts/chart_02_4k_speedup.png)

![Escalabilidade](../results/charts/chart_03_resolution_scaling.png)

![Breakdown PCIe CUDA](../results/charts/chart_04_cuda_pcie_breakdown.png)

![Throughput FPS](../results/charts/chart_05_throughput_mpix.png)

## Principais Conclusões
- **Bilateral 9×9 em 4K:** cai de **8832.62 ms** (CPU Sequencial) para **16.60 ms** na GPU CUDA (**532.24×** total / **2889.3×** kernel).
- **Negativo em Full HD:** CPU OpenMP atinge **0.85 ms** contra **3.74 ms** na GPU CUDA devido à sobrecarga do barramento PCIe.
- Todos os 14 testes unitários e de integração (`pytest -v`) passaram com equivalência numérica `max_abs_diff <= 1` entre os 4 backends.
