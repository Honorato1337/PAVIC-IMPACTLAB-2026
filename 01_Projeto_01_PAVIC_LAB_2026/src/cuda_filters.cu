#include "engine.h"
#include "filter_math.h"

#include <chrono>
#include <cstdio>
#include <cstring>
#include <cuda_runtime.h>
#include <mutex>

namespace {

__constant__ float d_gauss9x9[pavic::GAUSS_KERNEL_SIZE];
__constant__ float d_bilat_spatial9x9[pavic::BILAT_KERNEL_SIZE];

constexpr int BLOCK_W = 16;
constexpr int BLOCK_H = 16;

constexpr int TILE3_W = BLOCK_W + 2;
constexpr int TILE3_H = BLOCK_H + 2;

constexpr int TILE9_W = BLOCK_W + 2 * pavic::GAUSS_RADIUS;  // 24
constexpr int TILE9_H = BLOCK_H + 2 * pavic::GAUSS_RADIUS;  // 24

__global__ void kernel_point(
    const uint8_t* __restrict__ src,
    uint8_t* __restrict__ dst,
    int width,
    int height,
    int filter_type,
    float intensity
) {
    const int x = blockIdx.x * blockDim.x + threadIdx.x;
    const int y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= width || y >= height) return;

    const int idx = (y * width + x) * 3;
    const uint8_t r = src[idx];
    const uint8_t g = src[idx + 1];
    const uint8_t b = src[idx + 2];

    uint8_t out_r, out_g, out_b;
    pavic::eval_point_filter(r, g, b, filter_type, intensity, out_r, out_g, out_b);

    dst[idx]     = out_r;
    dst[idx + 1] = out_g;
    dst[idx + 2] = out_b;
}

__global__ void kernel_stencil_3x3(
    const uint8_t* __restrict__ src,
    uint8_t* __restrict__ dst,
    int width,
    int height,
    int filter_type,
    float intensity
) {
    __shared__ uint8_t tile[TILE3_H][TILE3_W][3];

    const int tid = threadIdx.y * blockDim.x + threadIdx.x;
    const int block_threads = blockDim.x * blockDim.y;
    const int origin_x = static_cast<int>(blockIdx.x) * BLOCK_W - 1;
    const int origin_y = static_cast<int>(blockIdx.y) * BLOCK_H - 1;

    constexpr int total_tile = TILE3_W * TILE3_H;
    for (int i = tid; i < total_tile; i += block_threads) {
        const int ty = i / TILE3_W;
        const int tx = i % TILE3_W;
        const int gx = pavic::clamp_i(origin_x + tx, 0, width - 1);
        const int gy = pavic::clamp_i(origin_y + ty, 0, height - 1);
        const int gidx = (gy * width + gx) * 3;
        tile[ty][tx][0] = src[gidx];
        tile[ty][tx][1] = src[gidx + 1];
        tile[ty][tx][2] = src[gidx + 2];
    }

    __syncthreads();

    const int x = static_cast<int>(blockIdx.x) * BLOCK_W + threadIdx.x;
    const int y = static_cast<int>(blockIdx.y) * BLOCK_H + threadIdx.y;
    if (x >= width || y >= height) return;

    const int tx = threadIdx.x + 1;
    const int ty = threadIdx.y + 1;

    uint8_t p[9][3];
    int k = 0;
    for (int dy = -1; dy <= 1; ++dy) {
        for (int dx = -1; dx <= 1; ++dx) {
            p[k][0] = tile[ty + dy][tx + dx][0];
            p[k][1] = tile[ty + dy][tx + dx][1];
            p[k][2] = tile[ty + dy][tx + dx][2];
            ++k;
        }
    }

    uint8_t out_r, out_g, out_b;
    pavic::eval_stencil_3x3(p, filter_type, intensity, out_r, out_g, out_b);

    const int dst_idx = (y * width + x) * 3;
    dst[dst_idx]     = out_r;
    dst[dst_idx + 1] = out_g;
    dst[dst_idx + 2] = out_b;
}

