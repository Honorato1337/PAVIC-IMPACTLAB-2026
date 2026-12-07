"""Suite de testes unitários e de equivalência numérica da engine nativa."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.engine_bridge import (  # noqa: E402
    ACTIVE_FILTERS,
    BackendType,
    FilterType,
    PavicEngine,
    V4L2Camera,
)


@pytest.fixture(scope="module")
def engine() -> PavicEngine:
    eng = PavicEngine()
    hw = eng.get_hardware_info()
    if hw.cuda_available:
        assert eng.warmup_cuda()
    yield eng
    eng.cleanup()


@pytest.fixture(scope="module")
def test_image() -> np.ndarray:
    # Dimensões não-múltiplas de 16 para validar bordas e tiles shared memory CUDA
    rng = np.random.default_rng(seed=42)
    h, w = 217, 333
    yy, xx = np.mgrid[0:h, 0:w]
    base = np.stack([
        (xx * 255 // w),
        (yy * 255 // h),
        (((xx + yy) * 127) // (w + h)),
    ], axis=2).astype(np.int16)
    # Adiciona bordas nítidas e texturas
    base[40:120, 60:180] = [240, 210, 45]
    base[70:160, 140:260] = [25, 190, 230]
    noise = rng.integers(-15, 16, size=(h, w, 3), dtype=np.int16)
    return np.ascontiguousarray(np.clip(base + noise, 0, 255).astype(np.uint8))


def test_hardware_detection(engine: PavicEngine) -> None:
    hw = engine.get_hardware_info()
    assert len(hw.cpu_model) > 0
    assert hw.cpu_threads >= 1
    assert hw.omp_max_threads >= 1
    assert hw.cuda_available is True
    assert hw.gpu_sm_count > 0
    assert hw.gpu_vram_mb > 0


@pytest.mark.parametrize("filter_type", ACTIVE_FILTERS)
def test_all_filters_backend_equivalence(engine: PavicEngine, test_image: np.ndarray, filter_type: FilterType) -> None:
    out_seq, m_seq = engine.apply_filter(test_image, filter_type, BackendType.SEQUENTIAL, num_threads=1, intensity=1.0)
    assert m_seq.status_code == 0
    assert m_seq.threads_used == 1
    assert m_seq.total_ms > 0.0

    for backend in (BackendType.OPENMP, BackendType.MULTITHREAD, BackendType.CUDA):
        out_b, m_b = engine.apply_filter(test_image, filter_type, backend, num_threads=8, intensity=1.0)
        assert m_b.status_code == 0
        assert m_b.total_ms > 0.0
        assert m_b.kernel_ms > 0.0
        if backend == BackendType.CUDA:
            assert m_b.kernel_ms <= m_b.total_ms + 0.5
        max_diff = int(np.max(np.abs(out_seq.astype(np.int16) - out_b.astype(np.int16))))
        assert max_diff <= 1, f"Divergência em {filter_type.name} / {backend.name}: max_diff={max_diff}"


def test_filter_none_and_intensity_blending(engine: PavicEngine, test_image: np.ndarray) -> None:
    out_none, _ = engine.apply_filter(test_image, FilterType.NONE, BackendType.CUDA)
    assert np.array_equal(out_none, test_image)

    out_zero, _ = engine.apply_filter(test_image, FilterType.INVERT, BackendType.OPENMP, intensity=0.0)
    assert np.array_equal(out_zero, test_image)

    out_half, _ = engine.apply_filter(test_image, FilterType.INVERT, BackendType.CUDA, intensity=0.5)
    expected = np.clip(np.round(test_image.astype(np.float32) * 0.5 + (255 - test_image).astype(np.float32) * 0.5), 0, 255).astype(np.uint8)
    assert int(np.max(np.abs(out_half.astype(np.int16) - expected.astype(np.int16)))) <= 1


def test_synthetic_and_v4l2_camera(engine: PavicEngine) -> None:
    frame0 = engine.generate_synthetic_frame(640, 480, 0.0)
    frame1 = engine.generate_synthetic_frame(640, 480, 1.0)
    assert frame0.shape == (480, 640, 3)
    assert frame0.dtype == np.uint8
    assert not np.array_equal(frame0, frame1)

    cam_sim = V4L2Camera(engine, width=320, height=240)
    opened_real = cam_sim.open(force_simulated=True)
    assert opened_real is False
    assert cam_sim.is_simulated is True
    f = cam_sim.read_frame()
    assert f.shape == (240, 320, 3)
    cam_sim.close()

    # Tenta abrir /dev/video0 real se disponível e não ocupado; não falha se dispositivo estiver restrito
    if Path("/dev/video0").exists():
        cam_real = V4L2Camera(engine, "/dev/video0", width=640, height=480)
        if cam_real.open(force_simulated=False):
            try:
                real_frame = cam_real.read_frame(timeout_ms=1500)
                assert real_frame.ndim == 3 and real_frame.shape[2] == 3
                assert real_frame.dtype == np.uint8
            finally:
                cam_real.close()
