"""Gera a apresentação OOXML PowerPoint (.pptx) do Projeto Final ImpactLab 2025 / PAVIC GUI 2026."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
from xml.sax.saxutils import escape
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SLIDE_W_EMU = 12192000  # 13.333 in (16:9)
SLIDE_H_EMU = 6858000   # 7.5 in
EMU_PER_IN = 914400

NAVY_DARK = "0B1120"
NAVY_HEADER = "0F172A"
SLATE_BG = "F8FAFC"
CARD_WHITE = "FFFFFF"
CARD_TINT = "F1F5F9"
BORDER_GRAY = "CBD5E1"
TEXT_DARK = "0F172A"
TEXT_MUTED = "475569"
BLUE_ACCENT = "0284C7"
CYAN_BRIGHT = "38BDF8"
PURPLE_ACCENT = "7C3AED"
NVIDIA_GREEN = "65A30D"
EMERALD_GREEN = "059669"
AMBER_ACCENT = "D97706"


def esc(val: object) -> str:
    return escape(str(val), {'"': "&quot;", "'": "&apos;"})


def emu(inches: float) -> int:
    return int(round(inches * EMU_PER_IN))


class SlideBuilder:
    def __init__(self) -> None:
        self._shape_id = 2
        self._shapes_xml: List[str] = []

    def _next_id(self) -> int:
        sid = self._shape_id
        self._shape_id += 1
        return sid

    def add_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill_hex: str,
        border_hex: Optional[str] = None,
        border_pt: float = 1.0,
        rounded: bool = True,
    ) -> None:
        sid = self._next_id()
        geom = "roundRect" if rounded else "rect"
        av_lst = '<a:avLst><a:gd name="adj" fmla="val 3500"/></a:avLst>' if rounded else "<a:avLst/>"
        if border_hex:
            ln = f'<a:ln w="{int(border_pt * 12700)}"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill></a:ln>'
        else:
            ln = "<a:ln><a:noFill/></a:ln>"

        xml = f"""<p:sp>
  <p:nvSpPr>
    <p:cNvPr id="{sid}" name="Shape{sid}"/>
    <p:cNvSpPr/>
    <p:nvPr/>
  </p:nvSpPr>
  <p:spPr>
    <a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>
    <a:prstGeom prst="{geom}">{av_lst}</a:prstGeom>
    <a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>
    {ln}
  </p:spPr>
  <p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="pt-BR"/></a:p></p:txBody>
</p:sp>"""
        self._shapes_xml.append(xml)

    def add_textbox(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        paragraphs: List[dict],
        valign: str = "t",
        margin_lr: float = 0.08,
        margin_tb: float = 0.05,
    ) -> None:
        sid = self._next_id()
        p_xmls: List[str] = []
        for p in paragraphs:
            text = p.get("text", "")
            size_pt = p.get("size", 13)
            bold = "1" if p.get("bold", False) else "0"
            color = p.get("color", TEXT_DARK)
            align = p.get("align", "l")
            font = p.get("font", "Fira Sans")
            space_after = int(p.get("space_after", 4) * 100)
            p_xmls.append(f"""<a:p>
      <a:pPr algn="{align}"><a:spcAft><a:spcPts val="{space_after}"/></a:spcAft></a:pPr>
      <a:r>
        <a:rPr lang="pt-BR" sz="{int(size_pt * 100)}" b="{bold}" dirty="0">
          <a:solidFill><a:srgbClr val="{color}"/></a:solidFill>
          <a:latin typeface="{esc(font)}"/>
          <a:cs typeface="{esc(font)}"/>
        </a:rPr>
        <a:t>{esc(text)}</a:t>
      </a:r>
    </a:p>""")

        ml = emu(margin_lr)
        mt = emu(margin_tb)
        xml = f"""<p:sp>
  <p:nvSpPr>
    <p:cNvPr id="{sid}" name="Text{sid}"/>
    <p:cNvSpPr txBox="1"/>
    <p:nvPr/>
  </p:nvSpPr>
  <p:spPr>
    <a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>
    <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
    <a:noFill/><a:ln><a:noFill/></a:ln>
  </p:spPr>
  <p:txBody>
    <a:bodyPr wrap="square" anchor="{valign}" lIns="{ml}" rIns="{ml}" tIns="{mt}" bIns="{mt}"/>
    <a:lstStyle/>
    {''.join(p_xmls)}
  </p:txBody>
