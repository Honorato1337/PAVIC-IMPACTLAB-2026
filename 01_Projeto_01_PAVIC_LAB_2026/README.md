# PROJETO 01 — PAVIC LAB 2026

**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco  
**Professor:** Antonio Souto Rodriguez

Aplicativo desktop interativo para exibição de imagens, captura em tempo real via webcam e aplicação de filtros digitais comparando **quatro abordagens de processamento**: **Sequencial (C++17)**, **Paralelo (OpenMP)**, **Multithread (`std::thread` Pool)** e **GPU NVIDIA CUDA**.

---

## Requisitos Atendidos

- **Exibição de imagens**: Carregamento de arquivos PNG, JPEG e BMP e visualização comparativa lado a lado (*Imagem Original* | *Imagem Filtrada*) com imagens de amostra em HD (`1280×720`), Full HD (`1920×1080`) e 4K UHD (`3840×2160`).
- **Botões de controle de filtro**: Grade interativa com **Original** + **8 filtros** (*Escala de Cinza*, *Negativo*, *Sépia*, *Sobel 3×3*, *Nitidez*, *Relevo*, *Gaussian 9×9*, *Bilateral 9×9*) e ajuste contínuo de intensidade (`0%–100%`).
- **Opção de processamento (CPU vs GPU)**: Seletor explícito de dispositivo (**CPU** vs **GPU CUDA**), seleção das **4 abordagens** e controle dinâmico do número de threads na CPU.
- **Tempo de execução e métricas**: Medição em tempo real de `total_ms`, `kernel_ms`, transferências PCIe (`h2d_ms` / `d2h_ms`), throughput (`MP/s`), FPS equivalente, speedup comparativo, gráfico embutido e exportação para CSV.
- **Webcam em tempo real**: Captura nativa Linux V4L2 (`/dev/video0`, formato `YUYV` via `mmap` + `select()` não-bloqueante) em thread dedicada com coalescência de quadros na UI, botão **Capturar Foto** e modo **Câmera Simulada** para demonstrações sem hardware físico.
- **Entregáveis completos**: Código-fonte integral, suíte de testes automatizados (`pytest`), benchmarks em 3 resoluções × 8 filtros × 4 backends, 7 gráficos analíticos, apresentação PowerPoint (`.pptx` + `.pdf`) e relatório técnico (`.docx` + `.pdf` + `.md`).

---

## Arquitetura e Estrutura de Arquivos

```text
pavic-lab-2026-projeto-01/
├── Makefile                          # Compilação mista g++ (-O3 -fopenmp) + nvcc (CUDA)
├── run_app.sh                        # Script launcher do aplicativo GTK 3
├── README.md
├── src/
│   ├── engine.h                      # Interface C-ABI exportada por libpavic_engine.so
│   ├── filter_math.h                 # Fórmulas __host__ __device__ compartilhadas entre CPU e CUDA
│   ├── cpu_filters.cpp               # Backends Sequencial, OpenMP e PersistentThreadPool (std::thread)
│   ├── cuda_filters.cu               # Kernels CUDA 2D com __shared__ memory (18×18 / 24×24) e __constant__
│   └── v4l2_camera.cpp               # Captura nativa V4L2 mmap YUYV→RGB24 + câmera sintética animada
├── app/
│   ├── __init__.py
│   ├── engine_bridge.py              # Ponte ctypes, helpers GdkPixbuf/NumPy e wrapper V4L2Camera
│   ├── charts_widget.py              # Gráficos comparativos e monitor FPS em pycairo -> Gtk.Image
│   └── main_window.py                # Interface GTK 3.24 Dark Lab Studio
├── assets/
│   ├── generate_samples.py           # Gerador das cenas de teste HD, Full HD e 4K
│   ├── sample_hd_1280x720.png
│   ├── sample_fhd_1920x1080.png
│   └── sample_4k_3840x2160.png
├── tests/
│   ├── test_engine.py                # Equivalência numérica (diff ≤ 1) nos 8 filtros × 4 backends + V4L2
│   └── test_gui_headless.py          # Round-trip Pixbuf (rowstride) e renderização offscreen pycairo
├── scripts/
│   ├── run_benchmarks.py             # Executa bateria completa (96 combinações) -> CSV & JSON
│   ├── generate_charts.py            # Renderiza os 7 gráficos e diagramas em results/charts/
│   ├── generate_pptx.py              # Gera docs/Apresentacao_PAVIC_LAB_2026.pptx (13 slides)
│   └── generate_report.py            # Gera docs/Relatorio_PAVIC_LAB_2026.docx e RELATORIO_TECNICO.md
├── results/
│   ├── benchmark_results.csv
│   ├── benchmark_summary.json
│   └── charts/chart_01..07*.png
└── docs/
    ├── Apresentacao_PAVIC_LAB_2026.pptx
    ├── Apresentacao_PAVIC_LAB_2026.pdf
    ├── Relatorio_PAVIC_LAB_2026.docx
    ├── Relatorio_PAVIC_LAB_2026.pdf
    └── RELATORIO_TECNICO.md
```

---

## Como Compilar, Executar e Validar

### 1. Compilar a Engine Nativa (`C++17 / OpenMP / CUDA / V4L2`)
```bash
make clean && make
```
Gera `build/libpavic_engine.so` (compilado com `g++ -O3 -fopenmp` e `nvcc -O3`).

### 2. Executar o Aplicativo Desktop (Wayland / X11)
```bash
./run_app.sh
```

### 3. Executar a Suíte de Testes Automatizados
```bash
python3 -m pytest -v tests/test_engine.py tests/test_gui_headless.py
```

### 4. Reproduzir Benchmarks, Gráficos, Apresentação e Relatório
```bash
python3 scripts/run_benchmarks.py
python3 scripts/generate_charts.py
python3 scripts/generate_pptx.py
python3 scripts/generate_report.py
```

---

## Resumo dos Resultados Reais (4K UHD — 3840×2160)

Execução comparativa entre **CPU (12 threads)** e **GPU (CUDA)**:

| Filtro (4K UHD) | Sequencial (ms) | OpenMP 12T (ms) | `std::thread` 12T (ms) | CUDA Total (ms) | CUDA Kernel (ms) | Speedup Total CUDA | Speedup Kernel CUDA |
|---|---:|---:|---:|---:|---:|---:|---:|
| Escala de Cinza | 32,32 | 31,24 | 27,90 | 11,58 | 0,50 | 2,79× | 64,9× |
| Negativo | 5,44 | 3,52 | 3,17 | 13,68 | 0,61 | 0,40× | 9,0× |
| Sépia | 56,11 | 55,93 | 12,13 | 43,52 | 0,35 | 1,29× | 159,1× |
| Sobel 3×3 | 134,10 | 28,42 | 35,46 | 11,89 | 0,57 | 11,28× | 237,3× |
| Nitidez | 81,72 | 29,25 | 26,23 | 11,61 | 0,52 | 7,04× | 156,2× |
| Relevo | 126,50 | 31,19 | 31,28 | 10,56 | 0,52 | 11,98× | 243,6× |
| Gaussian 9×9 | 1719,87 | 674,62 | 400,29 | 13,95 | 2,20 | **123,26×** | **782,4×** |
| Bilateral 9×9 | 8832,62 | 1565,92 | 1732,68 | 16,60 | 3,06 | **532,24×** | **2889,3×** |
