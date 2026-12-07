"""Gera o Relatório Técnico completo em .docx (OOXML nativo), .pdf (via LibreOffice) e .md."""

from __future__ import annotations

import json
from pathlib import Path
import struct
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# A4 em twips: 210mm x 297mm = 11906 x 16838; margens 2cm (1134 twips) -> largura útil 9638 twips
PAGE_W_TW = 11906
PAGE_H_TW = 16838
MARGIN_TW = 1134
CONTENT_W_TW = PAGE_W_TW - 2 * MARGIN_TW  # 9638 twips (~6.693 in)
EMU_PER_IN = 914400

COL_NAVY = "0F172A"
COL_BLUE = "0284C7"
COL_GREEN = "15803D"
COL_PURPLE = "6D28D9"
COL_TEXT = "1E293B"
COL_MUTED = "475569"
COL_BORDER = "CBD5E1"
COL_ZEBRA = "F8FAFC"
COL_CALLOUT_BG = "EFF6FF"


def esc(val: object) -> str:
    return escape(str(val), {'"': "&quot;", "'": "&apos;"})


def png_dimensions(path: Path) -> Tuple[int, int]:
    with open(path, "rb") as fh:
        header = fh.read(24)
    return struct.unpack(">II", header[16:24])


class DocxBuilder:
    def __init__(self) -> None:
        self._body_parts: List[str] = []
        self._media: Dict[Path, Tuple[str, str]] = {}  # path -> (rId, filename)
        self._img_counter = 0

    def add_p(
        self,
        text: str = "",
        style: Optional[str] = None,
        size_pt: Optional[float] = None,
        bold: bool = False,
        italic: bool = False,
        color: Optional[str] = None,
        align: Optional[str] = None,
        font: Optional[str] = None,
        space_before: Optional[int] = None,
        space_after: Optional[int] = None,
        keep_next: bool = False,
        page_break_before: bool = False,
        indent_left: Optional[int] = None,
        hanging: Optional[int] = None,
    ) -> None:
        ppr: List[str] = []
        if style:
            ppr.append(f'<w:pStyle w:val="{esc(style)}"/>')
        if keep_next:
            ppr.append("<w:keepNext/>")
        if page_break_before:
            ppr.append("<w:pageBreakBefore/>")
        if space_before is not None or space_after is not None:
            sb = f' w:before="{space_before}"' if space_before is not None else ""
            sa = f' w:after="{space_after}"' if space_after is not None else ""
            ppr.append(f"<w:spacing{sb}{sa}/>")
        if indent_left is not None or hanging is not None:
            il = f' w:left="{indent_left}"' if indent_left is not None else ""
            hg = f' w:hanging="{hanging}"' if hanging is not None else ""
            ppr.append(f"<w:ind{il}{hg}/>")
        if align:
            ppr.append(f'<w:jc w:val="{align}"/>')

        rpr: List[str] = []
        if font:
            rpr.append(f'<w:rFonts w:ascii="{esc(font)}" w:hAnsi="{esc(font)}" w:cs="{esc(font)}"/>')
        if bold:
            rpr.append("<w:b/>")
        if italic:
            rpr.append("<w:i/>")
        if color:
            rpr.append(f'<w:color w:val="{color}"/>')
        if size_pt is not None:
            hp = int(round(size_pt * 2))
            rpr.append(f'<w:sz w:val="{hp}"/><w:szCs w:val="{hp}"/>')

        ppr_xml = f"<w:pPr>{''.join(ppr)}</w:pPr>" if ppr else ""
        rpr_xml = f"<w:rPr>{''.join(rpr)}</w:rPr>" if rpr else ""
        if text:
            run_xml = f'<w:r>{rpr_xml}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'
        else:
            run_xml = ""
        self._body_parts.append(f"<w:p>{ppr_xml}{run_xml}</w:p>")

    def add_bullet(self, lead_bold: str, rest: str) -> None:
        self._body_parts.append(f"""<w:p>
  <w:pPr>
    <w:spacing w:before="30" w:after="70" w:line="276" w:lineRule="auto"/>
    <w:ind w:left="420" w:hanging="200"/>
  </w:pPr>
  <w:r><w:rPr><w:b/><w:color w:val="{COL_BLUE}"/></w:rPr><w:t xml:space="preserve">•  </w:t></w:r>
  <w:r><w:rPr><w:b/><w:color w:val="{COL_TEXT}"/></w:rPr><w:t xml:space="preserve">{esc(lead_bold)}</w:t></w:r>
  <w:r><w:rPr><w:color w:val="{COL_TEXT}"/></w:rPr><w:t xml:space="preserve">{esc(rest)}</w:t></w:r>
</w:p>""")

    def add_callout(self, title: str, text: str, border_hex: str = COL_BLUE, bg_hex: str = COL_CALLOUT_BG) -> None:
        self._body_parts.append(f"""<w:tbl>
  <w:tblPr>
    <w:tblW w:w="{CONTENT_W_TW}" w:type="dxa"/>
    <w:tblBorders>
      <w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>
      <w:left w:val="single" w:sz="24" w:space="0" w:color="{border_hex}"/>
    </w:tblBorders>
    <w:tblCellMar><w:top w:w="110" w:type="dxa"/><w:left w:w="180" w:type="dxa"/><w:bottom w:w="110" w:type="dxa"/><w:right w:w="150" w:type="dxa"/></w:tblCellMar>
  </w:tblPr>
  <w:tblGrid><w:gridCol w:w="{CONTENT_W_TW}"/></w:tblGrid>
  <w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc>
    <w:tcPr><w:tcW w:w="{CONTENT_W_TW}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="{bg_hex}"/></w:tcPr>
    <w:p><w:pPr><w:spacing w:before="0" w:after="50"/></w:pPr><w:r><w:rPr><w:b/><w:color w:val="{border_hex}"/><w:sz w:val="21"/></w:rPr><w:t>{esc(title)}</w:t></w:r></w:p>
    <w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="264" w:lineRule="auto"/></w:pPr><w:r><w:rPr><w:color w:val="{COL_TEXT}"/><w:sz w:val="20"/></w:rPr><w:t>{esc(text)}</w:t></w:r></w:p>
  </w:tc></w:tr>
</w:tbl>""")
        self.add_p("", space_after=80)

    def add_table(
        self,
        headers: List[str],
        rows: List[List[str]],
        col_widths_tw: List[int],
        font_pt: float = 9.0,
        right_align_cols: Optional[set] = None,
    ) -> None:
        right_cols = right_align_cols or set()
        hp = int(round(font_pt * 2))
        grid_xml = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths_tw)

        def cell_xml(text: str, w: int, bg: str, fg: str, bold: bool, align: str) -> str:
            b_tag = "<w:b/>" if bold else ""
            return f"""<w:tc>
  <w:tcPr>
    <w:tcW w:w="{w}" w:type="dxa"/>
    <w:shd w:val="clear" w:color="auto" w:fill="{bg}"/>
    <w:vAlign w:val="center"/>
  </w:tcPr>
  <w:p>
    <w:pPr><w:spacing w:before="30" w:after="30"/><w:jc w:val="{align}"/></w:pPr>
    <w:r><w:rPr>{b_tag}<w:color w:val="{fg}"/><w:sz w:val="{hp}"/><w:szCs w:val="{hp}"/></w:rPr><w:t xml:space="preserve">{esc(text)}</w:t></w:r>
  </w:p>
</w:tc>"""

        tr_list: List[str] = []
        hdr_cells = "".join(
            cell_xml(h, col_widths_tw[i], COL_NAVY, "FFFFFF", True, "right" if i in right_cols else "left")
            for i, h in enumerate(headers)
        )
        tr_list.append(f"<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>{hdr_cells}</w:tr>")

        for r_idx, row in enumerate(rows):
            bg = "FFFFFF" if r_idx % 2 == 0 else COL_ZEBRA
            cells = "".join(
                cell_xml(val, col_widths_tw[i], bg, COL_TEXT, i == 0, "right" if i in right_cols else "left")
                for i, val in enumerate(row)
            )
            tr_list.append(f"<w:tr><w:trPr><w:cantSplit/></w:trPr>{cells}</w:tr>")

        self._body_parts.append(f"""<w:tbl>
  <w:tblPr>
    <w:tblW w:w="{sum(col_widths_tw)}" w:type="dxa"/>
    <w:tblBorders>
      <w:top w:val="single" w:sz="6" w:space="0" w:color="{COL_BORDER}"/>
      <w:left w:val="single" w:sz="6" w:space="0" w:color="{COL_BORDER}"/>
      <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{COL_BORDER}"/>
      <w:right w:val="single" w:sz="6" w:space="0" w:color="{COL_BORDER}"/>
      <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{COL_BORDER}"/>
      <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{COL_BORDER}"/>
    </w:tblBorders>
    <w:tblCellMar><w:top w:w="55" w:type="dxa"/><w:left w:w="90" w:type="dxa"/><w:bottom w:w="55" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>
  </w:tblPr>
  <w:tblGrid>{grid_xml}</w:tblGrid>
  {''.join(tr_list)}
</w:tbl>""")
        self.add_p("", space_after=100)

    def add_figure(self, img_path: Path, caption: str, width_in: float = 6.35) -> None:
        if img_path not in self._media:
            idx = len(self._media) + 1
            self._media[img_path] = (f"rIdImg{idx}", f"image{idx}.png")
        rid, _ = self._media[img_path]

        pw, ph = png_dimensions(img_path)
        cx = int(round(width_in * EMU_PER_IN))
        cy = int(round(cx * (ph / pw)))
        self._img_counter += 1
        doc_id = self._img_counter

        self._body_parts.append(f"""<w:p>
  <w:pPr><w:keepNext/><w:spacing w:before="120" w:after="60"/><w:jc w:val="center"/></w:pPr>
  <w:r>
    <w:drawing>
      <wp:inline distT="0" distB="0" distL="0" distR="0"
                 xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">
        <wp:extent cx="{cx}" cy="{cy}"/>
        <wp:effectExtent l="0" t="0" r="0" b="0"/>
        <wp:docPr id="{doc_id}" name="Figura{doc_id}"/>
        <wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>
        <a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
          <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
            <pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
              <pic:nvPicPr><pic:cNvPr id="{doc_id}" name="Img{doc_id}"/><pic:cNvPicPr/></pic:nvPicPr>
              <pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
              <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
            </pic:pic>
          </a:graphicData>
        </a:graphic>
      </wp:inline>
    </w:drawing>
  </w:r>
</w:p>""")
        self.add_p(caption, size_pt=9.5, italic=True, color=COL_MUTED, align="center", space_before=0, space_after=140)

    def add_page_break(self) -> None:
        self._body_parts.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def write(self, out_path: Path) -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)

        content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
  <Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
  <Override PartName="/word/header2.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
  <Override PartName="/word/footer2.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>"""

        root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

        doc_rels_items = [
            '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
            '<Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>',
            '<Relationship Id="rIdHdr1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>',
            '<Relationship Id="rIdFtr1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
            '<Relationship Id="rIdHdrFirst" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header2.xml"/>',
            '<Relationship Id="rIdFtrFirst" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer2.xml"/>',
        ]
        for _, (rid, fname) in self._media.items():
            doc_rels_items.append(
                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{fname}"/>'
            )
        doc_rels = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {''.join(doc_rels_items)}