__device__ __forceinline__ void load_tile_9x9(
    const uint8_t* __restrict__ src,
    int width,
    int height,
    uint8_t tile[TILE9_H][TILE9_W][3]
) {
    const int tid = threadIdx.y * blockDim.x + threadIdx.x;
    const int block_threads = blockDim.x * blockDim.y;
    const int origin_x = static_cast<int>(blockIdx.x) * BLOCK_W - pavic::GAUSS_RADIUS;
    const int origin_y = static_cast<int>(blockIdx.y) * BLOCK_H - pavic::GAUSS_RADIUS;

    constexpr int total_tile = TILE9_W * TILE9_H;  // 576 pixels for 256 threads
    for (int i = tid; i < total_tile; i += block_threads) {
        const int ty = i / TILE9_W;
        const int tx = i % TILE9_W;
        const int gx = pavic::clamp_i(origin_x + tx, 0, width - 1);
        const int gy = pavic::clamp_i(origin_y + ty, 0, height - 1);
        const int gidx = (gy * width + gx) * 3;
        tile[ty][tx][0] = src[gidx];
        tile[ty][tx][1] = src[gidx + 1];
        tile[ty][tx][2] = src[gidx + 2];
    }
}

__global__ void kernel_gaussian_9x9(
    const uint8_t* __restrict__ src,
    uint8_t* __restrict__ dst,
    int width,
    int height,
    float intensity
) {
    __shared__ uint8_t tile[TILE9_H][TILE9_W][3];
    load_tile_9x9(src, width, height, tile);
    __syncthreads();

    const int x = static_cast<int>(blockIdx.x) * BLOCK_W + threadIdx.x;
    const int y = static_cast<int>(blockIdx.y) * BLOCK_H + threadIdx.y;
    if (x >= width || y >= height) return;

    const int cx = threadIdx.x + pavic::GAUSS_RADIUS;
    const int cy = threadIdx.y + pavic::GAUSS_RADIUS;

    float sr = 0.0f, sg = 0.0f, sb = 0.0f;
    int k = 0;
    #pragma unroll
    for (int dy = -pavic::GAUSS_RADIUS; dy <= pavic::GAUSS_RADIUS; ++dy) {
        #pragma unroll
        for (int dx = -pavic::GAUSS_RADIUS; dx <= pavic::GAUSS_RADIUS; ++dx) {
            const float w = d_gauss9x9[k++];
            sr += w * static_cast<float>(tile[cy + dy][cx + dx][0]);
            sg += w * static_cast<float>(tile[cy + dy][cx + dx][1]);
            sb += w * static_cast<float>(tile[cy + dy][cx + dx][2]);
        }
    }

    const uint8_t orig_r = tile[cy][cx][0];
    const uint8_t orig_g = tile[cy][cx][1];
    const uint8_t orig_b = tile[cy][cx][2];

    const int dst_idx = (y * width + x) * 3;
    dst[dst_idx]     = pavic::blend_u8(orig_r, pavic::clamp_u8(sr), intensity);
    dst[dst_idx + 1] = pavic::blend_u8(orig_g, pavic::clamp_u8(sg), intensity);
    dst[dst_idx + 2] = pavic::blend_u8(orig_b, pavic::clamp_u8(sb), intensity);
}

