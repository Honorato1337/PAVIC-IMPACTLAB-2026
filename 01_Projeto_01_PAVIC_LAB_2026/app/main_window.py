"""Aplicativo Desktop GTK 3 — PROJETO 01: PAVIC LAB 2026."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys
import threading
import time
from typing import Dict, List, Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402
import numpy as np  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.charts_widget import ComparisonChartWidget, LiveFpsSparklineWidget  # noqa: E402
from app.engine_bridge import (  # noqa: E402
    ACTIVE_FILTERS,
    BACKEND_META,
    FILTER_META,
    BackendType,
    FilterMetrics,
    FilterType,
    PavicEngine,
    V4L2Camera,
    load_image_rgb,
    rgb_to_pixbuf,
    save_image_rgb,
)

LAB_CSS = b"""
window, .main-bg {
    background-color: #0B1120;
    color: #E2E8F0;
}
headerbar {
    background: linear-gradient(180deg, #111827, #0F172A);
    border-bottom: 1px solid #1E293B;
    color: #F8FAFC;
    padding: 4px 8px;
}
.sidebar-panel {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
}
.section-card {
    background-color: #162033;
    border: 1px solid #263449;
    border-radius: 10px;
    padding: 10px;
}
.section-title {
    color: #93C5FD;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.6px;
}
.kpi-card {
    background-color: #162033;
    border: 1px solid #263449;
    border-radius: 8px;
    padding: 8px 10px;
}
.kpi-label {
    color: #94A3B8;
    font-size: 10px;
}
.kpi-value {
    color: #F8FAFC;
    font-weight: 700;
    font-size: 14px;
}
button.filter-btn {
    background: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 6px 8px;
    font-size: 12px;
}
button.filter-btn:hover {
    background: #273549;
    border-color: #38BDF8;
}
button.filter-btn:checked {
    background: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
    font-weight: 700;
}
button.device-cpu:checked {
    background: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
    font-weight: 700;
}
button.device-gpu:checked {
    background: #4D7C0F;
    color: #FFFFFF;
    border-color: #76B900;
    font-weight: 700;
}
button.primary-action {
    background: #0284C7;
    color: #FFFFFF;
    border: 1px solid #38BDF8;
    border-radius: 7px;
    font-weight: 700;
    padding: 7px 12px;
}
button.primary-action:hover {
    background: #0369A1;
}
button.webcam-active:checked {
    background: #B91C1C;
    color: #FFFFFF;
    border-color: #F87171;
    font-weight: 700;
}
notebook tab {
    background-color: #0F172A;
    color: #94A3B8;
    padding: 5px 12px;
}
notebook tab:checked {
    background-color: #162033;
    color: #38BDF8;
    font-weight: 700;
}
.canvas-frame {
    background-color: #0A101F;
    border: 1px solid #263449;
    border-radius: 8px;
}
.canvas-header {
    background-color: #131D32;
    border-bottom: 1px solid #263449;
    padding: 6px 10px;
}
.canvas-title {
    color: #93C5FD;
    font-weight: 700;
    font-size: 12px;
}
.canvas-badge {
    color: #CBD5E1;
    font-family: monospace;
    font-size: 11px;
}
treeview {
    background-color: #0F172A;
    color: #E2E8F0;
}
treeview:selected {
    background-color: #0284C7;
}
"""


class ImageCanvas(Gtk.Box):
    """Canvas GTK que exibe um Pixbuf escalado proporcionalmente + cabeçalho informativo."""

    def __init__(self, title: str, _accent_rgb: tuple[float, float, float]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.get_style_context().add_class("canvas-frame")
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_size_request(340, 260)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        header.get_style_context().add_class("canvas-header")
        lbl_title = Gtk.Label(label=title, xalign=0)
        lbl_title.get_style_context().add_class("canvas-title")
        self._lbl_badge = Gtk.Label(label="Sem imagem", xalign=1)
        self._lbl_badge.get_style_context().add_class("canvas-badge")
        header.pack_start(lbl_title, False, False, 0)
        header.pack_end(self._lbl_badge, False, False, 0)
        self.pack_start(header, False, False, 0)

        self._viewport = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._viewport.set_hexpand(True)
        self._viewport.set_vexpand(True)
        self._image = Gtk.Image()
        self._viewport.pack_start(self._image, True, True, 0)
        self.pack_start(self._viewport, True, True, 0)

        self.pixbuf: Optional[GdkPixbuf.Pixbuf] = None
        self._view_w = 540
        self._view_h = 360
        self._viewport.connect("size-allocate", self._on_viewport_allocate)

    def set_image(self, rgb: Optional[np.ndarray], badge_text: str) -> None:
        self.pixbuf = rgb_to_pixbuf(rgb) if rgb is not None else None
        self._lbl_badge.set_text(badge_text)
        self._refresh_scaled()

    def _on_viewport_allocate(self, _widget: Gtk.Widget, alloc: Gdk.Rectangle) -> None:
        nw = max(120, alloc.width - 10)
        nh = max(120, alloc.height - 10)
        if abs(nw - self._view_w) >= 4 or abs(nh - self._view_h) >= 4:
            self._view_w = nw
            self._view_h = nh
            self._refresh_scaled()

    def _refresh_scaled(self) -> None:
        if self.pixbuf is None:
            self._image.clear()
            return
        pw = self.pixbuf.get_width()
        ph = self.pixbuf.get_height()
        scale = min(self._view_w / pw, self._view_h / ph)
        dw = max(1, int(round(pw * scale)))
        dh = max(1, int(round(ph * scale)))
        if dw == pw and dh == ph:
            self._image.set_from_pixbuf(self.pixbuf)
        else:
            scaled = self.pixbuf.scale_simple(dw, dh, GdkPixbuf.InterpType.BILINEAR)
            self._image.set_from_pixbuf(scaled)


class PavicMainWindow(Gtk.Window):
    """Janela principal do laboratório interativo de filtros CPU vs GPU."""

    def __init__(self) -> None:
        super().__init__(title="PAVIC LAB 2026 — Filtros de Imagem (CPU vs GPU CUDA)")
        self.set_default_size(1440, 880)
        self.set_border_width(0)

        self.engine = PavicEngine()
        self.hw = self.engine.get_hardware_info()
        if self.hw.cuda_available:
            self.engine.warmup_cuda()

        self.current_filter: FilterType = FilterType.SOBEL
        self.current_backend: BackendType = BackendType.CUDA if self.hw.cuda_available else BackendType.OPENMP
        self.current_threads: int = max(1, self.hw.cpu_threads)
        self.current_intensity: float = 1.0

        self.original_rgb: Optional[np.ndarray] = None
        self.filtered_rgb: Optional[np.ndarray] = None
        self.last_metrics: Optional[FilterMetrics] = None
        self.history_rows: List[dict] = []
        self._history_counter = 0

        # Estado da webcam
        self._cam: Optional[V4L2Camera] = None
        self._cam_stop = threading.Event()
        self._cam_thread: Optional[threading.Thread] = None
        self._frame_lock = threading.Lock()
        self._pending_frame_draw = False
        self._latest_cam_pair: Optional[tuple[np.ndarray, np.ndarray, FilterMetrics, bool]] = None
        self._syncing_controls = False

        self._apply_css()
        self._build_ui()
        self.connect("destroy", self._on_destroy)

        self._load_default_sample()

    def _apply_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(LAB_CSS)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def _build_ui(self) -> None:
        # HeaderBar
        hb = Gtk.HeaderBar()
        hb.set_show_close_button(True)
        hb.props.title = "PROJETO 01 — PAVIC LAB 2026"
        gpu_desc = f"{self.hw.gpu_name} ({self.hw.gpu_sm_count} SMs)" if self.hw.cuda_available else "GPU CUDA Indisponível"
        hb.props.subtitle = f"CPU: {self.hw.cpu_model} ({self.hw.cpu_threads}T)  |  GPU: {gpu_desc}"
        self.set_titlebar(hb)

        btn_open = Gtk.Button(label="Abrir Imagem")
        btn_open.connect("clicked", self._on_open_image)
        hb.pack_start(btn_open)

        self.sample_combo = Gtk.ComboBoxText()
        self.sample_combo.append("hd", "Amostra HD (1280×720)")
        self.sample_combo.append("fhd", "Amostra Full HD (1920×1080)")
        self.sample_combo.append("4k", "Amostra 4K (3840×2160)")
        self.sample_combo.set_active_id("hd")
        self.sample_combo.connect("changed", self._on_sample_changed)
        hb.pack_start(self.sample_combo)

        self.btn_webcam = Gtk.ToggleButton(label="Webcam Ao Vivo")
        self.btn_webcam.get_style_context().add_class("webcam-active")
        self.btn_webcam.connect("toggled", self._on_webcam_toggled)
        hb.pack_start(self.btn_webcam)

        self.btn_capture = Gtk.Button(label="Capturar Foto")
        self.btn_capture.set_sensitive(False)
        self.btn_capture.connect("clicked", self._on_capture_photo)
        hb.pack_start(self.btn_capture)

        self.chk_sim_cam = Gtk.CheckButton(label="Câmera Simulada")
        self.chk_sim_cam.set_active(False)
        hb.pack_start(self.chk_sim_cam)

        btn_save = Gtk.Button(label="Salvar Filtrada")
        btn_save.connect("clicked", self._on_save_image)
        hb.pack_end(btn_save)

        root_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root_hbox.get_style_context().add_class("main-bg")
        self.add(root_hbox)

        # Painel Esquerdo (Controles)
        sidebar_scroll = Gtk.ScrolledWindow()
        sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar_scroll.set_size_request(330, -1)
        sidebar_scroll.get_style_context().add_class("sidebar-panel")
        root_hbox.pack_start(sidebar_scroll, False, False, 0)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sidebar.set_border_width(12)
        sidebar_scroll.add(sidebar)

        # Seção 1: Escolha de Dispositivo (CPU vs GPU)
        dev_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        dev_card.get_style_context().add_class("section-card")
        lbl_dev = Gtk.Label(label="DISPOSITIVO DE PROCESSAMENTO", xalign=0)
        lbl_dev.get_style_context().add_class("section-title")
        dev_card.pack_start(lbl_dev, False, False, 0)

        dev_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.btn_dev_cpu = Gtk.ToggleButton(label="CPU")
        self.btn_dev_cpu.get_style_context().add_class("filter-btn")
        self.btn_dev_cpu.get_style_context().add_class("device-cpu")
        self.btn_dev_gpu = Gtk.ToggleButton(label="GPU (CUDA)")
        self.btn_dev_gpu.get_style_context().add_class("filter-btn")
        self.btn_dev_gpu.get_style_context().add_class("device-gpu")
        self.btn_dev_gpu.set_sensitive(self.hw.cuda_available)

        self.btn_dev_cpu.connect("toggled", self._on_device_toggle, "CPU")
        self.btn_dev_gpu.connect("toggled", self._on_device_toggle, "GPU")
        dev_box.pack_start(self.btn_dev_cpu, True, True, 0)
        dev_box.pack_start(self.btn_dev_gpu, True, True, 0)
        dev_card.pack_start(dev_box, False, False, 0)
        sidebar.pack_start(dev_card, False, False, 0)

        # Seção 2: Abordagem (Sequencial / OpenMP / std::thread / CUDA)
        back_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        back_card.get_style_context().add_class("section-card")
        lbl_back = Gtk.Label(label="ABORDAGEM DE EXECUÇÃO", xalign=0)
        lbl_back.get_style_context().add_class("section-title")
        back_card.pack_start(lbl_back, False, False, 0)

        self.backend_buttons: Dict[BackendType, Gtk.ToggleButton] = {}
        back_grid = Gtk.Grid(column_spacing=6, row_spacing=6)
        back_grid.set_column_homogeneous(True)
        for idx, btype in enumerate([BackendType.SEQUENTIAL, BackendType.OPENMP, BackendType.MULTITHREAD, BackendType.CUDA]):
            short_name = BACKEND_META[btype][0]
            btn = Gtk.ToggleButton(label=short_name)
            btn.get_style_context().add_class("filter-btn")
            if btype == BackendType.CUDA:
                btn.set_sensitive(self.hw.cuda_available)
            btn.connect("toggled", self._on_backend_selected, btype)
            self.backend_buttons[btype] = btn
            back_grid.attach(btn, idx % 2, idx // 2, 1, 1)
        back_card.pack_start(back_grid, False, False, 0)

        lbl_thr = Gtk.Label(label=f"Threads CPU (OpenMP / std::thread): {self.current_threads}", xalign=0)
        self.lbl_threads = lbl_thr
        back_card.pack_start(lbl_thr, False, False, 0)

        self.scale_threads = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, max(1, self.hw.cpu_threads), 1)
        self.scale_threads.set_value(self.current_threads)
        self.scale_threads.set_draw_value(False)
        self.scale_threads.connect("value-changed", self._on_threads_changed)
        back_card.pack_start(self.scale_threads, False, False, 0)
        sidebar.pack_start(back_card, False, False, 0)

        # Seção 3: Botões de Filtro
        filt_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        filt_card.get_style_context().add_class("section-card")
        lbl_filt = Gtk.Label(label="FILTROS DE IMAGEM", xalign=0)
        lbl_filt.get_style_context().add_class("section-title")
        filt_card.pack_start(lbl_filt, False, False, 0)

        self.filter_buttons: Dict[FilterType, Gtk.ToggleButton] = {}
        filt_grid = Gtk.Grid(column_spacing=6, row_spacing=6)
        filt_grid.set_column_homogeneous(True)

        all_filters = [FilterType.NONE] + ACTIVE_FILTERS
        for idx, ftype in enumerate(all_filters):
            short_name = FILTER_META[ftype][0]
            btn = Gtk.ToggleButton(label=short_name)
            btn.get_style_context().add_class("filter-btn")
            btn.set_tooltip_text(FILTER_META[ftype][3])
            btn.connect("toggled", self._on_filter_selected, ftype)
            self.filter_buttons[ftype] = btn
            if idx == 0:
                filt_grid.attach(btn, 0, 0, 2, 1)
            else:
                adj = idx - 1
                filt_grid.attach(btn, adj % 2, 1 + adj // 2, 1, 1)
        filt_card.pack_start(filt_grid, False, False, 0)

        self.lbl_intensity = Gtk.Label(label="Intensidade do Filtro: 100%", xalign=0)
        filt_card.pack_start(self.lbl_intensity, False, False, 0)
        self.scale_intensity = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.scale_intensity.set_value(100)
        self.scale_intensity.set_draw_value(False)
        self.scale_intensity.connect("value-changed", self._on_intensity_changed)
        filt_card.pack_start(self.scale_intensity, False, False, 0)

        self.lbl_filter_desc = Gtk.Label(label=FILTER_META[self.current_filter][3], xalign=0)
        self.lbl_filter_desc.set_line_wrap(True)
        self.lbl_filter_desc.set_max_width_chars(34)
        filt_card.pack_start(self.lbl_filter_desc, False, False, 0)
        sidebar.pack_start(filt_card, False, False, 0)

        # Seção 4: Benchmark
        bench_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        bench_card.get_style_context().add_class("section-card")
        lbl_bench = Gtk.Label(label="ANÁLISE COMPARATIVA", xalign=0)
        lbl_bench.get_style_context().add_class("section-title")
        bench_card.pack_start(lbl_bench, False, False, 0)

        self.btn_benchmark = Gtk.Button(label="Comparar 4 Abordagens")
        self.btn_benchmark.get_style_context().add_class("primary-action")
        self.btn_benchmark.connect("clicked", self._on_run_benchmark)
        bench_card.pack_start(self.btn_benchmark, False, False, 0)

        btn_export = Gtk.Button(label="Exportar Histórico CSV")
        btn_export.connect("clicked", self._on_export_csv)
        bench_card.pack_start(btn_export, False, False, 0)
        sidebar.pack_start(bench_card, False, False, 0)

        # Área Principal (Imagens + Painel Inferior)
        vpaned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        vpaned.set_wide_handle(True)
        root_hbox.pack_start(vpaned, True, True, 0)

        # Visualização Lado a Lado
        img_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        img_box.set_border_width(8)
        self.canvas_orig = ImageCanvas("IMAGEM ORIGINAL", (0.58, 0.76, 0.99))
        self.canvas_filt = ImageCanvas("IMAGEM FILTRADA", (0.46, 0.73, 0.0))
        img_box.pack_start(self.canvas_orig, True, True, 0)
        img_box.pack_start(self.canvas_filt, True, True, 0)
        vpaned.pack1(img_box, resize=True, shrink=False)

        # Painel Inferior (Abas de Métricas, Gráfico, Tabela, Webcam Monitor)
        bottom_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        bottom_box.set_border_width(8)
        bottom_box.set_size_request(-1, 250)

        # KPI Row
        kpi_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        kpi_row.set_homogeneous(True)
        self.kpi_labels: Dict[str, Gtk.Label] = {}
        kpi_specs = [
            ("total", "Tempo Total"),
            ("kernel", "Tempo Kernel"),
            ("pcie", "PCIe H2D / D2H"),
            ("mpix", "Throughput"),
            ("fps", "FPS Equivalente"),
            ("speedup", "Speedup vs Seq"),
        ]
        for key, title in kpi_specs:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.get_style_context().add_class("kpi-card")
            lt = Gtk.Label(label=title, xalign=0)
            lt.get_style_context().add_class("kpi-label")
            lv = Gtk.Label(label="—", xalign=0)
            lv.get_style_context().add_class("kpi-value")
            card.pack_start(lt, False, False, 0)
            card.pack_start(lv, False, False, 0)
            self.kpi_labels[key] = lv
            kpi_row.pack_start(card, True, True, 0)
        bottom_box.pack_start(kpi_row, False, False, 0)

        self.notebook = Gtk.Notebook()
        self.chart_widget = ComparisonChartWidget()
        self.notebook.append_page(self.chart_widget, Gtk.Label(label="Gráfico Comparativo"))

        self.history_store = Gtk.ListStore(int, str, str, str, str, int, str, str, str, str)
        self.history_tree = self._build_history_tree()
        hist_scroll = Gtk.ScrolledWindow()
        hist_scroll.add(self.history_tree)
        self.notebook.append_page(hist_scroll, Gtk.Label(label="Histórico & Métricas"))

        self.fps_widget = LiveFpsSparklineWidget()
        self.notebook.append_page(self.fps_widget, Gtk.Label(label="Monitor Webcam (FPS)"))

        bottom_box.pack_start(self.notebook, True, True, 0)
        vpaned.pack2(bottom_box, resize=False, shrink=False)
        vpaned.set_position(520)

        self._sync_ui_states()

    def _build_history_tree(self) -> Gtk.TreeView:
        tree = Gtk.TreeView(model=self.history_store)
        cols = [
            ("#", 0), ("Filtro", 1), ("Abordagem", 2), ("Disp.", 3),
            ("Resolução", 4), ("Threads", 5), ("Total (ms)", 6),
            ("Kernel (ms)", 7), ("PCIe (ms)", 8), ("Speedup", 9),
        ]
        for title, col_id in cols:
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title, renderer, text=col_id)
            column.set_resizable(True)
            tree.append_column(column)
        return tree

    def _sync_ui_states(self) -> None:
        self._syncing_controls = True
        try:
            is_gpu = self.current_backend == BackendType.CUDA
            self.btn_dev_cpu.set_active(not is_gpu)
            self.btn_dev_gpu.set_active(is_gpu)

            for btype, btn in self.backend_buttons.items():
                btn.set_active(btype == self.current_backend)

            for ftype, btn in self.filter_buttons.items():
                btn.set_active(ftype == self.current_filter)

            self.scale_threads.set_sensitive(self.current_backend in (BackendType.OPENMP, BackendType.MULTITHREAD))
            self.lbl_filter_desc.set_text(FILTER_META[self.current_filter][3])
        finally:
            self._syncing_controls = False

    def _load_default_sample(self) -> None:
        hd_path = PROJECT_ROOT / "assets" / "sample_hd_1280x720.png"
        if hd_path.exists():
            self.original_rgb = load_image_rgb(hd_path)
        else:
            self.original_rgb = self.engine.generate_synthetic_frame(1280, 720, 0.0)
        self._apply_current_filter()

    def _on_sample_changed(self, combo: Gtk.ComboBoxText) -> None:
        if self.btn_webcam.get_active():
            self.btn_webcam.set_active(False)
        sid = combo.get_active_id()
        mapping = {
            "hd": PROJECT_ROOT / "assets" / "sample_hd_1280x720.png",
            "fhd": PROJECT_ROOT / "assets" / "sample_fhd_1920x1080.png",
            "4k": PROJECT_ROOT / "assets" / "sample_4k_3840x2160.png",
        }
        path = mapping.get(sid)
        if path and path.exists():
            self.original_rgb = load_image_rgb(path)
            self._apply_current_filter()

    def _on_open_image(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileChooserDialog(
            title="Abrir Imagem",
            parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.set_name("Imagens (PNG, JPEG, BMP)")
        for pat in ("*.png", "*.jpg", "*.jpeg", "*.bmp"):
            flt.add_pattern(pat)
        dialog.add_filter(flt)

        resp = dialog.run()
        filename = dialog.get_filename()
        dialog.destroy()

        if resp == Gtk.ResponseType.OK and filename:
            if self.btn_webcam.get_active():
                self.btn_webcam.set_active(False)
            self.original_rgb = load_image_rgb(filename)
            self._apply_current_filter()

    def _on_save_image(self, _btn: Gtk.Button) -> None:
        if self.filtered_rgb is None:
            return
        dialog = Gtk.FileChooserDialog(
            title="Salvar Imagem Filtrada",
            parent=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        dialog.set_do_overwrite_confirmation(True)
        dialog.set_current_name(f"filtrada_{self.current_filter.name.lower()}.png")
        resp = dialog.run()
        filename = dialog.get_filename()
        dialog.destroy()

        if resp == Gtk.ResponseType.OK and filename:
            ext = Path(filename).suffix.lower()
            fmt = "jpeg" if ext in (".jpg", ".jpeg") else "png"
            save_image_rgb(self.filtered_rgb, filename, fmt=fmt)

    def _on_device_toggle(self, btn: Gtk.ToggleButton, dev: str) -> None:
        if self._syncing_controls:
            return
        if not btn.get_active():
            self._sync_ui_states()
            return
        if dev == "GPU" and self.hw.cuda_available:
            self.current_backend = BackendType.CUDA
        elif dev == "CPU" and self.current_backend == BackendType.CUDA:
            self.current_backend = BackendType.OPENMP
        self._sync_ui_states()
        if not self.btn_webcam.get_active():
            self._apply_current_filter()

    def _on_backend_selected(self, btn: Gtk.ToggleButton, btype: BackendType) -> None:
        if self._syncing_controls:
            return
        if not btn.get_active():
            self._sync_ui_states()
            return
        self.current_backend = btype
        self._sync_ui_states()
        if not self.btn_webcam.get_active():
            self._apply_current_filter()

    def _on_threads_changed(self, scale: Gtk.Scale) -> None:
        self.current_threads = int(scale.get_value())
        self.lbl_threads.set_text(f"Threads CPU (OpenMP / std::thread): {self.current_threads}")
        if not self.btn_webcam.get_active() and self.current_backend in (BackendType.OPENMP, BackendType.MULTITHREAD):
            self._apply_current_filter()

    def _on_filter_selected(self, btn: Gtk.ToggleButton, ftype: FilterType) -> None:
        if self._syncing_controls:
            return
        if not btn.get_active():
            self._sync_ui_states()
            return
        self.current_filter = ftype
        self._sync_ui_states()
        if not self.btn_webcam.get_active():
            self._apply_current_filter()

    def _on_intensity_changed(self, scale: Gtk.Scale) -> None:
        pct = int(scale.get_value())
        self.current_intensity = pct / 100.0
        self.lbl_intensity.set_text(f"Intensidade do Filtro: {pct}%")
        if not self.btn_webcam.get_active():
            self._apply_current_filter()

    def _apply_current_filter(self) -> None:
        if self.original_rgb is None:
            return
        out, m = self.engine.apply_filter(
            self.original_rgb,
            self.current_filter,
            self.current_backend,
            self.current_threads,
            self.current_intensity,
        )
        self.filtered_rgb = out
        self.last_metrics = m

        res_str = f"{m.width}×{m.height}"
        self.canvas_orig.set_image(self.original_rgb, f"{res_str} | RGB24")
        b_short = BACKEND_META[self.current_backend][0]
        f_short = FILTER_META[self.current_filter][0]
        self.canvas_filt.set_image(
            self.filtered_rgb,
            f"{f_short} | {b_short} | {m.total_ms:.2f} ms ({m.equivalent_fps:.1f} FPS)",
        )
        self._update_kpis(m, speedup=None)
        self._append_history(m, speedup=None)

    def _update_kpis(self, m: FilterMetrics, speedup: Optional[float]) -> None:
        self.kpi_labels["total"].set_text(f"{m.total_ms:.2f} ms")
        self.kpi_labels["kernel"].set_text(f"{m.kernel_ms:.2f} ms")
        if m.backend_type == BackendType.CUDA:
            self.kpi_labels["pcie"].set_text(f"{m.h2d_ms:.2f} / {m.d2h_ms:.2f} ms")
        else:
            self.kpi_labels["pcie"].set_text("0.00 ms (CPU RAM)")
        self.kpi_labels["mpix"].set_text(f"{m.megapixels_per_sec:.1f} MP/s")
        self.kpi_labels["fps"].set_text(f"{m.equivalent_fps:.1f} FPS")
        self.kpi_labels["speedup"].set_text(f"{speedup:.2f}×" if speedup is not None else "Use Comparar")

    def _append_history(self, m: FilterMetrics, speedup: Optional[float]) -> None:
        self._history_counter += 1
        pcie_sum = m.h2d_ms + m.d2h_ms
        row = {
            "id": self._history_counter,
            "filter": FILTER_META[m.filter_type][0],
            "backend": BACKEND_META[m.backend_type][0],
            "device": BACKEND_META[m.backend_type][2],
            "resolution": f"{m.width}×{m.height}",
            "threads": m.threads_used,
            "total_ms": m.total_ms,
            "kernel_ms": m.kernel_ms,
            "pcie_ms": pcie_sum,
            "speedup": speedup,
        }
        self.history_rows.append(row)
        self.history_store.prepend([
            row["id"], row["filter"], row["backend"], row["device"],
            row["resolution"], row["threads"],
            f"{m.total_ms:.3f}", f"{m.kernel_ms:.3f}", f"{pcie_sum:.3f}",
            f"{speedup:.2f}×" if speedup is not None else "-",
        ])

    def _on_run_benchmark(self, _btn: Gtk.Button) -> None:
        if self.original_rgb is None:
            return
        self.btn_benchmark.set_sensitive(False)
        self.btn_benchmark.set_label("Executando Benchmark...")
        src_snapshot = self.original_rgb.copy()
        ftype = self.current_filter
        threads = self.current_threads
        intensity = self.current_intensity

        def worker() -> None:
            results, _ = self.engine.run_comparison_benchmark(
                src_snapshot, ftype, num_threads=threads, intensity=intensity, warmup=1, repeats=3
            )
            GLib.idle_add(self._on_benchmark_done, results, ftype, src_snapshot.shape[1], src_snapshot.shape[0])

        threading.Thread(target=worker, daemon=True).start()

    def _on_benchmark_done(self, results: List[dict], ftype: FilterType, w: int, h: int) -> bool:
        self.btn_benchmark.set_sensitive(True)
        self.btn_benchmark.set_label("Comparar 4 Abordagens")

        res_str = f"{w}×{h}"
        self.chart_widget.set_results(results, FILTER_META[ftype][0], res_str)
        self.notebook.set_current_page(0)

        for item in results:
            m = FilterMetrics(
                total_ms=item["total_ms"],
                kernel_ms=item["kernel_ms"],
                h2d_ms=item["h2d_ms"],
                d2h_ms=item["d2h_ms"],
                threads_used=item["threads_used"],
                status_code=0,
                width=w,
                height=h,
                filter_type=ftype,
                backend_type=item["backend"],
            )
            self._append_history(m, speedup=item["speedup_total"])
            if item["backend"] == self.current_backend:
                self._update_kpis(m, speedup=item["speedup_total"])

        return False

    def _on_export_csv(self, _btn: Gtk.Button) -> None:
        if not self.history_rows:
            return
        dialog = Gtk.FileChooserDialog(
            title="Exportar Histórico CSV",
            parent=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        dialog.set_current_name("pavic_historico_filtros.csv")
        resp = dialog.run()
        filename = dialog.get_filename()
        dialog.destroy()
        if resp == Gtk.ResponseType.OK and filename:
            with open(filename, "w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(self.history_rows[0].keys()))
                writer.writeheader()
                writer.writerows(self.history_rows)

    def _on_webcam_toggled(self, btn: Gtk.ToggleButton) -> None:
        if btn.get_active():
            self._start_webcam()
        else:
            self._stop_webcam()

    def _start_webcam(self) -> None:
        self._stop_webcam()
        self.fps_widget.clear()
        self._cam = V4L2Camera(self.engine, "/dev/video0", 640, 480)
        opened_hw = self._cam.open(force_simulated=self.chk_sim_cam.get_active())
        self.btn_capture.set_sensitive(True)
        self.notebook.set_current_page(2)
        self._cam_stop.clear()
        self._cam_thread = threading.Thread(target=self._webcam_worker, args=(opened_hw,), daemon=True)
        self._cam_thread.start()

    def _stop_webcam(self) -> None:
        self._cam_stop.set()
        if self._cam_thread is not None and self._cam_thread.is_alive():
            self._cam_thread.join(timeout=1.5)
        self._cam_thread = None
        if self._cam is not None:
            self._cam.close()
            self._cam = None
        self.btn_capture.set_sensitive(False)

    def _webcam_worker(self, opened_hw: bool) -> None:
        assert self._cam is not None
        is_sim = not opened_hw
        while not self._cam_stop.is_set():
            try:
                frame = self._cam.read_frame(timeout_ms=600)
            except Exception:
                # Fallback automático se o dispositivo V4L2 falhar durante stream
                self._cam.open(force_simulated=True)
                is_sim = True
                frame = self._cam.read_frame(timeout_ms=600)

            ftype = self.current_filter
            btype = self.current_backend
            threads = self.current_threads
            intensity = self.current_intensity

            filt, m = self.engine.apply_filter(frame, ftype, btype, threads, intensity)
            with self._frame_lock:
                self._latest_cam_pair = (frame, filt, m, is_sim)
                if not self._pending_frame_draw:
                    self._pending_frame_draw = True
                    GLib.idle_add(self._on_webcam_frame_ready)

            if is_sim:
                time.sleep(0.015)

    def _on_webcam_frame_ready(self) -> bool:
        with self._frame_lock:
            self._pending_frame_draw = False
            pair = self._latest_cam_pair
        if pair is None or not self.btn_webcam.get_active():
            return False

        orig, filt, m, is_sim = pair
        self.original_rgb = orig
        self.filtered_rgb = filt
        self.last_metrics = m

        src_tag = "Simulada" if is_sim else "V4L2 /dev/video0"
        res_str = f"{m.width}×{m.height}"
        b_short = BACKEND_META[m.backend_type][0]
        f_short = FILTER_META[m.filter_type][0]

        self.canvas_orig.set_image(orig, f"{src_tag} | {res_str}")
        self.canvas_filt.set_image(filt, f"{f_short} | {b_short} | {m.total_ms:.2f} ms ({m.equivalent_fps:.1f} FPS)")
        self._update_kpis(m, speedup=None)
        self.fps_widget.push_sample(m.total_ms, b_short)
        return False

    def _on_capture_photo(self, _btn: Gtk.Button) -> None:
        if self.btn_webcam.get_active():
            self.btn_webcam.set_active(False)
        self._apply_current_filter()

    def _on_destroy(self, _widget: Gtk.Widget) -> None:
        self._stop_webcam()
        self.engine.cleanup()
        Gtk.main_quit()


def main() -> None:
    win = PavicMainWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