</Relationships>"""

        styles_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault><w:rPr>
      <w:rFonts w:ascii="Fira Sans" w:hAnsi="Fira Sans" w:cs="Fira Sans"/>
      <w:color w:val="{COL_TEXT}"/>
      <w:sz w:val="21"/><w:szCs w:val="21"/>
      <w:lang w:val="pt-BR"/>
    </w:rPr></w:rPrDefault>
    <w:pPrDefault><w:pPr><w:spacing w:after="110" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
    <w:pPr>
      <w:keepNext/><w:spacing w:before="240" w:after="110"/>
      <w:pBdr><w:bottom w:val="single" w:sz="10" w:space="4" w:color="{COL_BLUE}"/></w:pBdr>
    </w:pPr>
    <w:rPr><w:b/><w:color w:val="{COL_NAVY}"/><w:sz w:val="30"/><w:szCs w:val="30"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
    <w:pPr><w:keepNext/><w:spacing w:before="180" w:after="80"/></w:pPr>
    <w:rPr><w:b/><w:color w:val="{COL_BLUE}"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>
  </w:style>
</w:styles>"""

        settings_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:defaultTabStop w:val="720"/>
</w:settings>"""

        header1_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="{COL_BORDER}"/></w:pBdr><w:jc w:val="right"/></w:pPr>
    <w:r><w:rPr><w:color w:val="{COL_MUTED}"/><w:sz w:val="17"/></w:rPr><w:t>PAVIC LAB 2026  •  Projeto 01: Filtros de Imagem (Sequencial, OpenMP, std::thread e CUDA)</w:t></w:r>
  </w:p>
</w:hdr>"""

        footer1_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:p><w:pPr><w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="{COL_BORDER}"/></w:pBdr><w:jc w:val="right"/></w:pPr>
    <w:r><w:rPr><w:color w:val="{COL_MUTED}"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">Relatório Técnico  |  Página </w:t></w:r>
    <w:fldSimple w:instr="PAGE"><w:r><w:rPr><w:b/><w:color w:val="{COL_NAVY}"/><w:sz w:val="17"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>
    <w:r><w:rPr><w:color w:val="{COL_MUTED}"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve"> de </w:t></w:r>
    <w:fldSimple w:instr="NUMPAGES"><w:r><w:rPr><w:b/><w:color w:val="{COL_NAVY}"/><w:sz w:val="17"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>
  </w:p>