__global__ void kernel_bilateral_9x9(
    const uint8_t* __restrict__ src,
    uint8_t* __restrict__ dst,
    int width,
    int height,
    float intensity
) {
    __shared__ uint8_t tile[TILE9_H][TILE9_W][3];
    load_tile_9x9(src, width, height, tile);
    __syncthreads();

    const int x = static_cast<int>(blockIdx.x) * BLOCK_W + threadIdx.x;
    const int y = static_cast<int>(blockIdx.y) * BLOCK_H + threadIdx.y;
    if (x >= width || y >= height) return;

    const int cx = threadIdx.x + pavic::BILAT_RADIUS;
    const int cy = threadIdx.y + pavic::BILAT_RADIUS;

    const uint8_t orig_r = tile[cy][cx][0];
    const uint8_t orig_g = tile[cy][cx][1];
    const uint8_t orig_b = tile[cy][cx][2];

    const float cr = static_cast<float>(orig_r);
    const float cg = static_cast<float>(orig_g);
    const float cb = static_cast<float>(orig_b);

    const float inv_two_sigma_r2 = 1.0f / (2.0f * pavic::BILAT_SIGMA_R * pavic::BILAT_SIGMA_R);

    float sum_r = 0.0f, sum_g = 0.0f, sum_b = 0.0f, sum_w = 0.0f;
    int k = 0;

    #pragma unroll
    for (int dy = -pavic::BILAT_RADIUS; dy <= pavic::BILAT_RADIUS; ++dy) {
        #pragma unroll
        for (int dx = -pavic::BILAT_RADIUS; dx <= pavic::BILAT_RADIUS; ++dx) {
            const float pr = static_cast<float>(tile[cy + dy][cx + dx][0]);
            const float pg = static_cast<float>(tile[cy + dy][cx + dx][1]);
            const float pb = static_cast<float>(tile[cy + dy][cx + dx][2]);

            const float dr = pr - cr;
            const float dg = pg - cg;
            const float db = pb - cb;
            const float diff2 = (dr * dr + dg * dg + db * db) * (1.0f / 3.0f);
            const float w = d_bilat_spatial9x9[k++] * expf(-diff2 * inv_two_sigma_r2);

            sum_r += w * pr;
            sum_g += w * pg;
            sum_b += w * pb;
            sum_w += w;
        }
    }

    const float inv_w = sum_w > 1e-6f ? (1.0f / sum_w) : 1.0f;
    const int dst_idx = (y * width + x) * 3;
    dst[dst_idx]     = pavic::blend_u8(orig_r, pavic::clamp_u8(sum_r * inv_w), intensity);
    dst[dst_idx + 1] = pavic::blend_u8(orig_g, pavic::clamp_u8(sum_g * inv_w), intensity);
    dst[dst_idx + 2] = pavic::blend_u8(orig_b, pavic::clamp_u8(sum_b * inv_w), intensity);
}

struct CudaWorkspace {
    std::mutex mtx;
    uint8_t* d_src = nullptr;
    uint8_t* d_dst = nullptr;
    size_t capacity_bytes = 0;
    bool constants_uploaded = false;
    bool events_ready = false;
    cudaEvent_t ev_start = nullptr;
    cudaEvent_t ev_h2d = nullptr;
    cudaEvent_t ev_kernel = nullptr;
    cudaEvent_t ev_d2h = nullptr;
};

CudaWorkspace& get_cuda_workspace() {
    static CudaWorkspace ws;
    return ws;
}

bool ensure_workspace_locked(CudaWorkspace& ws, size_t needed_bytes) {
    if (!ws.constants_uploaded) {
        float h_gauss[pavic::GAUSS_KERNEL_SIZE];
        float h_bilat[pavic::BILAT_KERNEL_SIZE];
        pavic::build_gaussian_9x9(h_gauss);
        pavic::build_bilateral_spatial_9x9(h_bilat);

        if (cudaMemcpyToSymbol(d_gauss9x9, h_gauss, sizeof(h_gauss)) != cudaSuccess) {
            return false;
        }
        if (cudaMemcpyToSymbol(d_bilat_spatial9x9, h_bilat, sizeof(h_bilat)) != cudaSuccess) {
            return false;
        }
        ws.constants_uploaded = true;
    }

    if (!ws.events_ready) {
        if (cudaEventCreate(&ws.ev_start) != cudaSuccess ||
            cudaEventCreate(&ws.ev_h2d) != cudaSuccess ||
            cudaEventCreate(&ws.ev_kernel) != cudaSuccess ||
            cudaEventCreate(&ws.ev_d2h) != cudaSuccess) {
            return false;
        }
        ws.events_ready = true;
    }

    if (needed_bytes > ws.capacity_bytes) {
        if (ws.d_src) { cudaFree(ws.d_src); ws.d_src = nullptr; }
        if (ws.d_dst) { cudaFree(ws.d_dst); ws.d_dst = nullptr; }
        ws.capacity_bytes = 0;

        if (cudaMalloc(&ws.d_src, needed_bytes) != cudaSuccess) {
            return false;
        }
        if (cudaMalloc(&ws.d_dst, needed_bytes) != cudaSuccess) {
            cudaFree(ws.d_src);
            ws.d_src = nullptr;
            return false;
        }
        ws.capacity_bytes = needed_bytes;
    }

    return true;
}

}  // namespace

