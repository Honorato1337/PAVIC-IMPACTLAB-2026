"""Gera a apresentação OOXML PowerPoint (.pptx) completa em português com dados reais do benchmark."""

from __future__ import annotations

import json
from pathlib import Path
import struct
import sys
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SLIDE_W_EMU = 12192000  # 13.333 inches (16:9)
SLIDE_H_EMU = 6858000   # 7.5 inches
EMU_PER_IN = 914400

# Paleta Corporativa/Acadêmica PAVIC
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


def png_dimensions(path: Path) -> Tuple[int, int]:
    with open(path, "rb") as fh:
        header = fh.read(24)
    w, h = struct.unpack(">II", header[16:24])
    return w, h


class SlideBuilder:
    def __init__(self) -> None:
        self._shape_id = 2
        self._shapes_xml: List[str] = []
        self._rels: List[Tuple[str, str, str]] = []  # (rId, type_uri, target)
        self._media_counter = 0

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
        fill_hex: Optional[str] = None,
        border_hex: Optional[str] = None,
    ) -> None:
        sid = self._next_id()
        fill_xml = f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>' if fill_hex else "<a:noFill/>"
        ln_xml = (
            f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill></a:ln>'
            if border_hex
            else "<a:ln><a:noFill/></a:ln>"
        )
        p_xmls: List[str] = []
        for p in paragraphs:
            text = p.get("text", "")
            size_pt = p.get("size", 13)
            bold = "1" if p.get("bold", False) else "0"
            italic = "1" if p.get("italic", False) else "0"
            color = p.get("color", TEXT_DARK)
            align = p.get("align", "l")
            font = p.get("font", "Fira Sans")
            space_after = int(p.get("space_after", 4) * 100)
            p_xmls.append(f"""<a:p>
      <a:pPr algn="{align}"><a:spcAft><a:spcPts val="{space_after}"/></a:spcAft></a:pPr>
      <a:r>
        <a:rPr lang="pt-BR" sz="{int(size_pt * 100)}" b="{bold}" i="{italic}" dirty="0">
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
    {fill_xml}
    {ln_xml}
  </p:spPr>
  <p:txBody>
    <a:bodyPr wrap="square" anchor="{valign}" lIns="{ml}" rIns="{ml}" tIns="{mt}" bIns="{mt}"/>
    <a:lstStyle/>
    {''.join(p_xmls)}
  </p:txBody>
</p:sp>"""
        self._shapes_xml.append(xml)

    def add_image(self, x: float, y: float, max_w: float, max_h: float, img_path: Path, media_registry: Dict[Path, str]) -> None:
        if img_path not in media_registry:
            idx = len(media_registry) + 1
            media_registry[img_path] = f"image{idx}.png"
        media_name = media_registry[img_path]

        self._media_counter += 1
        rid = f"rIdImg{self._media_counter}"
        self._rels.append((
            rid,
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
            f"../media/{media_name}",
        ))

        pw, ph = png_dimensions(img_path)
        scale = min(max_w / pw, max_h / ph)
        dw = pw * scale
        dh = ph * scale
        ox = x + (max_w - dw) * 0.5
        oy = y + (max_h - dh) * 0.5

        sid = self._next_id()
        xml = f"""<p:pic>
  <p:nvPicPr>
    <p:cNvPr id="{sid}" name="Pic{sid}"/>
    <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
    <p:nvPr/>
  </p:nvPicPr>
  <p:blipFill>
    <a:blip r:embed="{rid}"/>
    <a:stretch><a:fillRect/></a:stretch>
  </p:blipFill>
  <p:spPr>
    <a:xfrm><a:off x="{emu(ox)}" y="{emu(oy)}"/><a:ext cx="{emu(dw)}" cy="{emu(dh)}"/></a:xfrm>
    <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
  </p:spPr>
</p:pic>"""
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
        font_pt: float = 10.0,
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
  <a:tcPr marL="60000" marR="60000" marT="30000" marB="30000" anchor="ctr">
    <a:lnL w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnL>
    <a:lnR w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnR>
    <a:lnT w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnT>
    <a:lnB w="6350"><a:solidFill><a:srgbClr val="{BORDER_GRAY}"/></a:solidFill></a:lnB>
    <a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill>
  </a:tcPr>
</a:tc>"""

        tr_xmls: List[str] = []
        hdr_cells = "".join(
            make_cell(ht, NAVY_HEADER, "FFFFFF", True, "l" if idx == 0 else "r")
            for idx, ht in enumerate(headers)
        )
        tr_xmls.append(f'<a:tr h="{row_h_emu}">{hdr_cells}</a:tr>')

        for r_idx, row in enumerate(rows):
            bg = CARD_WHITE if r_idx % 2 == 0 else CARD_TINT
            cells = "".join(
                make_cell(val, bg, TEXT_DARK, idx == 0, "l" if idx == 0 else "r")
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

    def build_rels_xml(self) -> str:
        items = [
            '<Relationship Id="rIdLayout" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        ]
        for rid, rtype, target in self._rels:
            items.append(f'<Relationship Id="{rid}" Type="{rtype}" Target="{target}"/>')
        return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {''.join(items)}
</Relationships>"""


def add_chrome(sb: SlideBuilder, slide_idx: int, total_slides: int, title: str, subtitle: str) -> None:
    sb.add_rect(0.0, 0.0, 13.333, 1.05, NAVY_HEADER, rounded=False)
    sb.add_rect(0.0, 1.05, 13.333, 0.05, BLUE_ACCENT, rounded=False)
    sb.add_textbox(
        0.55, 0.14, 11.4, 0.48,
        [{"text": title, "size": 24, "bold": True, "color": "FFFFFF"}],
        margin_lr=0.0, margin_tb=0.0,
    )
    sb.add_textbox(
        0.55, 0.62, 11.8, 0.34,
        [{"text": subtitle, "size": 12.5, "color": "93C5FD"}],
        margin_lr=0.0, margin_tb=0.0,
    )
    sb.add_rect(0.0, 7.12, 13.333, 0.38, "E2E8F0", rounded=False)
    sb.add_textbox(
        0.55, 7.16, 9.0, 0.30,
        [{"text": "PAVIC LAB 2026  •  Projeto 01 — Processamento de Imagens (Sequencial, OpenMP, std::thread e CUDA)", "size": 10.5, "color": TEXT_MUTED}],
        margin_lr=0.0, margin_tb=0.0,
    )
    sb.add_textbox(
        11.2, 7.16, 1.6, 0.30,
        [{"text": f"Slide {slide_idx} / {total_slides}", "size": 10.5, "bold": True, "color": TEXT_DARK, "align": "r"}],
        margin_lr=0.0, margin_tb=0.0,
    )


def build_slides(summary: dict, charts_dir: Path) -> Tuple[List[SlideBuilder], Dict[Path, str]]:
    hw = summary["hardware"]
    by_key = {(r["resolution_key"], r["filter_name"]): r for r in summary["records"]}
    media_reg: Dict[Path, str] = {}
    slides: List[SlideBuilder] = []
    N = 13

    # --- SLIDE 1: CAPA ---
    s1 = SlideBuilder()
    s1.add_rect(0.0, 0.0, 0.24, 7.5, CYAN_BRIGHT, rounded=False)
    s1.add_rect(0.24, 0.0, 0.10, 7.5, NVIDIA_GREEN, rounded=False)
    s1.add_textbox(0.85, 0.95, 11.5, 0.45, [{"text": "PAVIC LAB 2026  •  PROJETO 01", "size": 16, "bold": True, "color": CYAN_BRIGHT}])
    s1.add_textbox(0.85, 1.55, 11.6, 1.45, [{"text": "Aplicativo de Filtros de Imagem e Análise Comparativa de Desempenho", "size": 36, "bold": True, "color": "FFFFFF"}])
    s1.add_textbox(0.85, 3.15, 11.4, 0.75, [{"text": "Sequencial (C++17)  •  Paralelo (OpenMP)  •  Multithread (std::thread Pool)  •  CUDA", "size": 18, "color": "CBD5E1"}])

    s1.add_rect(0.85, 4.30, 5.65, 1.35, "1E293B", "334155")
    s1.add_textbox(1.05, 4.42, 5.25, 1.15, [
        {"text": "PROCESSAMENTO EM CPU (HOST)", "size": 11, "bold": True, "color": CYAN_BRIGHT, "space_after": 6},
        {"text": f"CPU Multi-Core ({hw['cpu_threads']} Threads)", "size": 15, "bold": True, "color": "FFFFFF", "space_after": 4},
        {"text": "Sequencial, OpenMP e std::thread Pool  |  g++ (-O3 -fopenmp)", "size": 12.5, "color": "94A3B8"},
    ])

    s1.add_rect(6.75, 4.30, 5.70, 1.35, "1E293B", "4D7C0F")
    s1.add_textbox(6.95, 4.42, 5.30, 1.15, [
        {"text": "ACELERAÇÃO EM GPU (CUDA)", "size": 11, "bold": True, "color": "A3E635", "space_after": 6},
        {"text": "Processamento Paralelo CUDA", "size": 15, "bold": True, "color": "FFFFFF", "space_after": 4},
        {"text": "Kernels 2D  |  Shared Memory & Constant Memory  |  nvcc (-O3)", "size": 12.5, "color": "94A3B8"},
    ])

    s1.add_rect(0.85, 6.02, 11.6, 0.86, "162033", "263449")
    s1.add_textbox(1.05, 6.09, 11.2, 0.72, [
        {"text": "Grupo: Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco", "size": 13, "bold": True, "color": "FFFFFF", "space_after": 3},
        {"text": "Professor: Antonio Souto Rodriguez    •    Tecnologias: C++17 / OpenMP / std::thread / CUDA / Python GTK 3", "size": 11.5, "color": "94A3B8"},
    ])
    slides.append(s1)

    # --- SLIDE 2: CONTEXTO E REQUISITOS ---
    s2 = SlideBuilder()
    add_chrome(s2, 2, N, "Objetivos e Requisitos Atendidos", "Escopo completo do Projeto 01 — PAVIC LAB 2026")
    cards = [
        ("Interface & Visualização", BLUE_ACCENT, [
            "• Carregamento de PNG/JPG/BMP + amostras HD, FHD e 4K.",
            "• Exibição lado a lado: Imagem Original vs Filtrada.",
            "• Botões interativos para 8 filtros + controle de intensidade.",
            "• Exportação de imagens filtradas e histórico CSV.",
        ]),
        ("Seleção CPU vs GPU & Métricas", PURPLE_ACCENT, [
            "• Seletor explícito de dispositivo: CPU ou GPU (CUDA).",
            "• Escolha entre Sequencial, OpenMP, std::thread e CUDA.",
            "• Controle dinâmico do número de threads CPU (1–12).",
            "• Medição em tempo real: Total, Kernel, PCIe H2D/D2H e FPS.",
        ]),
        ("Webcam Ao Vivo & Entregáveis", EMERALD_GREEN, [
            "• Captura nativa Linux V4L2 (/dev/video0) sem travar a UI.",
            "• Botão 'Capturar Foto' + modo Câmera Simulada em 60 FPS.",
            "• Código-fonte completo com testes automatizados (14/14).",
            "• Benchmark rigoroso, Apresentação (.pptx) e Relatório (.docx/.pdf).",
        ]),
    ]
    for idx, (ctitle, col, bullets) in enumerate(cards):
        cx = 0.55 + idx * 4.15
        s2.add_rect(cx, 1.35, 3.92, 5.45, CARD_WHITE, BORDER_GRAY)
        s2.add_rect(cx, 1.35, 3.92, 0.52, col, rounded=False)
        s2.add_textbox(cx + 0.16, 1.43, 3.6, 0.38, [{"text": ctitle, "size": 15.5, "bold": True, "color": "FFFFFF"}])
        paras = [{"text": b, "size": 13.5, "color": TEXT_DARK, "space_after": 14} for b in bullets]
        s2.add_textbox(cx + 0.16, 2.05, 3.6, 4.55, paras)
    slides.append(s2)

    # --- SLIDE 3: ARQUITETURA DO APLICATIVO ---
    s3 = SlideBuilder()
    add_chrome(s3, 3, N, "Arquitetura em Camadas do Aplicativo", "Desacoplamento limpo entre interface desktop GTK 3 e engine nativa C++/CUDA/V4L2")
    s3.add_image(0.45, 1.25, 8.75, 5.65, charts_dir / "chart_07_architecture_diagram.png", media_reg)
    arch_notes = [
        ("1. Front-end GTK 3 + Cairo", BLUE_ACCENT, "Interface reativa nativa no Wayland. Gráficos renderizados em memória via pycairo e convertidos para GdkPixbuf sem bloqueio."),
        ("2. Ponte ABI C (ctypes)", PURPLE_ACCENT, "Buffers NumPy RGB24 contíguos passados diretamente por ponteiro uint8_t* para libpavic_engine.so, evitando serialização."),
        ("3. Engine Nativa Única", EMERALD_GREEN, "Fórmulas matemáticas compartilhadas em filter_math.h garantem equivalência exata (diff ≤ 1) entre os 4 backends."),
    ]
    for i, (nt, ncol, nd) in enumerate(arch_notes):
        ny = 1.32 + i * 1.88
        s3.add_rect(9.35, ny, 3.55, 1.72, CARD_WHITE, BORDER_GRAY)
        s3.add_rect(9.35, ny, 0.10, 1.72, ncol, rounded=False)
        s3.add_textbox(9.55, ny + 0.12, 3.25, 1.50, [
            {"text": nt, "size": 14, "bold": True, "color": ncol, "space_after": 6},
            {"text": nd, "size": 11.8, "color": TEXT_DARK},
        ])
    slides.append(s3)

    # --- SLIDE 4: AS 4 ABORDAGENS ---
    s4 = SlideBuilder()
    add_chrome(s4, 4, N, "As 4 Abordagens de Processamento Implementadas", "Comparação arquitetural dos modelos de paralelismo em CPU e GPU")
    approaches = [
        ("1. Sequencial", "CPU Single-Thread", "64748B", [
            "Execução puramente linear em 1 núcleo (baseline 1×).",
            "Sem pragmas OpenMP nem criação de threads.",
            "Medição wall-clock com std::chrono::steady_clock.",
            "Ideal para validar correção matemática.",
        ]),
        ("2. Paralelo (OpenMP)", f"CPU Multi-Core ({hw['cpu_threads']}T)", BLUE_ACCENT, [
            "Diretiva #pragma omp parallel for schedule(static).",
            "Distribuição uniforme das linhas da imagem entre cores.",
            "Compilado com g++ 15 (-O3 -fopenmp).",
            "Baixíssimo esforço de código, ótimo ganho em estênceis.",
        ]),
        ("3. Multithread", f"std::thread Pool ({hw['cpu_threads']}T)", PURPLE_ACCENT, [
            "Pool persistente com std::mutex e condition_variable.",
            "Particionamento explícito por fatias contíguas de linhas.",
            "Elimina custo de pthread_create a cada filtro/frame.",
            "Controle fino de sincronização por geração.",
        ]),
        ("4. GPU CUDA", "Processamento Paralelo em GPU", NVIDIA_GREEN, [
            "Blocos 2D 16×16 (256 threads/bloco) sobre a imagem.",
            "Shared memory com halo: 18×18 (3×3) e 24×24 (9×9).",
            "Kernels em __constant__ memory + workspace persistente.",
            "Telemetria via 4 cudaEvent_t (H2D, Kernel, D2H).",
        ]),
    ]
    for idx, (atitle, asub, acol, abullets) in enumerate(approaches):
        ax = 0.45 + idx * 3.16
        s4.add_rect(ax, 1.32, 3.00, 5.55, CARD_WHITE, BORDER_GRAY)
        s4.add_rect(ax, 1.32, 3.00, 0.78, acol, rounded=False)
        s4.add_textbox(ax + 0.12, 1.38, 2.76, 0.68, [
            {"text": atitle, "size": 15.5, "bold": True, "color": "FFFFFF", "space_after": 2},
            {"text": asub, "size": 11.0, "color": "E2E8F0"},
        ])
        s4.add_textbox(ax + 0.14, 2.26, 2.72, 4.45, [
            {"text": f"• {b}", "size": 12.2, "color": TEXT_DARK, "space_after": 12} for b in abullets
        ])
    slides.append(s4)

    # --- SLIDE 5: CATÁLOGO DE FILTROS ---
    s5 = SlideBuilder()
    add_chrome(s5, 5, N, "Catálogo dos 8 Filtros & Resultados Visuais", "Mesma semântica matemática em todos os backends (erro máximo ≤ 1 nível de intensidade)")
    s5.add_image(0.42, 1.24, 8.75, 5.72, charts_dir / "chart_06_filter_showcase.png", media_reg)
    cat_cards = [
        ("Classe 1: Ponto-a-Ponto (1×1)", "64748B", "Escala de Cinza (Rec. 709), Negativo e Sépia.\n1 pixel lido → 1 pixel escrito.\nLimitados por banda (Memory/PCIe-bound)."),
        ("Classe 2: Estêncil 3×3", BLUE_ACCENT, "Sobel (√(Gx²+Gy²)), Nitidez (Laplaciano) e Relevo (+128).\n9 vizinhos/pixel em __shared__ tile[18][18]."),
        ("Classe 3: Convolução 9×9", NVIDIA_GREEN, "Gaussian Blur (σ=2.5) e Bilateral (σs=3.0, σr=35).\n81 taps/pixel com peso exponencial.\nCompute-bound: alto paralelismo em CUDA."),
    ]
    for idx, (ct, cc, cd) in enumerate(cat_cards):
        cy = 1.32 + idx * 1.88
        s5.add_rect(9.32, cy, 3.58, 1.72, CARD_WHITE, BORDER_GRAY)
        s5.add_rect(9.32, cy, 0.10, 1.72, cc, rounded=False)
        s5.add_textbox(9.52, cy + 0.10, 3.28, 1.54, [
            {"text": ct, "size": 13.5, "bold": True, "color": cc, "space_after": 4},
            {"text": cd, "size": 11.2, "color": TEXT_DARK, "space_after": 2},
        ])
    slides.append(s5)

    # --- SLIDE 6: INTERFACE GTK3 & WEBCAM ---
    s6 = SlideBuilder()
    add_chrome(s6, 6, N, "Interface Desktop GTK 3 & Pipeline de Webcam", "Captura nativa V4L2 em tempo real sem bloqueio da interface gráfica")
    left_box_items = [
        ("Controles Interativos Implementados", BLUE_ACCENT),
        ("• Escolha explícita de Dispositivo: Toggle CPU vs GPU (CUDA).", TEXT_DARK),
        ("• Escolha de Abordagem: Sequencial, OpenMP, std::thread, CUDA.", TEXT_DARK),
        ("• Grade com Original + 8 Filtros e slider de intensidade (0–100%).", TEXT_DARK),
        ("• Slider de threads CPU (1 a 12) com atualização imediata.", TEXT_DARK),
        ("• Botão 'Comparar 4 Abordagens' com gráfico e tabela automática.", TEXT_DARK),
        ("• Botões para Abrir Imagem, Amostras HD/FHD/4K e Salvar Filtrada.", TEXT_DARK),
    ]
    s6.add_rect(0.55, 1.35, 6.0, 5.45, CARD_WHITE, BORDER_GRAY)
    s6.add_textbox(0.75, 1.50, 5.6, 5.15, [
        {"text": txt, "size": 16 if i == 0 else 13.2, "bold": (i == 0), "color": col, "space_after": 14}
        for i, (txt, col) in enumerate(left_box_items)
    ])

    s6.add_rect(6.80, 1.35, 5.98, 2.60, CARD_WHITE, BORDER_GRAY)
    s6.add_textbox(7.00, 1.48, 5.58, 2.35, [
        {"text": "Pipeline Webcam V4L2 (/dev/video0)", "size": 16, "bold": True, "color": NVIDIA_GREEN, "space_after": 10},
        {"text": "• Abertura não-bloqueante + negociação real de formato YUYV via VIDIOC_S_FMT.", "size": 12.8, "color": TEXT_DARK, "space_after": 6},
        {"text": "• 4 buffers mmap (V4L2_MEMORY_MMAP) com select() + conversão YUYV 4:2:2 → RGB24.", "size": 12.8, "color": TEXT_DARK, "space_after": 6},
        {"text": "• Modo 'Câmera Simulada' animado garante demonstração contínua mesmo sem câmera física.", "size": 12.8, "color": TEXT_DARK},
    ])

    s6.add_rect(6.80, 4.15, 5.98, 2.65, CARD_WHITE, BORDER_GRAY)
    s6.add_textbox(7.00, 4.28, 5.58, 2.40, [
        {"text": "Responsividade da UI & Coalescência de Quadros", "size": 16, "bold": True, "color": PURPLE_ACCENT, "space_after": 10},
        {"text": "• Thread produtora dedicada lê o frame e aplica o filtro selecionado fora da thread GTK.", "size": 12.8, "color": TEXT_DARK, "space_after": 6},
        {"text": "• Lock + flag de coalescência envia apenas o quadro mais recente via GLib.idle_add.", "size": 12.8, "color": TEXT_DARK, "space_after": 6},
        {"text": "• Gráfico Sparkline exibe FPS em tempo real e latência quadro a quadro.", "size": 12.8, "color": TEXT_DARK},
    ])
    slides.append(s6)

    # --- SLIDE 7: METODOLOGIA EXPERIMENTAL ---
    s7 = SlideBuilder()
    add_chrome(s7, 7, N, "Metodologia Experimental & Bancada de Testes", "Protocolo rigoroso para comparação justa entre CPU e GPU")
    s7.add_rect(0.55, 1.35, 5.95, 5.45, CARD_WHITE, BORDER_GRAY)
    s7.add_textbox(0.75, 1.50, 5.55, 5.15, [
        {"text": "Especificações do Ambiente", "size": 16.5, "bold": True, "color": BLUE_ACCENT, "space_after": 12},
        {"text": f"• Processamento CPU: Sequencial (1 thread), OpenMP e std::thread ({hw['cpu_threads']} threads)", "size": 13.0, "color": TEXT_DARK, "space_after": 8},
        {"text": "• Processamento GPU: Plataforma CUDA (kernels 2D com shared memory)", "size": 13.0, "color": TEXT_DARK, "space_after": 8},
        {"text": "• Memória CUDA: __shared__ memory (tiles 18×18 e 24×24) e __constant__ memory", "size": 13.0, "color": TEXT_DARK, "space_after": 8},
        {"text": "• Compiladores: g++ (-O3 -fopenmp) e nvcc (-O3)", "size": 13.0, "color": TEXT_DARK, "space_after": 8},
        {"text": "• SO / Interface: Linux • Wayland • GTK 3.24 + Cairo + V4L2", "size": 13.0, "color": TEXT_DARK},
    ])

    s7.add_rect(6.80, 1.35, 5.98, 5.45, CARD_WHITE, BORDER_GRAY)
    s7.add_textbox(7.00, 1.50, 5.58, 5.15, [
        {"text": "Protocolo de Medição & Validação", "size": 16.5, "bold": True, "color": EMERALD_GREEN, "space_after": 12},
        {"text": "• Matriz Completa: 3 resoluções (HD 0,92 MP, FHD 2,07 MP, 4K 8,29 MP) × 8 filtros × 4 abordagens = 96 combinações.", "size": 13.0, "color": TEXT_DARK, "space_after": 10},
        {"text": "• Warmup Pré-Medição: inicialização do contexto CUDA e aquecimento de cache antes de cronometrar.", "size": 13.0, "color": TEXT_DARK, "space_after": 10},
        {"text": "• Repetições: 5 execuções cronometradas (3 para casos >500 ms), reportando média e desvio padrão.", "size": 13.0, "color": TEXT_DARK, "space_after": 10},
        {"text": "• Decomposição CUDA: 4 cudaEvent_t separam H2D, Kernel e D2H de forma precisa dentro do tempo total.", "size": 13.0, "color": TEXT_DARK, "space_after": 10},
        {"text": "• Correção Numérica: suíte pytest valida diff ≤ 1 em todos os 8 filtros × 4 backends (14/14 testes).", "size": 13.0, "color": TEXT_DARK},
    ])
    slides.append(s7)

    # --- SLIDE 8: TEMPO DE EXECUÇÃO FULL HD ---
    s8 = SlideBuilder()
    add_chrome(s8, 8, N, "Resultados: Tempo de Execução em Full HD (1920×1080)", "Comparação em escala logarítmica para 2,07 Megapixels")
    s8.add_image(0.42, 1.25, 8.85, 5.72, charts_dir / "chart_01_fhd_execution_time.png", media_reg)

    fhd_neg_omp = by_key[("FHD", "INVERT")]["backends"]["OPENMP"]["mean_total_ms"]
    fhd_neg_cuda = by_key[("FHD", "INVERT")]["backends"]["CUDA"]["mean_total_ms"]
    fhd_gauss_seq = by_key[("FHD", "GAUSSIAN_BLUR")]["backends"]["SEQUENTIAL"]["mean_total_ms"]
    fhd_gauss_cuda = by_key[("FHD", "GAUSSIAN_BLUR")]["backends"]["CUDA"]["mean_total_ms"]
    fhd_bilat_seq = by_key[("FHD", "BILATERAL")]["backends"]["SEQUENTIAL"]["mean_total_ms"]
    fhd_bilat_cuda = by_key[("FHD", "BILATERAL")]["backends"]["CUDA"]["mean_total_ms"]
    fhd_bilat_sp = by_key[("FHD", "BILATERAL")]["backends"]["CUDA"]["speedup_total"]

    insights_s8 = [
        ("Filtros 1×1: CPU Vence na Latência Total", BLUE_ACCENT,
         f"No Negativo FHD, OpenMP leva {fhd_neg_omp:.2f} ms contra {fhd_neg_cuda:.2f} ms na GPU devido à transferência PCIe."),
        ("Gaussian 9×9: 64× mais rápido na GPU", EMERALD_GREEN,
         f"Cai de {fhd_gauss_seq:.1f} ms (Sequencial) para {fhd_gauss_cuda:.2f} ms (CUDA Total), viabilizando tempo real."),
        ("Bilateral 9×9: Salto de 2,03s para 3,95ms", NVIDIA_GREEN,
         f"De {fhd_bilat_seq:.0f} ms (0,5 FPS) para {fhd_bilat_cuda:.2f} ms (253 FPS) — speedup total de {fhd_bilat_sp:.1f}×!"),
    ]
    for idx, (it, ic, idesc) in enumerate(insights_s8):
        iy = 1.32 + idx * 1.88
        s8.add_rect(9.40, iy, 3.50, 1.72, CARD_WHITE, BORDER_GRAY)
        s8.add_rect(9.40, iy, 0.10, 1.72, ic, rounded=False)
        s8.add_textbox(9.60, iy + 0.12, 3.20, 1.50, [
            {"text": it, "size": 13.5, "bold": True, "color": ic, "space_after": 6},
            {"text": idesc, "size": 12.0, "color": TEXT_DARK},
        ])
    slides.append(s8)

    # --- SLIDE 9: SPEEDUP 4K UHD ---
    s9 = SlideBuilder()
    add_chrome(s9, 9, N, "Resultados: Speedup em 4K UHD (3840×2160)", "Ganho relativo sobre a execução CPU Sequencial em 8,29 Megapixels")
    s9.add_image(0.38, 1.25, 7.35, 5.72, charts_dir / "chart_02_4k_speedup.png", media_reg)

    tbl_headers = ["Filtro (4K)", "Seq (ms)", "OMP", "std::thr", "CUDA Tot", "CUDA Krn"]
    tbl_rows = []
    for rec in [r for r in summary["records"] if r["resolution_key"] == "4K"]:
        b = rec["backends"]
        tbl_rows.append([
            rec["filter_short"],
            f"{b['SEQUENTIAL']['mean_total_ms']:.1f}",
            f"{b['OPENMP']['speedup_total']:.2f}×",
            f"{b['MULTITHREAD']['speedup_total']:.2f}×",
            f"{b['CUDA']['speedup_total']:.1f}×",
            f"{b['CUDA']['speedup_kernel']:.0f}×",
        ])
    s9.add_table(7.85, 1.45, 5.08, 4.95, tbl_headers, tbl_rows, [1.35, 0.80, 0.68, 0.72, 0.77, 0.76], font_pt=9.5)
    s9.add_textbox(7.85, 6.48, 5.08, 0.48, [
        {"text": "Destaque 4K Bilateral: 8.832,6 ms (Seq) → 16,60 ms (CUDA Total) | Kernel: 3,06 ms (2.889×)", "size": 10.5, "bold": True, "color": EMERALD_GREEN}
    ])
    slides.append(s9)

    # --- SLIDE 10: ESCALABILIDADE POR RESOLUÇÃO ---
    s10 = SlideBuilder()
    add_chrome(s10, 10, N, "Escalabilidade por Resolução: HD → Full HD → 4K", "Comportamento em filtros de convolução 9×9 ao aumentar 9× o número de pixels")
    s10.add_image(0.45, 1.25, 12.42, 4.75, charts_dir / "chart_03_resolution_scaling.png", media_reg)
    s10.add_rect(0.55, 6.10, 12.22, 0.88, CARD_WHITE, BORDER_GRAY)
    s10.add_textbox(0.75, 6.18, 11.82, 0.72, [
        {"text": "Análise de Escalabilidade: Ao passar de HD (0,92 MP) para 4K (8,29 MP), o tempo sequencial cresce ~10× (Bilateral sobe de 805 ms para 8.833 ms). Em contraste, a execução em CUDA mantém o kernel Bilateral em apenas 0,67 ms (HD) → 0,73 ms (FHD) → 3,06 ms (4K) graças ao paralelismo massivo da GPU.", "size": 12.5, "color": TEXT_DARK}
    ])
    slides.append(s10)

    # --- SLIDE 11: ANÁLISE PCIE H2D / D2H ---
    s11 = SlideBuilder()
    add_chrome(s11, 11, N, "Análise GPU CUDA: Gargalo PCIe vs Computação de Kernel", "Decomposição exata com cudaEvent_t na resolução 4K UHD (24,9 MB por imagem)")
    s11.add_image(0.42, 1.25, 8.95, 5.70, charts_dir / "chart_04_cuda_pcie_breakdown.png", media_reg)

    pcie_cards = [
        ("Custo Fixo de Barramento", AMBER_ACCENT,
         "Copiar 24,9 MB (Host → GPU → Host) via PCIe consome ~10–13 ms em 4K (~3–3,5 ms em Full HD), independente da complexidade do filtro."),
        ("Intensidade Aritmética", BLUE_ACCENT,
         "Filtros 1×1 fazem apenas 1–9 FLOPs/pixel: o kernel leva 0,35–0,61 ms (4–5% do tempo). Em filtros 9×9 (81 taps + exp), a computação cresce para 16–18%."),
        ("Oportunidade de Otimização", EMERALD_GREEN,
         "Em pipelines de vídeo contínuos, manter frames na VRAM ou usar pinned memory (cudaHostAlloc) + streams assíncronas reduz ainda mais o overhead."),
    ]
    for idx, (pt, pc, pd) in enumerate(pcie_cards):
        py = 1.32 + idx * 1.88
        s11.add_rect(9.50, py, 3.40, 1.72, CARD_WHITE, BORDER_GRAY)
        s11.add_rect(9.50, py, 0.10, 1.72, pc, rounded=False)
        s11.add_textbox(9.70, py + 0.12, 3.10, 1.50, [
            {"text": pt, "size": 13.5, "bold": True, "color": pc, "space_after": 6},
            {"text": pd, "size": 11.8, "color": TEXT_DARK},
        ])
    slides.append(s11)

    # --- SLIDE 12: TEMPO REAL (FPS) & DESAFIOS ---
    s12 = SlideBuilder()
    add_chrome(s12, 12, N, "Desempenho em Tempo Real (FPS) & Desafios Enfrentados", "Viabilidade para captura ao vivo e soluções de engenharia adotadas")
    s12.add_image(0.40, 1.25, 8.20, 5.70, charts_dir / "chart_05_throughput_mpix.png", media_reg)

    s12.add_rect(8.75, 1.32, 4.15, 5.55, CARD_WHITE, BORDER_GRAY)
    s12.add_textbox(8.92, 1.44, 3.82, 5.30, [
        {"text": "Desafios Reais & Soluções", "size": 15.5, "bold": True, "color": PURPLE_ACCENT, "space_after": 10},
        {"text": "1. Compilação Híbrida OpenMP + CUDA:", "size": 12.2, "bold": True, "color": TEXT_DARK, "space_after": 2},
        {"text": "Compilação separada (g++ -fopenmp e nvcc) unida na linkagem final.", "size": 11.2, "color": TEXT_MUTED, "space_after": 10},
        {"text": "2. Tile 24×24 em Shared Memory (9×9):", "size": 12.2, "bold": True, "color": TEXT_DARK, "space_after": 2},
        {"text": "Carregamento cooperativo de 576 pixels por 256 threads + clamp de borda validado em dimensões ímpares.", "size": 11.2, "color": TEXT_MUTED, "space_after": 10},
        {"text": "3. Wayland sem gi._gi_cairo:", "size": 12.2, "bold": True, "color": TEXT_DARK, "space_after": 2},
        {"text": "Renderização Cairo offscreen convertida direto para GdkPixbuf respeitando rowstride.", "size": 11.2, "color": TEXT_MUTED, "space_after": 10},
        {"text": "4. V4L2 sem travar a UI:", "size": 12.2, "bold": True, "color": TEXT_DARK, "space_after": 2},
        {"text": "Conversão YUYV→RGB24 em C++, coalescência GLib.idle_add e fallback simulado.", "size": 11.2, "color": TEXT_MUTED},
    ])
    slides.append(s12)

    # --- SLIDE 13: CONCLUSÕES & RECOMENDAÇÕES ---
    s13 = SlideBuilder()
    add_chrome(s13, 13, N, "Conclusões, Recomendações Práticas e Trabalhos Futuros", "Síntese comparativa para escolha consciente entre CPU e GPU")

    s13.add_rect(0.55, 1.35, 5.95, 3.10, CARD_WHITE, BORDER_GRAY)
    s13.add_rect(0.55, 1.35, 5.95, 0.48, BLUE_ACCENT, rounded=False)
    s13.add_textbox(0.75, 1.43, 5.55, 0.35, [{"text": "Quando escolher CPU (OpenMP / std::thread)?", "size": 15, "bold": True, "color": "FFFFFF"}])
    s13.add_textbox(0.75, 1.98, 5.55, 2.35, [
        {"text": "• Operações ponto-a-ponto simples (Negativo, Escala de Cinza) onde o custo de cópia PCIe excede o tempo de cálculo.", "size": 12.5, "color": TEXT_DARK, "space_after": 8},
        {"text": "• Imagens pequenas ou pipelines já residentes na RAM do host sem encadeamento de filtros.", "size": 12.5, "color": TEXT_DARK, "space_after": 8},
        {"text": "• OpenMP e std::thread Pool entregam ganhos sólidos (até 7,28× em Full HD Nitidez) com portabilidade total.", "size": 12.5, "color": TEXT_DARK},
    ])

    s13.add_rect(6.80, 1.35, 5.98, 3.10, CARD_WHITE, BORDER_GRAY)
    s13.add_rect(6.80, 1.35, 5.98, 0.48, NVIDIA_GREEN, rounded=False)
    s13.add_textbox(7.00, 1.43, 5.58, 0.35, [{"text": "Quando escolher GPU (NVIDIA CUDA)?", "size": 15, "bold": True, "color": "FFFFFF"}])
    s13.add_textbox(7.00, 1.98, 5.58, 2.35, [
        {"text": "• Convoluções médias/pesadas (Sobel, Gaussian 9×9, Bilateral 9×9) e altas resoluções (Full HD e 4K).", "size": 12.5, "color": TEXT_DARK, "space_after": 8},
        {"text": "• Speedups medidos de até 532,2× no tempo total (e 2.889× no kernel GPU) em Bilateral 4K.", "size": 12.5, "color": TEXT_DARK, "space_after": 8},
        {"text": "• Única abordagem capaz de manter >250 FPS em Full HD e >60 FPS em 4K para filtros não-lineares 9×9.", "size": 12.5, "color": TEXT_DARK},
    ])

    s13.add_rect(0.55, 4.65, 12.23, 2.18, CARD_WHITE, BORDER_GRAY)
    s13.add_textbox(0.75, 4.78, 11.83, 1.95, [
        {"text": "Trabalhos Futuros & Evolução do Projeto", "size": 15, "bold": True, "color": PURPLE_ACCENT, "space_after": 8},
        {"text": "1. Memória Pinned (cudaHostAlloc) e CUDA Streams para sobrepor transferência PCIe e computação de vídeo ao vivo.", "size": 12.5, "color": TEXT_DARK, "space_after": 5},
        {"text": "2. Pipeline multi-filtro encadeado na VRAM (zero retorno intermediário pela PCIe até a exibição final).", "size": 12.5, "color": TEXT_DARK, "space_after": 5},
        {"text": "3. Decodificação MJPEG em GPU (nvJPEG) para suportar webcams 1080p/4K em 60 FPS nativos.", "size": 12.5, "color": TEXT_DARK},
    ])
    slides.append(s13)

    return slides, media_reg


def write_pptx(slides: List[SlideBuilder], media_reg: Dict[Path, str], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_slides = len(slides)

    content_types_overrides = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
        '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>',
        '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>',
        '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>',
    ]
    for i in range(1, n_slides + 1):
        content_types_overrides.append(
            f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )

    content_types_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  {''.join(content_types_overrides)}
</Types>"""

    root_rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>"""

    sld_id_list = "".join(
        f'<p:sldId id="{256 + i}" r:id="rIdSld{i}"/>' for i in range(1, n_slides + 1)
    )
    presentation_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                saveSubsetFonts="1">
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
    ]
    for i in range(1, n_slides + 1):
        pres_rels.append(
            f'<Relationship Id="rIdSld{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        )
    presentation_rels_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {''.join(pres_rels)}
</Relationships>"""

    theme_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="PAVIC Theme">
  <a:themeElements>
    <a:clrScheme name="PAVIC">
      <a:dk1><a:srgbClr val="0F172A"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="1E293B"/></a:dk2>
      <a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>
      <a:accent1><a:srgbClr val="0284C7"/></a:accent1>
      <a:accent2><a:srgbClr val="65A30D"/></a:accent2>
      <a:accent3><a:srgbClr val="7C3AED"/></a:accent3>
      <a:accent4><a:srgbClr val="D97706"/></a:accent4>
      <a:accent5><a:srgbClr val="059669"/></a:accent5>
      <a:accent6><a:srgbClr val="38BDF8"/></a:accent6>
      <a:hlink><a:srgbClr val="0284C7"/></a:hlink>
      <a:folHlink><a:srgbClr val="7C3AED"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="PAVIC Fonts">
      <a:majorFont><a:latin typeface="Fira Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
      <a:minorFont><a:latin typeface="Fira Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="PAVIC Fmt">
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
  <p:cSld>
    <p:bg><p:bgRef idx="1001"><a:schemeClr val="lt1"/></p:bgRef></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rIdLayout1"/></p:sldLayoutIdLst>
</p:sldMaster>"""

    slide_master_rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdLayout1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rIdTheme" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>"""

    slide_layout_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
             type="blank" preserve="1">
  <p:cSld name="Blank">
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>"""

    slide_layout_rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdMaster" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>"""

    pres_props_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presProps xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>"""

    view_props_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:viewProps xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>"""

    table_styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>"""

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", presentation_rels_xml)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels_xml)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels_xml)
        zf.writestr("ppt/presProps.xml", pres_props_xml)
        zf.writestr("ppt/viewProps.xml", view_props_xml)
        zf.writestr("ppt/tableStyles.xml", table_styles_xml)

        for img_path, media_name in media_reg.items():
            zf.write(img_path, f"ppt/media/{media_name}")

        for idx, sb in enumerate(slides, start=1):
            bg = NAVY_DARK if idx == 1 else SLATE_BG
            zf.writestr(f"ppt/slides/slide{idx}.xml", sb.build_slide_xml(bg))
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", sb.build_rels_xml())


def main() -> None:
    with open(PROJECT_ROOT / "results" / "benchmark_summary.json", "r", encoding="utf-8") as fh:
        summary = json.load(fh)
    charts_dir = PROJECT_ROOT / "results" / "charts"
    out_path = PROJECT_ROOT / "docs" / "Apresentacao_PAVIC_LAB_2026.pptx"

    slides, media_reg = build_slides(summary, charts_dir)
    write_pptx(slides, media_reg, out_path)
    print(f"Apresentação PPTX gerada: {out_path} ({out_path.stat().st_size // 1024} KB, {len(slides)} slides)")


if __name__ == "__main__":
    main()