</p:sp>"""
        self._shapes_xml.append(xml)

    def add_table(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        headers: List[str],
        rows: List[List[str]],
        col_widths_in: List[float],
        font_pt: float = 10.5,
        left_align_all: bool = False,
    ) -> None:
        sid = self._next_id()
        n_rows = 1 + len(rows)
        row_h_emu = emu(h / n_rows)
        grid_cols = "".join(f'<a:gridCol w="{emu(cw)}"/>' for cw in col_widths_in)

        def make_cell(text: str, bg_hex: str, fg_hex: str, bold: bool, align: str) -> str:
            b_flag = "1" if bold else "0"
            return f"""<a:tc>
  <a:txBody>
    <a:bodyPr/><a:lstStyle/>
    <a:p><a:pPr algn="{align}"/><a:r>
      <a:rPr lang="pt-BR" sz="{int(font_pt * 100)}" b="{b_flag}" dirty="0">
        <a:solidFill><a:srgbClr val="{fg_hex}"/></a:solidFill>
        <a:latin typeface="Fira Sans"/>
      </a:rPr>
      <a:t>{esc(text)}</a:t>
    </a:r></a:p>
  </a:txBody>
  <a:tcPr marL="65000" marR="65000" marT="35000" marB="35000" anchor="ctr">
    <a:lnL w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnL>
    <a:lnR w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnR>
    <a:lnT w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnT>
    <a:lnB w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnB>
    <a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill>
  </a:tcPr>
</a:tc>"""

        tr_xmls: List[str] = []
        hdr_cells = "".join(
            make_cell(ht, NAVY_HEADER, "FFFFFF", True, "l" if (left_align_all or idx == 0) else "r")
            for idx, ht in enumerate(headers)
        )
        tr_xmls.append(f'<a:tr h="{row_h_emu}">{hdr_cells}</a:tr>')

        for r_idx, row in enumerate(rows):
            bg = CARD_WHITE if r_idx % 2 == 0 else CARD_TINT
            cells = "".join(
                make_cell(val, bg, TEXT_DARK, idx == 0, "l" if (left_align_all or idx == 0) else "r")
                for idx, val in enumerate(row)
            )
            tr_xmls.append(f'<a:tr h="{row_h_emu}">{cells}</a:tr>')

        xml = f"""<p:graphicFrame>
  <p:nvGraphicFramePr>
    <p:cNvPr id="{sid}" name="Table{sid}"/>
    <p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr>
    <p:nvPr/>
  </p:nvGraphicFramePr>
  <p:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></p:xfrm>
  <a:graphic>
    <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">
      <a:tbl>
        <a:tblPr firstRow="1" bandRow="1"/>
        <a:tblGrid>{grid_cols}</a:tblGrid>
        {''.join(tr_xmls)}
      </a:tbl>
    </a:graphicData>
  </a:graphic>
</p:graphicFrame>"""
        self._shapes_xml.append(xml)

    def build_slide_xml(self, bg_hex: str = SLATE_BG) -> str:
        return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
      {''.join(self._shapes_xml)}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>"""


def add_chrome(sb: SlideBuilder, idx: int, total: int, title: str, subtitle: str) -> None:
    sb.add_rect(0.0, 0.0, 13.333, 1.05, NAVY_HEADER, rounded=False)
    sb.add_rect(0.0, 1.05, 13.333, 0.05, BLUE_ACCENT, rounded=False)
    sb.add_textbox(0.55, 0.14, 11.8, 0.48, [{"text": title, "size": 24, "bold": True, "color": "FFFFFF"}], margin_lr=0.0, margin_tb=0.0)
    sb.add_textbox(0.55, 0.62, 11.8, 0.34, [{"text": subtitle, "size": 12.5, "color": "93C5FD"}], margin_lr=0.0, margin_tb=0.0)
    sb.add_rect(0.0, 7.12, 13.333, 0.38, "E2E8F0", rounded=False)
    sb.add_textbox(
        0.55, 7.16, 9.8, 0.30,
        [{"text": "IMPACTLAB.2025 / PAVIC GUI 2026  •  Tópicos Avançados em Programação (Prof. Antonio Souto Rodriguez)", "size": 10.5, "color": TEXT_MUTED}],
        margin_lr=0.0, margin_tb=0.0,
    )
    sb.add_textbox(
        11.2, 7.16, 1.6, 0.30,
        [{"text": f"Slide {idx} / {total}", "size": 10.5, "bold": True, "color": TEXT_DARK, "align": "r"}],
        margin_lr=0.0, margin_tb=0.0,
    )