extern "C" {

int pavic_cuda_query_device(
    char* gpu_name, int max_len,
    int* cc_major, int* cc_minor,
    int* sm_count, double* vram_mb
) {
    int dev_count = 0;
    if (cudaGetDeviceCount(&dev_count) != cudaSuccess || dev_count <= 0) {
        if (gpu_name && max_len > 0) std::snprintf(gpu_name, max_len, "CUDA Indisponivel");
        return 0;
    }
    cudaDeviceProp prop{};
    if (cudaGetDeviceProperties(&prop, 0) != cudaSuccess) {
        if (gpu_name && max_len > 0) std::snprintf(gpu_name, max_len, "CUDA Indisponivel");
        return 0;
    }
    if (gpu_name && max_len > 0) {
        std::snprintf(gpu_name, max_len, "%s", prop.name);
    }
    if (cc_major) *cc_major = prop.major;
    if (cc_minor) *cc_minor = prop.minor;
    if (sm_count) *sm_count = prop.multiProcessorCount;
    if (vram_mb) *vram_mb = static_cast<double>(prop.totalGlobalMem) / (1024.0 * 1024.0);
    return 1;
}

int pavic_cuda_warmup(void) {
    int dev_count = 0;
    if (cudaGetDeviceCount(&dev_count) != cudaSuccess || dev_count <= 0) {
        return -1;
    }
    if (cudaSetDevice(0) != cudaSuccess) {
        return -1;
    }
    if (cudaFree(nullptr) != cudaSuccess) {
        return -1;
    }

    CudaWorkspace& ws = get_cuda_workspace();
    std::lock_guard<std::mutex> lock(ws.mtx);
    constexpr size_t warmup_bytes = 3840ULL * 2160ULL * 3ULL;
    if (!ensure_workspace_locked(ws, warmup_bytes)) {
        return -2;
    }
    return 0;
}

void pavic_cuda_cleanup(void) {
    CudaWorkspace& ws = get_cuda_workspace();
    std::lock_guard<std::mutex> lock(ws.mtx);
    if (ws.d_src) { cudaFree(ws.d_src); ws.d_src = nullptr; }
    if (ws.d_dst) { cudaFree(ws.d_dst); ws.d_dst = nullptr; }
    ws.capacity_bytes = 0;
    if (ws.events_ready) {
        cudaEventDestroy(ws.ev_start);
        cudaEventDestroy(ws.ev_h2d);
        cudaEventDestroy(ws.ev_kernel);
        cudaEventDestroy(ws.ev_d2h);
        ws.events_ready = false;
    }
    ws.constants_uploaded = false;
}

int pavic_cuda_apply_filter(
    const uint8_t* src_rgb,
    uint8_t* dst_rgb,
    int width,
    int height,
    int filter_type,
    float intensity,
    ExecutionMetrics* out_metrics
) {
    ExecutionMetrics metrics{};
    metrics.status_code = 0;

    if (!src_rgb || !dst_rgb || width <= 0 || height <= 0) {
        metrics.status_code = -1;
        if (out_metrics) *out_metrics = metrics;
        return -1;
    }

    CudaWorkspace& ws = get_cuda_workspace();
    std::lock_guard<std::mutex> lock(ws.mtx);

    const size_t bytes = static_cast<size_t>(width) * static_cast<size_t>(height) * 3ULL;
    if (!ensure_workspace_locked(ws, bytes)) {
        metrics.status_code = -3;
        if (out_metrics) *out_metrics = metrics;
        return -3;
    }

    const dim3 block(BLOCK_W, BLOCK_H);
    const dim3 grid((width + BLOCK_W - 1) / BLOCK_W, (height + BLOCK_H - 1) / BLOCK_H);
    metrics.threads_used = static_cast<int>(grid.x) * static_cast<int>(grid.y) * BLOCK_W * BLOCK_H;

    const auto wall_t0 = std::chrono::steady_clock::now();

    if (cudaEventRecord(ws.ev_start, 0) != cudaSuccess) {
        metrics.status_code = -4;
        if (out_metrics) *out_metrics = metrics;
        return -4;
    }

    if (cudaMemcpy(ws.d_src, src_rgb, bytes, cudaMemcpyHostToDevice) != cudaSuccess) {
        metrics.status_code = -5;
        if (out_metrics) *out_metrics = metrics;
        return -5;
    }
    cudaEventRecord(ws.ev_h2d, 0);

    if (filter_type == FILTER_NONE || intensity <= 0.001f) {
        kernel_point<<<grid, block>>>(ws.d_src, ws.d_dst, width, height, FILTER_NONE, 0.0f);
    } else if (filter_type == FILTER_GRAYSCALE || filter_type == FILTER_INVERT || filter_type == FILTER_SEPIA) {
        kernel_point<<<grid, block>>>(ws.d_src, ws.d_dst, width, height, filter_type, intensity);
    } else if (filter_type == FILTER_SOBEL || filter_type == FILTER_SHARPEN || filter_type == FILTER_EMBOSS) {
        kernel_stencil_3x3<<<grid, block>>>(ws.d_src, ws.d_dst, width, height, filter_type, intensity);
    } else if (filter_type == FILTER_GAUSSIAN_BLUR) {
        kernel_gaussian_9x9<<<grid, block>>>(ws.d_src, ws.d_dst, width, height, intensity);
    } else if (filter_type == FILTER_BILATERAL) {
        kernel_bilateral_9x9<<<grid, block>>>(ws.d_src, ws.d_dst, width, height, intensity);
    } else {
        kernel_point<<<grid, block>>>(ws.d_src, ws.d_dst, width, height, FILTER_NONE, 0.0f);
    }

    if (cudaGetLastError() != cudaSuccess) {
        metrics.status_code = -6;
        if (out_metrics) *out_metrics = metrics;
        return -6;
    }
    cudaEventRecord(ws.ev_kernel, 0);

    if (cudaMemcpy(dst_rgb, ws.d_dst, bytes, cudaMemcpyDeviceToHost) != cudaSuccess) {
        metrics.status_code = -7;
        if (out_metrics) *out_metrics = metrics;
        return -7;
    }
    cudaEventRecord(ws.ev_d2h, 0);
    if (cudaEventSynchronize(ws.ev_d2h) != cudaSuccess) {
        metrics.status_code = -8;
        if (out_metrics) *out_metrics = metrics;
        return -8;
    }

    const auto wall_t1 = std::chrono::steady_clock::now();

    float h2d_ms = 0.0f, kernel_ms = 0.0f, d2h_ms = 0.0f;
    cudaEventElapsedTime(&h2d_ms, ws.ev_start, ws.ev_h2d);
    cudaEventElapsedTime(&kernel_ms, ws.ev_h2d, ws.ev_kernel);
    cudaEventElapsedTime(&d2h_ms, ws.ev_kernel, ws.ev_d2h);

    metrics.h2d_ms = static_cast<double>(h2d_ms);
    metrics.kernel_ms = static_cast<double>(kernel_ms);
    metrics.d2h_ms = static_cast<double>(d2h_ms);
    metrics.total_ms = std::chrono::duration<double, std::milli>(wall_t1 - wall_t0).count();
    metrics.status_code = 0;

    if (out_metrics) *out_metrics = metrics;
    return 0;
}

}  // extern "C"