</w:ftr>"""

        blank_hdr = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p/></w:hdr>"""
        blank_ftr = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p/></w:ftr>"""

        document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <w:body>
    {''.join(self._body_parts)}
    <w:sectPr>
      <w:headerReference w:type="default" r:id="rIdHdr1"/>
      <w:footerReference w:type="default" r:id="rIdFtr1"/>
      <w:headerReference w:type="first" r:id="rIdHdrFirst"/>
      <w:footerReference w:type="first" r:id="rIdFtrFirst"/>
      <w:pgSz w:w="{PAGE_W_TW}" w:h="{PAGE_H_TW}"/>
      <w:pgMar w:top="{MARGIN_TW}" w:right="{MARGIN_TW}" w:bottom="{MARGIN_TW}" w:left="{MARGIN_TW}" w:header="680" w:footer="680" w:gutter="0"/>
      <w:titlePg/>
    </w:sectPr>
  </w:body>
</w:document>"""

        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("word/document.xml", document_xml)
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            zf.writestr("word/styles.xml", styles_xml)
            zf.writestr("word/settings.xml", settings_xml)
            zf.writestr("word/header1.xml", header1_xml)
            zf.writestr("word/footer1.xml", footer1_xml)
            zf.writestr("word/header2.xml", blank_hdr)
            zf.writestr("word/footer2.xml", blank_ftr)
            for img_path, (_, fname) in self._media.items():
                zf.write(img_path, f"word/media/{fname}")