def build_slides() -> List[SlideBuilder]:
    slides: List[SlideBuilder] = []
    N = 8

    # SLIDE 1: CAPA
    s1 = SlideBuilder()
    s1.add_rect(0.0, 0.0, 0.24, 7.5, CYAN_BRIGHT, rounded=False)
    s1.add_rect(0.24, 0.0, 0.10, 7.5, NVIDIA_GREEN, rounded=False)
    s1.add_textbox(0.85, 0.90, 11.5, 0.45, [{"text": "TÓPICOS AVANÇADOS EM PROGRAMAÇÃO  •  IMPACTLAB.2025 / PAVIC GUI 2026", "size": 15, "bold": True, "color": CYAN_BRIGHT}])
    s1.add_textbox(0.85, 1.50, 11.6, 1.40, [{"text": "Projeto Final: Processamento Paralelo de Imagens em Windows Forms com CUDA", "size": 34, "bold": True, "color": "FFFFFF"}])
    s1.add_textbox(0.85, 3.10, 11.5, 0.70, [{"text": "CPU Single-Thread  •  CPU Multi-Thread (std::thread)  •  GPU CUDA  •  Vídeo/Webcam FPS", "size": 18, "color": "CBD5E1"}])

    s1.add_rect(0.85, 4.20, 5.65, 1.40, "1E293B", "334155")
    s1.add_textbox(1.05, 4.32, 5.25, 1.18, [
        {"text": "ARQUITETURA DA SOLUÇÃO", "size": 11, "bold": True, "color": CYAN_BRIGHT, "space_after": 6},
        {"text": "Windows Forms (C++/CLI) + C++17 Nativo", "size": 15, "bold": True, "color": "FFFFFF", "space_after": 4},
        {"text": "Separação limpa sem conflito /clr + std::thread", "size": 12.5, "color": "94A3B8"},
    ])

    s1.add_rect(6.75, 4.20, 5.70, 1.40, "1E293B", "4D7C0F")
    s1.add_textbox(6.95, 4.32, 5.30, 1.18, [
        {"text": "ACELERAÇÃO PARALELA & EXTRA", "size": 11, "bold": True, "color": "A3E635", "space_after": 6},
        {"text": "CUDA Kernels + Vídeo em Tempo Real", "size": 15, "bold": True, "color": "FFFFFF", "space_after": 4},
        {"text": "Sépia, Gaussian Blur 9×9, Sobel, Inversão e FPS ao vivo", "size": 12.5, "color": "94A3B8"},
    ])

    s1.add_rect(0.85, 5.95, 11.6, 0.90, "162033", "263449")
    s1.add_textbox(1.05, 6.03, 11.2, 0.76, [
        {"text": "Grupo: Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco", "size": 13, "bold": True, "color": "FFFFFF", "space_after": 3},
        {"text": "Professor: Antonio Souto Rodriguez    •    Visual Studio 2022 (v143 / x64 / .NET Framework 4.7.2 / CUDA)", "size": 11.5, "color": "94A3B8"},
    ])
    slides.append(s1)

    # SLIDE 2: OBJETIVOS E REQUISITOS
    s2 = SlideBuilder()
    add_chrome(s2, 2, N, "Objetivos do Projeto Final & Escopo Atendido", "Todas as atividades obrigatórias + atividade extra de vídeo em tempo real implementadas")
    cards = [
        ("1. Estabilização & Correções", BLUE_ACCENT, [
            "• Correção completa de compilação no .vcxproj e /clr.",
            "• Eliminação de código duplicado e métodos ausentes.",
            "• Tratamento seguro de ponteiros, nullptr e stride 24/32 bpp.",
            "• Remoção da dependência externa de OpenCV.",
        ]),
        ("2. Filtros CUDA & Comparação", NVIDIA_GREEN, [
            "• Finalização do filtro Sépia em CUDA (btCuda).",
            "• Novos filtros CUDA: Gaussian Blur 9×9, Sobel 3×3 e Inversão.",
            "• Temporizadores de alta precisão (ms) na interface.",
            "• Exibição lado a lado: Original | CPU MT | GPU CUDA.",
        ]),
        ("3. Atividade Extra (Tempo Real)", PURPLE_ACCENT, [
            "• Captura nativa de arquivo de vídeo e webcam (Media Foundation).",
            "• Modo Vídeo Demo sintético para testes imediatos sem câmera.",
            "• Alternância ao vivo entre CPU 1T, Multi-Thread e CUDA.",
            "• Cálculo e exibição contínua da taxa de quadros (FPS).",
        ]),
    ]
    for idx, (ct, cc, bullets) in enumerate(cards):
        cx = 0.55 + idx * 4.15
        s2.add_rect(cx, 1.35, 3.92, 5.45, CARD_WHITE, BORDER_GRAY)
        s2.add_rect(cx, 1.35, 3.92, 0.52, cc, rounded=False)
        s2.add_textbox(cx + 0.16, 1.43, 3.60, 0.38, [{"text": ct, "size": 15, "bold": True, "color": "FFFFFF"}])
        s2.add_textbox(cx + 0.16, 2.05, 3.60, 4.55, [{"text": b, "size": 13, "color": TEXT_DARK, "space_after": 14} for b in bullets])
    slides.append(s2)

    # SLIDE 3: DIAGNÓSTICO E CORREÇÕES
    s3 = SlideBuilder()
    add_chrome(s3, 3, N, "Diagnóstico e Correções Realizadas na Base", "Principais erros encontrados no repositório original e soluções aplicadas")
    fixes = [
        ["Arquivo", "Problema na Base (pavic_gui_2024)", "Correção Implementada"],
        ["pavic_gui_2024.vcxproj", "CudaProcessor.cu e Wrapper marcados como <None>; sem cudart.lib", "Adicionados <CudaCompile>, <ClCompile>, detecção CUDA, SubSystem Windows e main"],
        ["Pavic_gui_2024_Form.h", "#include <thread> sob /clr (C1189); função duplicada (C2084); lambda /clr", "Isolado <thread> no C++ nativo; corrigido btCuda_Click e handlers sem lambda"],
        ["cpuProcessor.h/.cpp", "Construtor sem definição (LNK2019); cpuapplyBW usando Bitmap^ em uchar*", "Aritmética direta em buffer BGR/BGRA respeitando stride; pool std::thread seguro"],
        ["CudaProcessor.h/.cu", "cudaError_t no .h sem header; BGR/RGB invertido; sem stride nem Sépia", "CudaExecutionMetrics no .h; kernels 2D BGR/BGRA com stride e cudaEvent_t"],
        ["ImageProcessorWrapper", "#include <opencv2/opencv.hpp> ausente (C1083); métodos incompletos", "Zero OpenCV; histograma via Graphics e LockBits com try/finally"],
    ]
    s3.add_table(0.55, 1.35, 12.23, 5.45, fixes[0], fixes[1:], [2.60, 4.65, 4.98], font_pt=10.5, left_align_all=True)
    slides.append(s3)

    # SLIDE 4: ARQUITETURA
    s4 = SlideBuilder()
    add_chrome(s4, 4, N, "Arquitetura em Camadas (C++/CLI + Nativo + CUDA)", "Separação limpa entre interface gerenciada .NET e motores paralelos de alto desempenho")
    layers = [
        ("Camada 1 — Interface Windows Forms (Pavic_gui_2024_Form.h)", BLUE_ACCENT,
         "• 3 PictureBoxes lado a lado (Original, CPU/Multi-Thread, GPU CUDA), seletores de filtro, temporizadores em ms, ListView comparativo e Timer de vídeo."),
        ("Camada 2 — Wrapper Gerenciado C++/CLI (ImageProcessorWrapper)", PURPLE_ACCENT,
         "• Converte Bitmap^ (24/32 bpp) via LockBits/UnlockBits e repassa ponteiros brutos e stride para os motores nativos sem cópias desnecessárias."),
        ("Camada 3 — Motores Nativos C++17 & CUDA (CompileAsManaged=false / nvcc)", NVIDIA_GREEN,
         "• cpuProcessor (Single-Thread e Multi-Thread std::thread)  |  CudaProcessor (kernels 2D + __constant__ memory + cudaEvent_t)  |  VideoCaptureNative (Media Foundation)."),
    ]
    for idx, (lt, lc, ld) in enumerate(layers):
        ly = 1.40 + idx * 1.82
        s4.add_rect(0.65, ly, 12.03, 1.60, CARD_WHITE, BORDER_GRAY)
        s4.add_rect(0.65, ly, 0.14, 1.60, lc, rounded=False)
        s4.add_textbox(0.95, ly + 0.18, 11.50, 1.28, [
            {"text": lt, "size": 16, "bold": True, "color": lc, "space_after": 8},
            {"text": ld, "size": 13.5, "color": TEXT_DARK},
        ])
    slides.append(s4)

    # SLIDE 5: FILTROS IMPLEMENTADOS
    s5 = SlideBuilder()
    add_chrome(s5, 5, N, "Filtros Implementados em CPU, Multi-Thread e CUDA", "Equivalência matemática garantida nos canais BGR/BGRA entre todos os modos")
    filter_cards = [
        ("Sépia (Obrigatório CUDA)", AMBER_ACCENT, "Transformação matricial clássica 3×3:\nR'=0.393R+0.769G+0.189B\nG'=0.349R+0.686G+0.168B\nB'=0.272R+0.534G+0.131B"),
        ("Gaussian Blur 9×9 (Novo CUDA)", NVIDIA_GREEN, "Convolução 2D 9×9 (81 taps/pixel, σ=2.5).\nCoeficientes armazenados em memória __constant__ da GPU com clamp de bordas."),
        ("Detecção de Bordas Sobel (Novo)", BLUE_ACCENT, "Operador de gradiente 3×3 √(Gx² + Gy²) aplicado sobre a luminância.\nDestaca contornos verticais e horizontais."),
        ("Inversão & Misto (Novos CUDA)", PURPLE_ACCENT, "Inversão RGB (255 − C) e Filtro Misto por Quadrantes (Sépia no topo-esquerdo e P&B na base-direita), além de P&B e Histograma."),
    ]
    for idx, (ft, fc, fd) in enumerate(filter_cards):
        col = idx % 2
        row = idx // 2
        fx = 0.55 + col * 6.22
        fy = 1.38 + row * 2.75
        s5.add_rect(fx, fy, 5.98, 2.52, CARD_WHITE, BORDER_GRAY)
        s5.add_rect(fx, fy, 5.98, 0.48, fc, rounded=False)
        s5.add_textbox(fx + 0.16, fy + 0.08, 5.66, 0.34, [{"text": ft, "size": 14.5, "bold": True, "color": "FFFFFF"}])
        s5.add_textbox(fx + 0.18, fy + 0.62, 5.62, 1.78, [{"text": fd, "size": 12.8, "color": TEXT_DARK}])
    slides.append(s5)

    # SLIDE 6: RESULTADOS MEDIDOS (FULL HD 1920x1080)
    s6 = SlideBuilder()
    add_chrome(s6, 6, N, "Resultados Comparativos Validados — Full HD (1920×1080 BGRA)", "Tempos reais medidos nos motores C++/CUDA e verificação de equivalência pixel-a-pixel")
    res_tbl = [
        ["Filtro (1920×1080)", "CPU 1T (ms)", "CPU Multi-Thread (ms)", "CUDA Total (ms)", "CUDA Kernel (ms)", "Speedup CUDA", "Diff Máx"],
        ["Sépia", "7,82", "2,05 (3,81×)", "4,33", "2,18", "1,81×", "≤ 1"],
        ["Preto e Branco", "3,65", "1,23 (2,97×)", "2,34", "0,07", "1,56×", "≤ 1"],
        ["Gaussian Blur 9×9", "225,18", "43,61 (5,16×)", "3,02", "0,58", "74,56×", "0"],
        ["Sobel Bordas 3×3", "28,96", "4,75 (6,10×)", "2,88", "0,15", "10,06×", "0"],
        ["Inversão de Cores", "2,10", "1,19 (1,76×)", "2,46", "0,07", "0,85×", "0"],
        ["Misto Quadrantes", "4,21", "1,40 (3,01×)", "2,64", "0,10", "1,59×", "≤ 1"],
    ]
    s6.add_table(0.55, 1.38, 12.23, 4.05, res_tbl[0], res_tbl[1:], [2.40, 1.45, 2.25, 1.65, 1.75, 1.55, 1.18], font_pt=10.5)

    s6.add_rect(0.55, 5.65, 12.23, 1.18, CARD_WHITE, BORDER_GRAY)
    s6.add_textbox(0.75, 5.75, 11.83, 0.98, [
        {"text": "Análise Técnica dos Resultados:", "size": 13.5, "bold": True, "color": EMERALD_GREEN, "space_after": 4},
        {"text": "• Em convoluções intensivas (Gaussian Blur 9×9), a GPU CUDA alcança 74,6× de speedup total (225,18 ms → 3,02 ms) e kernel de apenas 0,58 ms.\n• Em filtros triviais (Inversão 1×1), o custo de transferência H2D/D2H (~2,4 ms) supera o ganho do kernel (0,07 ms), tornando CPU Multi-Thread (1,19 ms) mais rápida.", "size": 12.0, "color": TEXT_DARK},
    ])
    slides.append(s6)

    # SLIDE 7: ATIVIDADE EXTRA (VIDEO / WEBCAM FPS)
    s7 = SlideBuilder()
    add_chrome(s7, 7, N, "Atividade Extra: Vídeo & Webcam em Tempo Real (FPS)", "Implementação nativa Windows Media Foundation sem dependências externas")
    s7.add_rect(0.55, 1.40, 5.95, 5.35, CARD_WHITE, BORDER_GRAY)
    s7.add_textbox(0.75, 1.56, 5.55, 5.05, [
        {"text": "Pipeline de Captura (VideoCaptureNative)", "size": 16, "bold": True, "color": BLUE_ACCENT, "space_after": 10},
        {"text": "• Arquivos de Vídeo: leitura via IMFSourceReader (Windows Media Foundation) com conversão automática para MFVideoFormat_RGB32 (BGRA) e loop contínuo.", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "• Webcam Física: enumeração de dispositivos via MFEnumDeviceSources e captura direta sem OpenCV.", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "• Vídeo Demo Sintético: fallback animado em 640×480 caso o computador não possua câmera conectada.", "size": 13, "color": TEXT_DARK},
    ])

    s7.add_rect(6.80, 1.40, 5.98, 5.35, CARD_WHITE, BORDER_GRAY)
    s7.add_textbox(7.00, 1.56, 5.58, 5.05, [
        {"text": "Troca Dinâmica de Modo & Métrica FPS", "size": 16, "bold": True, "color": NVIDIA_GREEN, "space_after": 10},
        {"text": "• O usuário pode alternar em tempo real entre os 6 filtros e os 3 modos (CPU 1T, Multi-Thread, GPU CUDA).", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "• O Timer do Windows Forms atualiza lado a lado o quadro original e o filtrado a cada tick.", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "• A taxa de quadros suavizada (FPS) e a latência em ms de cada quadro são exibidas ao vivo na tela.", "size": 13, "color": TEXT_DARK},
    ])
    slides.append(s7)

    # SLIDE 8: CONCLUSÕES E COMPILAÇÃO
    s8 = SlideBuilder()
    add_chrome(s8, 8, N, "Conclusões e Execução no Visual Studio 2022", "Síntese dos ganhos de paralelismo e passos de entrega")
    s8.add_rect(0.55, 1.40, 5.95, 5.35, CARD_WHITE, BORDER_GRAY)
    s8.add_textbox(0.75, 1.56, 5.55, 5.05, [
        {"text": "Conclusões do Grupo", "size": 16, "bold": True, "color": PURPLE_ACCENT, "space_after": 10},
        {"text": "• O isolamento entre C++/CLI (/clr) e código nativo C++17 + CUDA resolveu todos os erros de compilação mantendo a UI responsiva.", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "• CPU Multi-Thread acelera filtros simples em 3× a 6× sem overhead de PCIe.", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "• GPU CUDA entrega ganhos massivos (74,6× no Gaussian Blur 9×9 Full HD) e garante alta taxa de FPS em vídeo ao vivo.", "size": 13, "color": TEXT_DARK},
    ])

    s8.add_rect(6.80, 1.40, 5.98, 5.35, CARD_WHITE, BORDER_GRAY)
    s8.add_textbox(7.00, 1.56, 5.58, 5.05, [
        {"text": "Como Compilar e Entregar (.zip)", "size": 16, "bold": True, "color": EMERALD_GREEN, "space_after": 10},
        {"text": "1. Abrir ImpactLab_gui_2025_project.sln no Visual Studio 2022 (com suporte C++/CLI v143 e CUDA Toolkit).", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "2. Selecionar Release | x64 e compilar (Ctrl + Shift + B).", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "3. Executar (F5) — apple.jpg é carregada automaticamente para testes imediatos.", "size": 13, "color": TEXT_DARK, "space_after": 10},
        {"text": "4. Pacote completo pronto para envio: ImpactLab_gui_2025_Grupo.zip.", "size": 13, "bold": True, "color": BLUE_ACCENT},
    ])
    slides.append(s8)

    return slides


