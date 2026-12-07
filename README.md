# Entrega Organizada — PAVIC LAB / IMPACTLAB 2026

**Disciplina:** Tópicos Avançados em Programação  
**Professor:** Antonio Souto Rodriguez  
**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco

---

## Índice de Atividades (em ordem cronológica)

| Ordem | Pasta | Atividade | Principais Entregáveis |
| :---: | :--- | :--- | :--- |
| **01** | `01_Projeto_01_PAVIC_LAB_2026/` | **Projeto 01 — PAVIC LAB 2026** | Motor C++/CUDA (`src/`), GUI Python/Webcam (`app/`), testes (`tests/`), benchmarks (`results/`), Apresentação PPTX/PDF e Relatório DOCX/PDF (`docs/`) |
| **02** | `02_Projeto_Final_WindowsForms_ImpactLab_2025/` | **Projeto Final Windows Forms (ImpactLab / pavic_gui)** | Solução Visual Studio (`ImpactLab_gui_2025_project.sln`, `.vcxproj`, `.h`, `.cpp`, `.cu`), pacote pronto para envio (`ImpactLab_gui_2025_Grupo.zip`) e Apresentação de 8 slides (`docs/Apresentacao_Projeto_Final_ImpactLab_2025.pptx` e `.pdf`) |
| **03** | `03_Atividade_02_Criar_Imagem_PPM/` | **Atividade 02 — Criar Imagem PPM (P3)** | Código-fonte C++ (`criar_imagem_ppm.cpp`), imagem gerada (`imagem_criada.ppm`) e instruções (`README.md`) |
| **04** | `04_Atividade_02_STB_JPG_Sequencial_Multithread/` | **Atividade 02 — Processamento JPG com STB (Sequencial vs Multithread)** | Código-fonte C++ (`main.cpp`), headers STB (`include/`), imagem de entrada (`imagem.jpg`), saídas geradas (`saida_*.jpg` / `saida_*.png`) e instruções (`README.md`) |

---

## Como Compilar e Executar cada Atividade

### 1. Projeto 01 — PAVIC LAB 2026 (`01_Projeto_01_PAVIC_LAB_2026/`)
```bash
cd 01_Projeto_01_PAVIC_LAB_2026
make
./run_app.sh
```

### 2. Projeto Final Windows Forms (`02_Projeto_Final_WindowsForms_ImpactLab_2025/`)
- Abra `ImpactLab_gui_2025_project.sln` no **Visual Studio 2022** com suporte a C++/CLI e CUDA Toolkit, selecione `Release | x64` e compile (`Ctrl+Shift+B`).
- Para envio direto ao professor em arquivo compactado do projeto Visual Studio, utilize `ImpactLab_gui_2025_Grupo.zip`.
- A apresentação do projeto está em `docs/Apresentacao_Projeto_Final_ImpactLab_2025.pptx` (e `.pdf`).

### 3. Atividade 02 — Criar Imagem PPM (`03_Atividade_02_Criar_Imagem_PPM/`)
```bash
cd 03_Atividade_02_Criar_Imagem_PPM
g++ -O2 -std=c++17 -Wall -Wextra criar_imagem_ppm.cpp -o criar_imagem_ppm
./criar_imagem_ppm
```

### 4. Atividade 02 — STB Sequencial e Multithread (`04_Atividade_02_STB_JPG_Sequencial_Multithread/`)
```bash
cd 04_Atividade_02_STB_JPG_Sequencial_Multithread
g++ -O2 -std=c++17 -Wall -Wextra -pthread -Iinclude main.cpp -o stb_multithread
./stb_multithread imagem.jpg
```

---

## Envio para o GitHub

Este diretório já está inicializado com repositório Git local na branch `main`. Para publicar no seu GitHub após autenticar o GitHub CLI (`gh auth login`):

```bash
cd Entrega_PAVIC_IMPACTLAB_2026
gh auth login
gh repo create PAVIC-IMPACTLAB-2026 --public --source=. --push
```
