# Projeto Final — Tópicos Avançados em Programação (`IMPACTLAB.2025 / pavic_gui_2026`)

**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco  
**Professor:** Antonio Souto Rodriguez  

Aplicação em **Windows Forms (C++/CLI + C++17 + CUDA)** que demonstra, na prática, as diferenças de desempenho entre o processamento de imagens na **CPU (Single-Thread e Multi-Thread via `std::thread`)** e na **GPU (CUDA)**.

---

## Principais Correções Realizadas na Base (`pavic_gui_2024`)

1. **`pavic_gui_2024.vcxproj`**:
   - Incluído `CudaProcessor.cu` como `<CudaCompile>`, `ImageProcessorWrapper.cpp` como `<ClCompile>` e `CudaProcessor.h` / `ImageProcessorWrapper.h` como `<ClInclude>`.
   - Configurados `CompileAsManaged=false` para `cpuProcessor.cpp` e `VideoCaptureNative.cpp` (eliminando o erro **C1189** de `<thread>` sob `/clr`).
   - Adicionadas detecção automática de *BuildCustomizations* do CUDA, `cudart.lib`, bibliotecas do Windows Media Foundation, `<SubSystem>Windows</SubSystem>` e `<EntryPointSymbol>main</EntryPointSymbol>`.
2. **`Pavic_gui_2024_Form.h`**:
   - Removida a inclusão direta de `<thread>` em arquivo `/clr`, a função duplicada `bt_filter_Sepia_MultiThread_Click` (erro **C2084**) e a captura inválida de handles gerenciados dentro de lambdas C++ nativas.
   - Implementado o método ausente `btCuda_Click` e adicionada validação de imagem nula em todos os botões.
3. **`cpuProcessor.h/.cpp` e `CudaProcessor.h/.cu`**:
   - Corrigidos construtor ausente (erro **LNK2019**), declaração de `cpuapplyBW` / `applyMixedFilter`, `cudaError_t` sem header CUDA no `.h` (erro **C2061**), ordenação correta de canais **BGR/BGRA** e respeito ao `stride` de 4 bytes do `Bitmap` do Windows.
4. **`ImageProcessorWrapper.h/.cpp`**:
   - Removida a dependência externa de OpenCV (`opencv2/opencv.hpp`), implementando `GenerateHistogramImage` via `System::Drawing::Graphics`, `ApplyMixedFilterToBitmap` e o método unificado `ProcessBitmap`.

---

## Funcionalidades Implementadas

- **Filtros em CPU (Single-Thread e Multi-Thread) e GPU (CUDA)**:
  - **Sépia** (CPU 1T, Multi-Thread e CUDA `Filter Sepia - CUDA`)
  - **Preto e Branco**
  - **Gaussian Blur 9×9** *(novo filtro em CUDA + CPU/MT)*
  - **Detecção de Bordas Sobel 3×3** *(novo filtro em CUDA + CPU/MT)*
  - **Inversão de Cores** *(novo filtro em CUDA + CPU/MT)*
  - **Filtro Misto por Quadrantes (CUDA)**
- **Temporizadores de Alta Precisão**: medição com `std::chrono::high_resolution_clock` (e `cudaEvent_t` na GPU separando kernel e transferência PCIe), exibida em **ms** na interface.
- **Comparação Lado a Lado**: 3 painéis simultâneos (*Imagem Original* | *Comparação CPU / Multi-Thread* | *Resultado GPU CUDA*) e botão **Comparar CPU vs Multi-Thread vs CUDA** com tabela histórica de tempos e *Speedup*.
- **Atividade Extra — Vídeo e Webcam em Tempo Real (FPS)**: leitura nativa via **Windows Media Foundation** (`IMFSourceReader`, sem OpenCV), além de modo **Vídeo Demo** sintético, com seleção dinâmica de filtro, modo de processamento (CPU 1T / Multi-Thread / CUDA) e exibição de **FPS** ao vivo.

---

## Como Compilar e Executar no Visual Studio (Windows)

1. Abra **`ImpactLab_gui_2025_project.sln`** no **Visual Studio 2022** (com o *CUDA Toolkit* instalado e suporte *C++/CLI*).
2. Selecione a configuração **`Release`** e a plataforma **`x64`** (ou `Debug | x64`).
3. Pressione **`Ctrl + Shift + B`** para compilar e **`F5`** para executar.
4. *(Opcional)* A imagem `pavic_gui_2024/images/apple.jpg` é copiada automaticamente no *Post-Build* e carregada na inicialização para facilitar os testes imediatos.