def write_pptx(slides: List[SlideBuilder], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_slides = len(slides)

    overrides = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
        '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>',
        '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>',
        '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>',
    ] + [
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, n_slides + 1)
    ]

    content_types_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  {''.join(overrides)}
</Types>"""

    root_rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>"""

    sld_id_list = "".join(f'<p:sldId id="{256 + i}" r:id="rIdSld{i}"/>' for i in range(1, n_slides + 1))
    presentation_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">
  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rIdMaster"/></p:sldMasterIdLst>
  <p:sldIdLst>{sld_id_list}</p:sldIdLst>
  <p:sldSz cx="{SLIDE_W_EMU}" cy="{SLIDE_H_EMU}"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>"""

    pres_rels = [
        '<Relationship Id="rIdMaster" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        '<Relationship Id="rIdTheme" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
        '<Relationship Id="rIdPresProps" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/presProps" Target="presProps.xml"/>',
        '<Relationship Id="rIdViewProps" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/viewProps" Target="viewProps.xml"/>',
        '<Relationship Id="rIdTableStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/tableStyles" Target="tableStyles.xml"/>',
    ] + [
        f'<Relationship Id="rIdSld{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        for i in range(1, n_slides + 1)
    ]
    presentation_rels_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{''.join(pres_rels)}</Relationships>"""

    theme_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="ImpactLab Theme">
  <a:themeElements>
    <a:clrScheme name="ImpactLab">
      <a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="1E293B"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>
      <a:accent1><a:srgbClr val="0284C7"/></a:accent1><a:accent2><a:srgbClr val="65A30D"/></a:accent2>
      <a:accent3><a:srgbClr val="7C3AED"/></a:accent3><a:accent4><a:srgbClr val="D97706"/></a:accent4>
      <a:accent5><a:srgbClr val="059669"/></a:accent5><a:accent6><a:srgbClr val="38BDF8"/></a:accent6>
      <a:hlink><a:srgbClr val="0284C7"/></a:hlink><a:folHlink><a:srgbClr val="7C3AED"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="ImpactLab Fonts">
      <a:majorFont><a:latin typeface="Fira Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
      <a:minorFont><a:latin typeface="Fira Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="ImpactLab Fmt">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
</a:theme>"""

    slide_master_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="lt1"/></p:bgRef></p:bg>
    <p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rIdLayout1"/></p:sldLayoutIdLst>
</p:sldMaster>"""

    slide_master_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdLayout1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rIdTheme" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>"""

    slide_layout_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
  <p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
    <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>"""

    slide_layout_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdMaster" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>"""

    slide_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdLayout" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
</Relationships>"""

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", presentation_rels_xml)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels)
        zf.writestr("ppt/presProps.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presProps xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>')
        zf.writestr("ppt/viewProps.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:viewProps xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>')
        zf.writestr("ppt/tableStyles.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>')

        for idx, sb in enumerate(slides, start=1):
            bg = NAVY_DARK if idx == 1 else SLATE_BG
            zf.writestr(f"ppt/slides/slide{idx}.xml", sb.build_slide_xml(bg))
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rels)


def main() -> None:
    out_path = PROJECT_ROOT / "docs" / "Apresentacao_Projeto_Final_ImpactLab_2025.pptx"
    slides = build_slides()
    write_pptx(slides, out_path)
    print(f"PPTX ImpactLab gerado: {out_path} ({out_path.stat().st_size // 1024} KB, {len(slides)} slides)")


if __name__ == "__main__":
    main()
