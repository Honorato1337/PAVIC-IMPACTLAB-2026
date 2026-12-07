"""Bridge ctypes para a engine nativa C++17 / OpenMP / std::thread / CUDA / V4L2."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
import time
from typing import Dict, List, Optional, Tuple

import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LIB_PATH = PROJECT_ROOT / "build" / "libpavic_engine.so"


class FilterType(IntEnum):
    NONE = 0
    GRAYSCALE = 1
    INVERT = 2
    SEPIA = 3
    SOBEL = 4
    SHARPEN = 5
    EMBOSS = 6
    GAUSSIAN_BLUR = 7
    BILATERAL = 8


class BackendType(IntEnum):
    SEQUENTIAL = 0
    OPENMP = 1
    MULTITHREAD = 2
    CUDA = 3


FILTER_META: Dict[FilterType, Tuple[str, str, str, str]] = {
    FilterType.NONE: ("Original", "Original (Sem Filtro)", "Cópia", "Exibe a imagem original sem alterações."),
    FilterType.GRAYSCALE: ("Escala de Cinza", "Escala de Cinza (Rec. 709)", "Ponto (1×1)", "Luminância perceptual Y = 0.2126R + 0.7152G + 0.0722B."),
    FilterType.INVERT: ("Negativo", "Negativo (Inversão RGB)", "Ponto (1×1)", "Inversão cromática direta (255 - canal)."),
    FilterType.SEPIA: ("Sépia", "Tom Sépia Clássico", "Ponto (1×1)", "Transformação matricial 3×3 para tonalidade fotográfica sépia."),
    FilterType.SOBEL: ("Sobel 3×3", "Detecção de Bordas Sobel", "Estêncil 3×3", "Magnitude do gradiente √(Gx² + Gy²) sobre luminância."),
    FilterType.SHARPEN: ("Nitidez", "Realce de Nitidez (Sharpen)", "Estêncil 3×3", "Kernel laplaciano 3×3 [[0,-1,0],[-1,5,-1],[0,-1,0]]."),
    FilterType.EMBOSS: ("Relevo", "Alto-Relevo (Emboss 3×3)", "Estêncil 3×3", "Gradiente direcional 3×3 somado ao offset 128."),
    FilterType.GAUSSIAN_BLUR: ("Gaussian 9×9", "Desfoque Gaussiano 9×9", "Convolução 9×9", "81 taps/pixel com σ = 2.5 e shared memory em blocos CUDA."),
    FilterType.BILATERAL: ("Bilateral 9×9", "Filtro Bilateral 9×9", "Não-Linear 9×9", "Suavização que preserva bordas combinando peso espacial e de cor."),
}

ACTIVE_FILTERS: List[FilterType] = [
    FilterType.GRAYSCALE,
    FilterType.INVERT,
    FilterType.SEPIA,
    FilterType.SOBEL,
    FilterType.SHARPEN,
    FilterType.EMBOSS,
    FilterType.GAUSSIAN_BLUR,
    FilterType.BILATERAL,
]

BACKEND_META: Dict[BackendType, Tuple[str, str, str, str]] = {
    BackendType.SEQUENTIAL: ("Sequencial", "CPU Sequencial (1 Thread)", "CPU", "#94A3B8"),
    BackendType.OPENMP: ("OpenMP", "CPU Paralelo (OpenMP)", "CPU", "#38BDF8"),
    BackendType.MULTITHREAD: ("Multithread", "CPU Multithread (std::thread Pool)", "CPU", "#A855F7"),
    BackendType.CUDA: ("CUDA GPU", "GPU Paralelo (NVIDIA CUDA)", "GPU", "#76B900"),
}


class ExecutionMetricsC(ctypes.Structure):
    _fields_ = [
        ("total_ms", ctypes.c_double),
        ("kernel_ms", ctypes.c_double),
        ("h2d_ms", ctypes.c_double),
        ("d2h_ms", ctypes.c_double),
        ("threads_used", ctypes.c_int),
        ("status_code", ctypes.c_int),
    ]


class HardwareInfoC(ctypes.Structure):
    _fields_ = [
        ("cpu_model", ctypes.c_char * 128),
        ("cpu_threads", ctypes.c_int),
        ("omp_max_threads", ctypes.c_int),
        ("cuda_available", ctypes.c_int),
        ("gpu_name", ctypes.c_char * 128),
        ("gpu_cc_major", ctypes.c_int),
        ("gpu_cc_minor", ctypes.c_int),
        ("gpu_sm_count", ctypes.c_int),
        ("gpu_vram_mb", ctypes.c_double),
    ]


@dataclass
class HardwareInfo:
    cpu_model: str
    cpu_threads: int
    omp_max_threads: int
    cuda_available: bool
    gpu_name: str
    gpu_cc_major: int
    gpu_cc_minor: int
    gpu_sm_count: int
    gpu_vram_mb: float


@dataclass
class FilterMetrics:
    total_ms: float
    kernel_ms: float
    h2d_ms: float
    d2h_ms: float
    threads_used: int
    status_code: int
    width: int
    height: int
    filter_type: FilterType
    backend_type: BackendType

    @property
    def megapixels_per_sec(self) -> float:
        if self.total_ms <= 0.0:
            return 0.0
        mpix = (self.width * self.height) / 1e6
        return mpix / (self.total_ms / 1000.0)

    @property
    def equivalent_fps(self) -> float:
        if self.total_ms <= 0.0:
            return 0.0
        return 1000.0 / self.total_ms


class PavicEngine:
    """Wrapper seguro em Python sobre libpavic_engine.so."""

    def __init__(self, lib_path: Optional[Path] = None) -> None:
        path = Path(lib_path) if lib_path else DEFAULT_LIB_PATH
        if not path.exists():
            raise FileNotFoundError(f"Biblioteca nativa não encontrada: {path}. Execute 'make'.")

        self._lib = ctypes.CDLL(str(path))
        self._bind_symbols()

    def _bind_symbols(self) -> None:
        u8_ptr = ctypes.POINTER(ctypes.c_uint8)
        int_ptr = ctypes.POINTER(ctypes.c_int)

        self._lib.pavic_get_hardware_info.argtypes = [ctypes.POINTER(HardwareInfoC)]
        self._lib.pavic_get_hardware_info.restype = None

        self._lib.pavic_cuda_warmup.argtypes = []
        self._lib.pavic_cuda_warmup.restype = ctypes.c_int

        self._lib.pavic_apply_filter.argtypes = [
            u8_ptr, u8_ptr, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float,
            ctypes.POINTER(ExecutionMetricsC),
        ]
        self._lib.pavic_apply_filter.restype = ctypes.c_int

        self._lib.pavic_cuda_cleanup.argtypes = []
        self._lib.pavic_cuda_cleanup.restype = None

        self._lib.pavic_cam_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        self._lib.pavic_cam_open.restype = ctypes.c_int

        self._lib.pavic_cam_get_size.argtypes = [ctypes.c_int, int_ptr, int_ptr]
        self._lib.pavic_cam_get_size.restype = ctypes.c_int

        self._lib.pavic_cam_read_rgb.argtypes = [
            ctypes.c_int, u8_ptr, int_ptr, int_ptr, ctypes.c_int
        ]
        self._lib.pavic_cam_read_rgb.restype = ctypes.c_int

        self._lib.pavic_cam_close.argtypes = [ctypes.c_int]
        self._lib.pavic_cam_close.restype = None

        self._lib.pavic_cam_synthetic_frame.argtypes = [
            u8_ptr, ctypes.c_int, ctypes.c_int, ctypes.c_double
        ]
        self._lib.pavic_cam_synthetic_frame.restype = None

    def get_hardware_info(self) -> HardwareInfo:
        c_info = HardwareInfoC()
        self._lib.pavic_get_hardware_info(ctypes.byref(c_info))
        return HardwareInfo(
            cpu_model=c_info.cpu_model.decode("utf-8", errors="replace").strip(),
            cpu_threads=int(c_info.cpu_threads),
            omp_max_threads=int(c_info.omp_max_threads),
            cuda_available=bool(c_info.cuda_available),
            gpu_name=c_info.gpu_name.decode("utf-8", errors="replace").strip(),
            gpu_cc_major=int(c_info.gpu_cc_major),
            gpu_cc_minor=int(c_info.gpu_cc_minor),
            gpu_sm_count=int(c_info.gpu_sm_count),
            gpu_vram_mb=float(c_info.gpu_vram_mb),
        )

    def warmup_cuda(self) -> bool:
        return self._lib.pavic_cuda_warmup() == 0

    def cleanup(self) -> None:
        self._lib.pavic_cuda_cleanup()

    def apply_filter(
        self,
        src_rgb: np.ndarray,
        filter_type: FilterType | int,
        backend_type: BackendType | int,
        num_threads: int = 0,
        intensity: float = 1.0,
        dst_buffer: Optional[np.ndarray] = None,
    ) -> Tuple[np.ndarray, FilterMetrics]:
        if src_rgb.ndim != 3 or src_rgb.shape[2] != 3:
            raise ValueError(f"Esperada imagem (H, W, 3) RGB, recebido shape={src_rgb.shape}")

        src_c = np.ascontiguousarray(src_rgb, dtype=np.uint8)
        height, width, _ = src_c.shape

        if dst_buffer is not None and dst_buffer.shape == src_c.shape and dst_buffer.dtype == np.uint8 and dst_buffer.flags["C_CONTIGUOUS"]:
            dst_c = dst_buffer
        else:
            dst_c = np.empty_like(src_c)

        c_metrics = ExecutionMetricsC()
        rc = self._lib.pavic_apply_filter(
            src_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            dst_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ctypes.c_int(width),
            ctypes.c_int(height),
            ctypes.c_int(int(filter_type)),
            ctypes.c_int(int(backend_type)),
            ctypes.c_int(int(num_threads)),
            ctypes.c_float(float(intensity)),
            ctypes.byref(c_metrics),
        )
        if rc != 0 or c_metrics.status_code != 0:
            raise RuntimeError(f"Falha ao executar filtro (rc={rc}, status={c_metrics.status_code})")

        metrics = FilterMetrics(
            total_ms=float(c_metrics.total_ms),
            kernel_ms=float(c_metrics.kernel_ms),
            h2d_ms=float(c_metrics.h2d_ms),
            d2h_ms=float(c_metrics.d2h_ms),
            threads_used=int(c_metrics.threads_used),
            status_code=int(c_metrics.status_code),
            width=width,
            height=height,
            filter_type=FilterType(int(filter_type)),
            backend_type=BackendType(int(backend_type)),
        )
        return dst_c, metrics

    def run_comparison_benchmark(
        self,
        src_rgb: np.ndarray,
        filter_type: FilterType | int,
        num_threads: int = 0,
        intensity: float = 1.0,
        warmup: int = 1,
        repeats: int = 3,
    ) -> Tuple[List[dict], np.ndarray]:
        """Executa comparativo entre as 4 abordagens mantendo a imagem final gerada."""
        hw = self.get_hardware_info()
        backends = [
            BackendType.SEQUENTIAL,
            BackendType.OPENMP,
            BackendType.MULTITHREAD,
        ]
        if hw.cuda_available:
            backends.append(BackendType.CUDA)
            self.warmup_cuda()

        results: List[dict] = []
        last_img = src_rgb
        seq_ms = None

        for b in backends:
            for _ in range(warmup):
                last_img, _ = self.apply_filter(src_rgb, filter_type, b, num_threads, intensity)

            totals, kernels, h2ds, d2hs = [], [], [], []
            threads_used = 1
            for _ in range(repeats):
                last_img, m = self.apply_filter(src_rgb, filter_type, b, num_threads, intensity)
                totals.append(m.total_ms)
                kernels.append(m.kernel_ms)
                h2ds.append(m.h2d_ms)
                d2hs.append(m.d2h_ms)
                threads_used = m.threads_used

            avg_total = float(np.mean(totals))
            avg_kernel = float(np.mean(kernels))
            avg_h2d = float(np.mean(h2ds))
            avg_d2h = float(np.mean(d2hs))
            if b == BackendType.SEQUENTIAL:
                seq_ms = avg_total

            speedup_total = (seq_ms / avg_total) if (seq_ms and avg_total > 0) else 1.0
            speedup_kernel = (seq_ms / avg_kernel) if (seq_ms and avg_kernel > 0) else 1.0
            mpix = (src_rgb.shape[0] * src_rgb.shape[1]) / 1e6

            results.append({
                "backend": b,
                "label": BACKEND_META[b][0],
                "full_name": BACKEND_META[b][1],
                "device": BACKEND_META[b][2],
                "color": BACKEND_META[b][3],
                "total_ms": avg_total,
                "std_ms": float(np.std(totals)),
                "kernel_ms": avg_kernel,
                "h2d_ms": avg_h2d,
                "d2h_ms": avg_d2h,
                "threads_used": threads_used,
                "speedup_total": speedup_total,
                "speedup_kernel": speedup_kernel,
                "mpix_per_sec": mpix / (avg_total / 1000.0) if avg_total > 0 else 0.0,
                "fps": 1000.0 / avg_total if avg_total > 0 else 0.0,
            })

        return results, last_img

    def generate_synthetic_frame(self, width: int, height: int, time_sec: float, dst: Optional[np.ndarray] = None) -> np.ndarray:
        if dst is None or dst.shape != (height, width, 3) or dst.dtype != np.uint8 or not dst.flags["C_CONTIGUOUS"]:
            out = np.empty((height, width, 3), dtype=np.uint8)
        else:
            out = dst
        self._lib.pavic_cam_synthetic_frame(
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ctypes.c_int(width),
            ctypes.c_int(height),
            ctypes.c_double(time_sec),
        )
        return out


class V4L2Camera:
    """Captura de webcam V4L2 nativa com fallback opcional para câmera simulada."""

    def __init__(self, engine: PavicEngine, device_path: str = "/dev/video0", width: int = 640, height: int = 480) -> None:
        self._engine = engine
        self.device_path = device_path
        self.req_width = width
        self.req_height = height
        self.width = width
        self.height = height
        self._handle: int = -1
        self.is_simulated: bool = False
        self._t0 = time.monotonic()
        self._buf: Optional[np.ndarray] = None

    def open(self, force_simulated: bool = False) -> bool:
        self.close()
        self._t0 = time.monotonic()
        if not force_simulated:
            h = self._engine._lib.pavic_cam_open(
                self.device_path.encode("utf-8"),
                ctypes.c_int(self.req_width),
                ctypes.c_int(self.req_height),
            )
            if h >= 0:
                w_c = ctypes.c_int(0)
                h_c = ctypes.c_int(0)
                if self._engine._lib.pavic_cam_get_size(h, ctypes.byref(w_c), ctypes.byref(h_c)) == 0:
                    self._handle = h
                    self.width = int(w_c.value)
                    self.height = int(h_c.value)
                    self.is_simulated = False
                    self._buf = np.empty((self.height, self.width, 3), dtype=np.uint8)
                    return True
                self._engine._lib.pavic_cam_close(h)

        # Fallback para modo simulado
        self.is_simulated = True
        self.width = self.req_width
        self.height = self.req_height
        self._buf = np.empty((self.height, self.width, 3), dtype=np.uint8)
        return False

    def read_frame(self, timeout_ms: int = 800) -> np.ndarray:
        if self._buf is None or self._buf.shape != (self.height, self.width, 3):
            self._buf = np.empty((self.height, self.width, 3), dtype=np.uint8)

        if self.is_simulated or self._handle < 0:
            elapsed = time.monotonic() - self._t0
            return self._engine.generate_synthetic_frame(self.width, self.height, elapsed, self._buf)

        w_c = ctypes.c_int(0)
        h_c = ctypes.c_int(0)
        rc = self._engine._lib.pavic_cam_read_rgb(
            ctypes.c_int(self._handle),
            self._buf.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ctypes.byref(w_c),
            ctypes.byref(h_c),
            ctypes.c_int(timeout_ms),
        )
        if rc != 0:
            raise RuntimeError(f"Erro na leitura V4L2 (rc={rc})")
        return self._buf.copy()

    def close(self) -> None:
        if self._handle >= 0:
            self._engine._lib.pavic_cam_close(ctypes.c_int(self._handle))
            self._handle = -1


def pixbuf_to_rgb(pixbuf: GdkPixbuf.Pixbuf) -> np.ndarray:
    """Converte GdkPixbuf.Pixbuf (RGB ou RGBA, respeitando rowstride) em ndarray RGB (H, W, 3)."""
    w = pixbuf.get_width()
    h = pixbuf.get_height()
    n_ch = pixbuf.get_n_channels()
    stride = pixbuf.get_rowstride()
    raw = pixbuf.get_pixels()

    flat = np.frombuffer(raw, dtype=np.uint8)
    needed = (h - 1) * stride + w * n_ch if h > 0 else 0
    if len(flat) < needed:
        raise ValueError(f"Buffer Pixbuf insuficiente: {len(flat)} < {needed}")

    view = np.lib.stride_tricks.as_strided(
        flat, shape=(h, w, n_ch), strides=(stride, n_ch, 1), writeable=False
    )
    if n_ch == 3:
        return np.ascontiguousarray(view, dtype=np.uint8)
    if n_ch == 4:
        return np.ascontiguousarray(view[:, :, :3], dtype=np.uint8)
    if n_ch == 1:
        return np.ascontiguousarray(np.repeat(view, 3, axis=2), dtype=np.uint8)
    raise ValueError(f"Número de canais não suportado no Pixbuf: {n_ch}")


def cairo_surface_to_rgb(surface: "cairo.ImageSurface") -> np.ndarray:
    """Converte cairo.ImageSurface (ARGB32 little-endian) em ndarray RGB (H, W, 3)."""
    surface.flush()
    w = surface.get_width()
    h = surface.get_height()
    stride = surface.get_stride()
    raw = np.frombuffer(surface.get_data(), dtype=np.uint8)
    view = np.lib.stride_tricks.as_strided(
        raw, shape=(h, w, 4), strides=(stride, 4, 1), writeable=False
    )
    return np.ascontiguousarray(view[:, :, [2, 1, 0]], dtype=np.uint8)


def rgb_to_pixbuf(rgb: np.ndarray) -> GdkPixbuf.Pixbuf:
    """Converte ndarray uint8 (H, W, 3) para GdkPixbuf.Pixbuf gerenciado por GLib.Bytes."""
    arr = np.ascontiguousarray(rgb, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 3:
        raise ValueError(f"Shape inválido para rgb_to_pixbuf: {arr.shape}")
    h, w, _ = arr.shape
    gbytes = GLib.Bytes.new(arr.tobytes())
    return GdkPixbuf.Pixbuf.new_from_bytes(
        gbytes, GdkPixbuf.Colorspace.RGB, False, 8, w, h, w * 3
    )


def load_image_rgb(path: str | Path) -> np.ndarray:
    """Carrega imagem de arquivo (PNG/JPG/BMP) em ndarray uint8 (H, W, 3)."""
    pb = GdkPixbuf.Pixbuf.new_from_file(str(path))
    return pixbuf_to_rgb(pb)


def save_image_rgb(rgb: np.ndarray, path: str | Path, fmt: str = "png") -> None:
    """Salva ndarray uint8 (H, W, 3) para arquivo de imagem via GdkPixbuf."""
    pb = rgb_to_pixbuf(rgb)
    pb.savev(str(path), fmt, [], [])