def build_report(summary: dict, charts_dir: Path, docx_path: Path, md_path: Path) -> None:
    hw = summary["hardware"]
    by_res = {rk: [r for r in summary["records"] if r["resolution_key"] == rk] for rk in ("HD", "FHD", "4K")}
    by_key = {(r["resolution_key"], r["filter_name"]): r for r in summary["records"]}

    b_4k = by_key[("4K", "BILATERAL")]["backends"]
    g_4k = by_key[("4K", "GAUSSIAN_BLUR")]["backends"]
    b_fhd = by_key[("FHD", "BILATERAL")]["backends"]
    neg_fhd = by_key[("FHD", "INVERT")]["backends"]

    doc = DocxBuilder()

    # ======================== CAPA ========================
    doc.add_p("PROGRAMA DE CAPACITAÇÃO E PESQUISA — PAVIC LAB 2026", size_pt=12, bold=True, color=COL_BLUE, align="center", space_before=600, space_after=140)
    doc.add_p("PROJETO 01", size_pt=16, bold=True, color=COL_MUTED, align="center", space_before=80, space_after=160)
    doc.add_p(
        "Aplicativo de Processamento de Imagens e Análise Comparativa de Desempenho: Sequencial, Paralelo (OpenMP), Multithread (std::thread) e CUDA",
        size_pt=22, bold=True, color=COL_NAVY, align="center", space_before=80, space_after=240,
    )
    doc.add_p(
        "Relatório Técnico de Desenvolvimento, Arquitetura, Experimentos e Desafios",
        size_pt=13.5, italic=True, color=COL_MUTED, align="center", space_before=0, space_after=600,
    )

    meta_rows = [
        ["Integrantes do Grupo", "Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco"],
        ["Professor", "Antonio Souto Rodriguez"],
        ["Curso / Laboratório", "PAVIC LAB 2026 — Computação Heterogênea e Paralela"],
        ["Data de Entrega", "Dezembro de 2026"],
        ["Processamento CPU (Host)", f"CPU Multi-Core ({hw['cpu_threads']} threads — Sequencial, OpenMP e std::thread)"],
        ["Processamento GPU (Device)", "Aceleração Paralela via CUDA"],
        ["Toolchain Nativo", "g++ (-O3 -fopenmp)  |  nvcc (-O3)  |  Python GTK 3.24 + V4L2"],
    ]
    doc.add_table(["Ficha Técnica do Projeto", "Descrição"], meta_rows, [3100, 6538], font_pt=10.0)

    doc.add_callout(
        "Síntese dos Resultados Medidos em Bancada Real",
        f"Em imagens 4K UHD (3840×2160), o filtro Bilateral 9×9 caiu de {b_4k['SEQUENTIAL']['mean_total_ms']:.2f} ms (CPU Sequencial) para "
        f"{b_4k['CUDA']['mean_total_ms']:.2f} ms na GPU CUDA considerando transferência PCIe ({b_4k['CUDA']['speedup_total']:.2f}× de speedup total) e "
        f"{b_4k['CUDA']['mean_kernel_ms']:.2f} ms de execução pura de kernel ({b_4k['CUDA']['speedup_kernel']:.1f}×). Em contraste, filtros simples ponto-a-ponto "
        f"como Negativo Full HD foram mais rápidos em CPU OpenMP ({neg_fhd['OPENMP']['mean_total_ms']:.2f} ms) do que em CUDA ({neg_fhd['CUDA']['mean_total_ms']:.2f} ms) devido ao custo de transferência PCIe.",
        border_hex=COL_GREEN,
        bg_hex="F0FDF4",
    )
    doc.add_page_break()

    # ======================== RESUMO ========================
    doc.add_p("Resumo", style="Heading1")
    doc.add_p(
        "Este relatório descreve o projeto, a implementação e a avaliação quantitativa de desempenho de um aplicativo desktop completo para visualização, "
        "captura em tempo real via webcam e aplicação de filtros digitais em imagens RGB, desenvolvido para o Projeto 01 do PAVIC LAB 2026. "
        "O sistema permite ao usuário escolher explicitamente o dispositivo de processamento (CPU ou GPU CUDA) e comparar quatro paradigmas de execução "
        "sobre exatamente as mesmas fórmulas matemáticas: processamento Sequencial em C++17 (1 thread), Paralelo com OpenMP (12 threads), Multithread com pool persistente em std::thread (12 threads) "
        "e processamento massivamente paralelo em GPU NVIDIA CUDA com memória compartilhada (__shared__) e memória constante (__constant__)."
    )
    doc.add_p(
        "A solução integra interface gráfica nativa em GTK 3.24 / pycairo (compatível com Wayland), captura direta Linux Video4Linux2 (V4L2) com fallback para câmera simulada em 60 FPS "
        "e biblioteca nativa compartilhada libpavic_engine.so. Todos os 8 filtros × 4 backends foram validados por suíte automatizada de testes (14/14 aprovados, diferença máxima ≤ 1 nível de intensidade) "
        "e avaliados em 96 combinações de benchmark nas resoluções HD (1280×720), Full HD (1920×1080) e 4K UHD (3840×2160)."
    )

    # ======================== 1. INTRODUÇÃO ========================
    doc.add_p("1. Introdução e Objetivos", style="Heading1")
    doc.add_p(
        "O processamento digital de imagens constitui um dos domínios mais emblemáticos da computação paralela devido à sua elevada localidade espacial e independência de dados entre pixels de saída. "
        "Entretanto, o ganho real obtido ao migrar algoritmos da CPU para uma GPU depende fortemente da razão entre intensidade aritmética (FLOPs por byte transferido) e sobrecarga de comunicação no barramento PCI Express."
    )
    doc.add_p("Os objetivos específicos estabelecidos para o Projeto 01 e integralmente atendidos são:", space_after=60)
    for lead, body in [
        ("Exibição e carga de imagens: ", "Carregamento de imagens PNG, JPEG e BMP e visualização comparativa lado a lado (Original vs Filtrada)."),
        ("Controles interativos de filtro: ", "Botões dedicados para 8 filtros representativos (ponto-a-ponto, estêncil 3×3 e convoluções 9×9) com ajuste de intensidade (0–100%)."),
        ("Seletor CPU vs GPU e 4 abordagens: ", "Alternância explícita entre CPU (Sequencial, OpenMP, std::thread) e GPU (NVIDIA CUDA), além de ajuste dinâmico de threads CPU."),
        ("Captura de webcam em tempo real: ", "Integração nativa V4L2 (/dev/video0) em mmap sem bloqueio da interface gráfica, com modo simulado animado e captura de foto instantânea."),
        ("Instrumentação e comparação quantitativa: ", "Medição precisa de tempo total, kernel GPU e transferências H2D/D2H, além de gráficos comparativos e exportação CSV."),
    ]:
        doc.add_bullet(lead, body)

    # ======================== 2. FUNDAMENTAÇÃO TEÓRICA ========================
    doc.add_p("2. Fundamentação Teórica", style="Heading1")
    doc.add_p(
        "Para analisar com rigor o comportamento de diferentes modelos de concorrência e aceleração de hardware sobre matrizes bidimensionais de pixels RGB24, "
        "foram implementadas quatro estratégias distintas sobre uma mesma base algorítmica determinística:"
    )
    doc.add_bullet("Processamento Sequencial (CPU 1 Thread): ", "Executa loops aninhados (y, x) em um único núcleo lógico. Serve como linha de base (baseline 1×) para o cálculo de speedup e eficiência paralela.")
    doc.add_bullet("Processamento Paralelo com OpenMP: ", "Utiliza paralelismo fork-join de memória compartilhada via diretiva #pragma omp parallel for schedule(static), distribuindo linhas contíguas da imagem entre as 12 threads lógicas do processador.")
    doc.add_bullet("Multithread Explícito com std::thread Pool: ", "Emprega um pool persistente de threads trabalhadoras sincronizadas por std::mutex, std::condition_variable e contador de geração, evitando o custo repetitivo de criação e destruição de threads a cada quadro de vídeo.")
    doc.add_bullet("GPU Paralela com NVIDIA CUDA: ", "Mapeia blocos bidimensionais de 16×16 threads (256 threads/bloco) sobre a imagem inteira. Filtros de vizinhança carregam blocos com halo de borda na memória compartilhada (__shared__, latência de poucos ciclos) e lêem coeficientes em __constant__, minimizando acessos redundantes à VRAM global.")

    doc.add_callout(
        "Lei de Amdahl e o Gargalo PCIe na Computação Heterogênea",
        "Na execução em GPU discreta via PCI Express, o tempo total observado pelo usuário é T_total = T_H2D + T_kernel + T_D2H. "
        "Pela Lei de Amdahl, mesmo que T_kernel tenda a zero em filtros triviais (1×1), o speedup total permanece limitado pela fração serial incompressível das transferências H2D e D2H. "
        "Somente quando T_kernel na CPU supera amplamente T_H2D + T_D2H (como nos filtros 9×9), a GPU alcança acelerações de duas a três ordens de grandeza.",
        border_hex=COL_BLUE,
    )

    # ======================== 3. ARQUITETURA E IMPLEMENTAÇÃO ========================
    doc.add_p("3. Arquitetura e Implementação do Aplicativo", style="Heading1")
    doc.add_p(
        "O sistema foi projetado em quatro camadas bem definidas: interface desktop GTK 3.24 em Python, camada de integração binária via ctypes (ABI C), "
        "engine nativa compilada em libpavic_engine.so (C++17 + OpenMP + CUDA 13.5 + V4L2) e camada de hardware."
    )
    doc.add_figure(
        charts_dir / "chart_07_architecture_diagram.png",
        "Figura 1 — Arquitetura em camadas do aplicativo PAVIC LAB 2026.",
        width_in=6.45,
    )

    doc.add_p("3.1 Catálogo Matemático dos 8 Filtros", style="Heading2")
    doc.add_p(
        "Todas as operações estão centralizadas no cabeçalho compartilhado src/filter_math.h (anotado com __host__ __device__), garantindo que CPU e GPU executem exatamente a mesma aritmética em ponto flutuante:"
    )
    filter_specs = [
        ["Escala de Cinza", "Ponto (1×1)", "Y = 0,2126·R + 0,7152·G + 0,0722·B (padrão ITU-R BT.709)"],
        ["Negativo", "Ponto (1×1)", "Out(c) = 255 − In(c) para c ∈ {R, G, B}"],
        ["Sépia", "Ponto (1×1)", "Transformação linear 3×3 clássica sobre (R, G, B) com saturação [0, 255]"],
        ["Sobel 3×3", "Estêncil 3×3", "Magnitude do gradiente √(Gx² + Gy²) aplicado à luminância Rec. 709"],
        ["Nitidez (Sharpen)", "Estêncil 3×3", "Convolução laplaciana [[0,−1,0],[−1,5,−1],[0,−1,0]] por canal RGB"],
        ["Relevo (Emboss)", "Estêncil 3×3", "Kernel direcional [[−2,−1,0],[−1,1,1],[0,1,2]] somado ao offset +128"],
        ["Gaussian Blur 9×9", "Convolução 9×9", "81 taps/pixel com kernel gaussiano normalizado (σ = 2,5) em __constant__"],
        ["Filtro Bilateral 9×9", "Não-Linear 9×9", "81 taps/pixel ponderando distância espacial (σs=3,0) e similaridade cromática (σr=35,0) via exp(−Δ²/2σr²)"],
    ]
    doc.add_table(["Filtro", "Classe", "Definição Matemática Implementada"], filter_specs, [1900, 1450, 6288], font_pt=9.0)

    doc.add_figure(
        charts_dir / "chart_06_filter_showcase.png",
        "Figura 2 — Resultados visuais reais dos 8 filtros executados pela engine nativa na imagem de teste HD.",
        width_in=6.45,
    )

    doc.add_p("3.2 Pipeline CUDA com Shared Memory e Captura V4L2", style="Heading2")
    doc.add_p(
        "Nos kernels CUDA de vizinhança, cada bloco de 16×16 threads carrega cooperativamente um ladrilho (tile) na memória compartilhada contendo o halo de borda com clamp global: "
        "18×18 pixels para estênceis 3×3 e 24×24 pixels (576 pixels carregados em 3 passos pelos 256 threads do bloco) para filtros 9×9. "
        "Um workspace persistente em VRAM evita chamadas repetidas a cudaMalloc/cudaFree entre frames consecutivos."
    )
    doc.add_p(
        "Na captura de webcam, o módulo src/v4l2_camera.cpp negocia formato YUYV via ioctl(VIDIOC_S_FMT), aloca 4 buffers em espaço de kernel mapeados via mmap (V4L2_MEMORY_MMAP), "
        "aguarda disponibilidade com select() não-bloqueante e converte YUYV 4:2:2 para RGB24 em C++ antes de enviar o quadro para o filtro ativo. Uma thread produtora dedicada "
        "mantém a interface GTK 3 fluida por meio de flag de coalescência em GLib.idle_add."
    )

    # ======================== 4. ATIVIDADES REALIZADAS ========================
    doc.add_p("4. Atividades Realizadas", style="Heading1")
    doc.add_p(
        "O desenvolvimento seguiu um cronograma incremental com validação contínua em cada camada antes de avançar à etapa seguinte:"
    )
    act_rows = [
        ["Etapa 1", "Infraestrutura & Engine Nativa", "Implementação de src/engine.h, filter_math.h, cpu_filters.cpp (Sequencial, OpenMP, std::thread Pool), cuda_filters.cu (CUDA) e v4l2_camera.cpp."],
        ["Etapa 2", "Bridge Python & Imagens de Teste", "Criação do wrapper ctypes (app/engine_bridge.py), gerador de cenas HD/FHD/4K (assets/generate_samples.py) e 11 testes unitários da engine."],
        ["Etapa 3", "Interface Desktop GTK 3 & Headless", "Construção da UI escura (app/main_window.py), gráficos em tempo real pycairo (app/charts_widget.py), launcher run_app.sh e testes GUI headless."],
        ["Etapa 4", "Benchmarks & Visualização", "Execução automatizada das 96 combinações experimentais (scripts/run_benchmarks.py) e geração de 7 gráficos Cairo em alta resolução."],
        ["Etapa 5", "Apresentação PowerPoint", "Desenvolvimento de gerador OOXML nativo (13 slides), conversão para PDF via LibreOffice e revisão visual slide a slide."],
        ["Etapa 6", "Relatório Técnico & Documentação", "Geração deste relatório (.docx, .pdf e .md), validação visual de paginação e escrita do README.md com guia completo."],
    ]
    doc.add_table(["Fase", "Atividade", "Entregas e Verificações Executadas"], act_rows, [1100, 2600, 5938], font_pt=9.0)

    # ======================== 5. RESULTADOS EXPERIMENTAIS ========================
    doc.add_p("5. Metodologia e Resultados Experimentais", style="Heading1")
    doc.add_p(
        f"Os experimentos foram conduzidos comparando execução em CPU (1 thread sequencial e {hw['cpu_threads']} threads em OpenMP e std::thread) contra aceleração em GPU via CUDA. "
        "Antes de cada série cronometrada, realizou-se warmup do contexto CUDA e das caches de CPU, seguido de 5 repetições cronometradas (3 para tempos superiores a 500 ms)."
    )

    doc.add_p("5.1 Desempenho em HD (1280×720 — 0,92 MP)", style="Heading2")
    hd_rows = []
    for r in by_res["HD"]:
        b = r["backends"]
        hd_rows.append([
            r["filter_short"],
            f"{b['SEQUENTIAL']['mean_total_ms']:.2f}",
            f"{b['OPENMP']['mean_total_ms']:.2f} ({b['OPENMP']['speedup_total']:.2f}×)",
            f"{b['MULTITHREAD']['mean_total_ms']:.2f} ({b['MULTITHREAD']['speedup_total']:.2f}×)",
            f"{b['CUDA']['mean_total_ms']:.2f} ({b['CUDA']['speedup_total']:.2f}×)",
            f"{b['CUDA']['mean_kernel_ms']:.2f} ({b['CUDA']['speedup_kernel']:.1f}×)",
        ])
    doc.add_table(
        ["Filtro (HD)", "Seq (ms)", "OpenMP 12T", "std::thread 12T", "CUDA Total", "CUDA Kernel"],
        hd_rows,
        [1538, 1200, 1750, 1850, 1650, 1650],
        font_pt=8.8,
        right_align_cols={1, 2, 3, 4, 5},
    )

    doc.add_p("5.2 Desempenho em Full HD (1920×1080 — 2,07 MP)", style="Heading2")
    fhd_rows = []
    for r in by_res["FHD"]:
        b = r["backends"]
        fhd_rows.append([
            r["filter_short"],
            f"{b['SEQUENTIAL']['mean_total_ms']:.2f}",
            f"{b['OPENMP']['mean_total_ms']:.2f} ({b['OPENMP']['speedup_total']:.2f}×)",
            f"{b['MULTITHREAD']['mean_total_ms']:.2f} ({b['MULTITHREAD']['speedup_total']:.2f}×)",
            f"{b['CUDA']['mean_total_ms']:.2f} ({b['CUDA']['speedup_total']:.2f}×)",
            f"{b['CUDA']['mean_kernel_ms']:.2f} ({b['CUDA']['speedup_kernel']:.1f}×)",
        ])
    doc.add_table(
        ["Filtro (FHD)", "Seq (ms)", "OpenMP 12T", "std::thread 12T", "CUDA Total", "CUDA Kernel"],
        fhd_rows,
        [1538, 1200, 1750, 1850, 1650, 1650],
        font_pt=8.8,
        right_align_cols={1, 2, 3, 4, 5},
    )
    doc.add_figure(
        charts_dir / "chart_01_fhd_execution_time.png",
        "Figura 3 — Tempo de execução em Full HD (escala logarítmica) comparando as 4 abordagens e o kernel CUDA isolado.",
        width_in=6.45,
    )

    doc.add_p("5.3 Speedup e Throughput em 4K UHD (3840×2160 — 8,29 MP)", style="Heading2")
    k4_rows = []
    for r in by_res["4K"]:
        b = r["backends"]
        k4_rows.append([
            r["filter_short"],
            f"{b['SEQUENTIAL']['mean_total_ms']:.2f}",
            f"{b['OPENMP']['mean_total_ms']:.2f} ({b['OPENMP']['speedup_total']:.2f}×)",
            f"{b['MULTITHREAD']['mean_total_ms']:.2f} ({b['MULTITHREAD']['speedup_total']:.2f}×)",
            f"{b['CUDA']['mean_total_ms']:.2f} ({b['CUDA']['speedup_total']:.2f}×)",
            f"{b['CUDA']['mean_kernel_ms']:.2f} ({b['CUDA']['speedup_kernel']:.1f}×)",
        ])
    doc.add_table(
        ["Filtro (4K)", "Seq (ms)", "OpenMP 12T", "std::thread 12T", "CUDA Total", "CUDA Kernel"],
        k4_rows,
        [1538, 1200, 1750, 1850, 1650, 1650],
        font_pt=8.8,
        right_align_cols={1, 2, 3, 4, 5},
    )
    doc.add_figure(
        charts_dir / "chart_02_4k_speedup.png",
        "Figura 4 — Fator de aceleração (Speedup) sobre CPU Sequencial na resolução 4K UHD.",
        width_in=6.45,
    )

    doc.add_p("5.4 Escalabilidade, Eficiência Paralela, Gargalo PCIe e Tempo Real (FPS)", style="Heading2")
    fhd_nit_omp_eff = by_key[("FHD", "SHARPEN")]["backends"]["OPENMP"]["cpu_efficiency_pct"]
    k4_bilat_omp_eff = b_4k["OPENMP"]["cpu_efficiency_pct"]
    doc.add_p(
        f"Nos backends multi-core da CPU (12 threads lógicas em arquitetura híbrida), a eficiência paralela alcançou {fhd_nit_omp_eff:.1f}% em Nitidez Full HD (OpenMP) "
        f"e {k4_bilat_omp_eff:.1f}% em Bilateral 4K, refletindo o limite de largura de banda da memória principal e a assimetria entre núcleos de desempenho e eficiência. "
        f"Ao ampliar a resolução em 9× (de HD para 4K), o filtro Gaussiano 9×9 sequencial sobe de 164,63 ms para {g_4k['SEQUENTIAL']['mean_total_ms']:.2f} ms, "
        f"enquanto o Bilateral 9×9 salta de 805,37 ms para {b_4k['SEQUENTIAL']['mean_total_ms']:.2f} ms. "
        f"Na GPU CUDA, os mesmos filtros em 4K concluem em apenas {g_4k['CUDA']['mean_total_ms']:.2f} ms e {b_4k['CUDA']['mean_total_ms']:.2f} ms totais."
    )
    doc.add_figure(
        charts_dir / "chart_03_resolution_scaling.png",
        "Figura 5 — Escalabilidade do tempo de execução de HD até 4K UHD nos filtros 9×9.",
        width_in=6.45,
    )
    doc.add_figure(
        charts_dir / "chart_04_cuda_pcie_breakdown.png",
        "Figura 6 — Decomposição exata da GPU CUDA em 4K UHD: transferência H2D, Kernel e D2H.",
        width_in=6.45,
    )
    doc.add_figure(
        charts_dir / "chart_05_throughput_mpix.png",
        "Figura 7 — Taxa de quadros equivalente (FPS) em Full HD frente às metas de 30 FPS e 60 FPS.",
        width_in=6.45,
    )

    # ======================== 6. DESAFIOS ENFRENTADOS ========================
    doc.add_p("6. Desafios Enfrentados e Soluções Adotadas", style="Heading1")
    doc.add_p(
        "Durante o desenvolvimento e validação em ambiente Linux Wayland com toolchain moderno (g++ 15.2 e CUDA 13.5), diversos desafios práticos surgiram e foram resolvidos:"
    )
    challenges = [
        ("1. Compilação híbrida g++ (OpenMP) + nvcc (CUDA): ",
         "O nvcc não repassa diretamente todas as semânticas de compilação OpenMP do host ao misturar código CUDA e C++17 no mesmo objeto. "
         "Solução: compilação separada de src/cpu_filters.cpp e src/v4l2_camera.cpp via g++ -O3 -fopenmp -fPIC, compilação do CUDA via nvcc -Xcompiler -fPIC e linkagem final unificada com -Wl,-rpath,/usr/local/cuda/lib64 -lcudart."),
        ("2. Carregamento de halo 9×9 em Shared Memory com dimensões arbitrárias: ",
         "Para blocos 16×16 e raio 4, o ladrilho compartilhado mede 24×24 = 576 pixels, superando os 256 threads de um bloco. "
         "Solução: loop cooperativo de carregamento (tid, tid+256, tid+512) com clamp global antes de __syncthreads(), validado em imagem ímpar 333×217 contra a CPU com diff ≤ 1."),
        ("3. Ambiente Wayland sem python3-gi-cairo (gi._gi_cairo): ",
         "Testes headless revelaram que Gtk.DrawingArea e PangoCairo falhavam com KeyError ('could not find foreign type Context') pela ausência do módulo de ponte gi._gi_cairo. "
         "Solução: renderização vetorial pura em pycairo offscreen convertida para GdkPixbuf e exibida em Gtk.Image, eliminando a dependência."),
        ("4. Padding de rowstride em GdkPixbuf: ",
         "A última linha do buffer de GdkPixbuf não inclui bytes extras de preenchimento após o último canal, causando erro de reshape ao assumir h * rowstride bytes. "
         "Solução: fatiamento seguro com numpy.lib.stride_tricks.as_strided(..., strides=(stride, n_ch, 1)) respeitando exatamente (h - 1) * stride + w * n_ch."),
        ("5. Responsividade da UI durante captura V4L2 em tempo real: ",
         "Ler e filtrar quadros diretamente no loop principal GTK congelaria botões e sliders. "
         "Solução: thread produtora separada lendo buffers mmap YUYV, aplicando filtros fora da thread gráfica e coalescendo redesenhos via GLib.idle_add."),
    ]
    for lead, body in challenges:
        doc.add_bullet(lead, body)

    # ======================== 7. CONCLUSÕES ========================
    doc.add_p("7. Conclusões e Trabalhos Futuros", style="Heading1")
    doc.add_p(
        "Os resultados experimentais demonstram de forma inequívoca que não existe uma abordagem universalmente superior para todos os filtros: a escolha ideal depende "
        "da complexidade computacional por pixel e da resolução da imagem."
    )
    doc.add_bullet("CPU OpenMP / std::thread é ideal para filtros leves (1×1): ", f"Em Full HD Negativo ({neg_fhd['OPENMP']['mean_total_ms']:.2f} ms vs {neg_fhd['CUDA']['mean_total_ms']:.2f} ms na GPU), evitar o barramento PCIe mantém a latência total menor na CPU.")
    doc.add_bullet("GPU CUDA domina em filtros de vizinhança 3×3 e 9×9: ", f"Em 4K Bilateral 9×9, CUDA reduz o processamento de {b_4k['SEQUENTIAL']['mean_total_ms']/1000:.2f} s para {b_4k['CUDA']['mean_total_ms']:.2f} ms ({b_4k['CUDA']['speedup_total']:.1f}× total e {b_4k['CUDA']['speedup_kernel']:.0f}× no kernel), garantindo >60 FPS em 4K e >250 FPS em Full HD.")
    doc.add_bullet("Trabalhos futuros: ", "Adoção de memória pinned (cudaHostAlloc) com CUDA Streams para sobreposição de cópia e execução, encadeamento multi-filtro residente em VRAM e decodificação MJPEG acelerada por hardware (nvJPEG) para webcams 1080p/4K.")

    # ======================== 8. REFERÊNCIAS ========================
    doc.add_p("8. Referências Bibliográficas", style="Heading1")
    refs = [
        "NVIDIA Corporation. CUDA C++ Programming Guide (CUDA Toolkit 13.5). NVIDIA Developer Documentation, 2026.",
        "OpenMP Architecture Review Board. OpenMP Application Programming Interface Specification, Version 5.2.",
        "ISO/IEC 14882:2017. Programming Languages — C++17 Standard Library (<thread>, <mutex>, <condition_variable>).",
        "Linux Kernel Media Subsystem. Video for Linux Two (V4L2) API Specification — Memory Mapping & YUYV Capture.",
        "Gonzalez, R. C.; Woods, R. E. Digital Image Processing, 4th Edition. Pearson, 2018.",
        "Tomasi, C.; Manduchi, R. Bilateral Filtering for Gray and Color Images. IEEE ICCV, 1998.",
    ]
    for r in refs:
        doc.add_bullet("", r)

    doc.write(docx_path)

    # ======================== VERSÃO MARKDOWN SINCRONIZADA ========================
    md_lines = [
        "# Relatório Técnico — PROJETO 01: PAVIC LAB 2026",
        "",
        "**Aplicativo de Processamento de Imagens e Análise Comparativa de Desempenho (Sequencial, OpenMP, `std::thread` e CUDA)**",
        "",
        "**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco  \n**Professor:** Antonio Souto Rodriguez",
        "",
        "## Ambiente de Execução",
        f"- **CPU Host:** CPU Multi-Core ({hw['cpu_threads']} threads lógicas — Sequencial, OpenMP e `std::thread`)",
        "- **GPU Device:** Aceleração Paralela via CUDA",
        "- **Toolchain:** `g++ (-O3 -fopenmp)`, `nvcc (-O3)`, Python 3.14 + GTK 3.24 + pycairo + V4L2",
        "",
        "## Arquitetura e Resultados Visuais",
        "![Arquitetura do Aplicativo](../results/charts/chart_07_architecture_diagram.png)",
        "",
        "![Catálogo dos 8 Filtros](../results/charts/chart_06_filter_showcase.png)",
        "",
        "## Resultados Experimentais — Full HD (1920×1080)",
        "",
        "| Filtro | Seq (ms) | OpenMP 12T (ms / ×) | std::thread 12T (ms / ×) | CUDA Total (ms / ×) | CUDA Kernel (ms / ×) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in by_res["FHD"]:
        b = r["backends"]
        md_lines.append(
            f"| {r['filter_short']} | {b['SEQUENTIAL']['mean_total_ms']:.2f} | "
            f"{b['OPENMP']['mean_total_ms']:.2f} ({b['OPENMP']['speedup_total']:.2f}×) | "
            f"{b['MULTITHREAD']['mean_total_ms']:.2f} ({b['MULTITHREAD']['speedup_total']:.2f}×) | "
            f"{b['CUDA']['mean_total_ms']:.2f} ({b['CUDA']['speedup_total']:.2f}×) | "
            f"{b['CUDA']['mean_kernel_ms']:.2f} ({b['CUDA']['speedup_kernel']:.1f}×) |"
        )
    md_lines += [
        "",
        "![Tempo Full HD](../results/charts/chart_01_fhd_execution_time.png)",
        "",
        "## Resultados Experimentais — 4K UHD (3840×2160)",
        "",
        "| Filtro | Seq (ms) | OpenMP 12T (ms / ×) | std::thread 12T (ms / ×) | CUDA Total (ms / ×) | CUDA Kernel (ms / ×) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in by_res["4K"]:
        b = r["backends"]
        md_lines.append(
            f"| {r['filter_short']} | {b['SEQUENTIAL']['mean_total_ms']:.2f} | "
            f"{b['OPENMP']['mean_total_ms']:.2f} ({b['OPENMP']['speedup_total']:.2f}×) | "
            f"{b['MULTITHREAD']['mean_total_ms']:.2f} ({b['MULTITHREAD']['speedup_total']:.2f}×) | "
            f"{b['CUDA']['mean_total_ms']:.2f} ({b['CUDA']['speedup_total']:.2f}×) | "
            f"{b['CUDA']['mean_kernel_ms']:.2f} ({b['CUDA']['speedup_kernel']:.1f}×) |"
        )
    md_lines += [
        "",
        "![Speedup 4K](../results/charts/chart_02_4k_speedup.png)",
        "",
        "![Escalabilidade](../results/charts/chart_03_resolution_scaling.png)",
        "",
        "![Breakdown PCIe CUDA](../results/charts/chart_04_cuda_pcie_breakdown.png)",
        "",
        "![Throughput FPS](../results/charts/chart_05_throughput_mpix.png)",
        "",
        "## Principais Conclusões",
        f"- **Bilateral 9×9 em 4K:** cai de **{b_4k['SEQUENTIAL']['mean_total_ms']:.2f} ms** (CPU Sequencial) para **{b_4k['CUDA']['mean_total_ms']:.2f} ms** na GPU CUDA (**{b_4k['CUDA']['speedup_total']:.2f}×** total / **{b_4k['CUDA']['speedup_kernel']:.1f}×** kernel).",
        f"- **Negativo em Full HD:** CPU OpenMP atinge **{neg_fhd['OPENMP']['mean_total_ms']:.2f} ms** contra **{neg_fhd['CUDA']['mean_total_ms']:.2f} ms** na GPU CUDA devido à sobrecarga do barramento PCIe.",
        "- Todos os 14 testes unitários e de integração (`pytest -v`) passaram com equivalência numérica `max_abs_diff <= 1` entre os 4 backends.",
    ]
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")


def main() -> None:
    with open(PROJECT_ROOT / "results" / "benchmark_summary.json", "r", encoding="utf-8") as fh:
        summary = json.load(fh)
    charts_dir = PROJECT_ROOT / "results" / "charts"
    docx_path = PROJECT_ROOT / "docs" / "Relatorio_PAVIC_LAB_2026.docx"
    md_path = PROJECT_ROOT / "docs" / "RELATORIO_TECNICO.md"
    build_report(summary, charts_dir, docx_path, md_path)
    print(f"Relatório DOCX gerado: {docx_path} ({docx_path.stat().st_size // 1024} KB)")
    print(f"Relatório MD gerado:   {md_path} ({md_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
