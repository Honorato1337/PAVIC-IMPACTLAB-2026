// CudaProcessor.cu
#include "CudaProcessor.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cuda_runtime.h>
#include <device_launch_parameters.h>
#include <mutex>
#include <vector>

namespace {

constexpr int MAX_GAUSS_RADIUS = 10;
constexpr int MAX_GAUSS_DIAMETER = 2 * MAX_GAUSS_RADIUS + 1;  // 21
__constant__ float d_gaussKernel[MAX_GAUSS_DIAMETER * MAX_GAUSS_DIAMETER];

std::mutex& cuda_op_mutex() {
    static std::mutex mtx;
    return mtx;
}

__host__ __device__ __forceinline__ int clamp_i(int v, int lo, int hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

__device__ __forceinline__ unsigned char clamp_u8(float v) {
    if (v <= 0.0f) return 0;
    if (v >= 255.0f) return 255;
    return static_cast<unsigned char>(v + 0.5f);
}

__device__ __forceinline__ float bgr_luminance(unsigned char b, unsigned char g, unsigned char r) {
    return 0.299f * static_cast<float>(r) +
           0.587f * static_cast<float>(g) +
           0.114f * static_cast<float>(b);
}

__device__ __forceinline__ void eval_sepia_bgr(
    unsigned char b, unsigned char g, unsigned char r,
    unsigned char& out_b, unsigned char& out_g, unsigned char& out_r
) {
    const float rf = static_cast<float>(r);
    const float gf = static_cast<float>(g);
    const float bf = static_cast<float>(b);
    out_r = clamp_u8(0.393f * rf + 0.769f * gf + 0.189f * bf);
    out_g = clamp_u8(0.349f * rf + 0.686f * gf + 0.168f * bf);
    out_b = clamp_u8(0.272f * rf + 0.534f * gf + 0.131f * bf);
}

__device__ __forceinline__ void eval_bw_bgr(
    unsigned char b, unsigned char g, unsigned char r,
    unsigned char& out_b, unsigned char& out_g, unsigned char& out_r
) {
    const unsigned char gray = clamp_u8(bgr_luminance(b, g, r));
    out_b = gray;
    out_g = gray;
    out_r = gray;
}

__global__ void pointFilterKernel(
    const unsigned char* __restrict__ in,
    unsigned char* __restrict__ out,
    int width,
    int height,
    int channels,
    int stride,
    int op
) {
    const int col = blockIdx.x * blockDim.x + threadIdx.x;
    const int row = blockIdx.y * blockDim.y + threadIdx.y;
    if (col >= width || row >= height) return;

    const int idx = row * stride + col * channels;
    const unsigned char b = in[idx + 0];
    const unsigned char g = in[idx + 1];
    const unsigned char r = in[idx + 2];

    unsigned char out_b = b, out_g = g, out_r = r;

    if (op == 0) {
        eval_sepia_bgr(b, g, r, out_b, out_g, out_r);
    } else if (op == 1) {
        eval_bw_bgr(b, g, r, out_b, out_g, out_r);
    } else if (op == 4) {
        out_b = static_cast<unsigned char>(255 - b);
        out_g = static_cast<unsigned char>(255 - g);
        out_r = static_cast<unsigned char>(255 - r);
    } else if (op == 5) {
        if (col < width / 2 && row < height / 2) {
            eval_sepia_bgr(b, g, r, out_b, out_g, out_r);
        } else if (col >= width / 2 && row >= height / 2) {
            eval_bw_bgr(b, g, r, out_b, out_g, out_r);
        }
    }

    out[idx + 0] = out_b;
    out[idx + 1] = out_g;
    out[idx + 2] = out_r;
    if (channels == 4) {
        out[idx + 3] = in[idx + 3];
    }
}

__global__ void sobelKernel(
    const unsigned char* __restrict__ in,
    unsigned char* __restrict__ out,
    int width,
    int height,
    int channels,
    int stride
) {
    const int col = blockIdx.x * blockDim.x + threadIdx.x;
    const int row = blockIdx.y * blockDim.y + threadIdx.y;
    if (col >= width || row >= height) return;

    float lum[3][3];
    #pragma unroll
    for (int dy = -1; dy <= 1; ++dy) {
        const int sy = clamp_i(row + dy, 0, height - 1);
        const int row_base = sy * stride;
        #pragma unroll
        for (int dx = -1; dx <= 1; ++dx) {
            const int sx = clamp_i(col + dx, 0, width - 1) * channels;
            const int sidx = row_base + sx;
            lum[dy + 1][dx + 1] = bgr_luminance(in[sidx + 0], in[sidx + 1], in[sidx + 2]);
        }
    }

    const float gx = -lum[0][0] + lum[0][2] - 2.0f * lum[1][0] + 2.0f * lum[1][2] - lum[2][0] + lum[2][2];
    const float gy = -lum[0][0] - 2.0f * lum[0][1] - lum[0][2] + lum[2][0] + 2.0f * lum[2][1] + lum[2][2];
    const unsigned char mag = clamp_u8(sqrtf(gx * gx + gy * gy));

    const int idx = row * stride + col * channels;
    out[idx + 0] = mag;
    out[idx + 1] = mag;
    out[idx + 2] = mag;
    if (channels == 4) {
        out[idx + 3] = in[idx + 3];
    }
}

__global__ void gaussianBlurKernel(
    const unsigned char* __restrict__ in,
    unsigned char* __restrict__ out,
    int width,
    int height,
    int channels,
    int stride,
    int radius
) {
    const int col = blockIdx.x * blockDim.x + threadIdx.x;
    const int row = blockIdx.y * blockDim.y + threadIdx.y;
    if (col >= width || row >= height) return;

    float sb = 0.0f, sg = 0.0f, sr = 0.0f;
    int k_idx = 0;

    for (int dy = -radius; dy <= radius; ++dy) {
        const int sy = clamp_i(row + dy, 0, height - 1);
        const int row_base = sy * stride;
        for (int dx = -radius; dx <= radius; ++dx) {
            const int sx = clamp_i(col + dx, 0, width - 1) * channels;
            const int sidx = row_base + sx;
            const float w = d_gaussKernel[k_idx++];
            sb += w * static_cast<float>(in[sidx + 0]);
            sg += w * static_cast<float>(in[sidx + 1]);
            sr += w * static_cast<float>(in[sidx + 2]);
        }
    }

    const int idx = row * stride + col * channels;
    out[idx + 0] = clamp_u8(sb);
    out[idx + 1] = clamp_u8(sg);
    out[idx + 2] = clamp_u8(sr);
    if (channels == 4) {
        out[idx + 3] = in[idx + 3];
    }
}

void write_err(char* buf, size_t sz, const char* prefix, cudaError_t err) {
    if (!buf || sz == 0) return;
    std::snprintf(buf, sz, "%s: %s", prefix, cudaGetErrorString(err));
}

}  // namespace

CudaProcessor::CudaProcessor() = default;

CudaProcessor::~CudaProcessor() {
    std::lock_guard<std::mutex> lock(cuda_op_mutex());
    releaseResources();
}

void CudaProcessor::releaseResources() {
    if (d_in_) { cudaFree(d_in_); d_in_ = nullptr; }
    if (d_out_) { cudaFree(d_out_); d_out_ = nullptr; }
    capacityBytes_ = 0;
    cachedRadius_ = -1;

    if (eventsReady_) {
        cudaEventDestroy(static_cast<cudaEvent_t>(evStart_));
        cudaEventDestroy(static_cast<cudaEvent_t>(evH2d_));
        cudaEventDestroy(static_cast<cudaEvent_t>(evKernel_));
        cudaEventDestroy(static_cast<cudaEvent_t>(evD2h_));
        evStart_ = evH2d_ = evKernel_ = evD2h_ = nullptr;
        eventsReady_ = false;
    }
}

bool CudaProcessor::ensureEvents(char* errBuf, size_t errBufSize) {
    if (eventsReady_) return true;

    cudaEvent_t s = nullptr, h = nullptr, k = nullptr, d = nullptr;
    cudaError_t err = cudaEventCreate(&s);
    if (err != cudaSuccess) { write_err(errBuf, errBufSize, "cudaEventCreate(start)", err); return false; }
    err = cudaEventCreate(&h);
    if (err != cudaSuccess) { cudaEventDestroy(s); write_err(errBuf, errBufSize, "cudaEventCreate(h2d)", err); return false; }
    err = cudaEventCreate(&k);
    if (err != cudaSuccess) { cudaEventDestroy(s); cudaEventDestroy(h); write_err(errBuf, errBufSize, "cudaEventCreate(kernel)", err); return false; }
    err = cudaEventCreate(&d);
    if (err != cudaSuccess) { cudaEventDestroy(s); cudaEventDestroy(h); cudaEventDestroy(k); write_err(errBuf, errBufSize, "cudaEventCreate(d2h)", err); return false; }

    evStart_ = s;
    evH2d_ = h;
    evKernel_ = k;
    evD2h_ = d;
    eventsReady_ = true;
    return true;
}

bool CudaProcessor::ensureBuffers(size_t requiredBytes, char* errBuf, size_t errBufSize) {
    if (requiredBytes <= capacityBytes_ && d_in_ && d_out_) {
        return true;
    }
    if (d_in_) { cudaFree(d_in_); d_in_ = nullptr; }
    if (d_out_) { cudaFree(d_out_); d_out_ = nullptr; }
    capacityBytes_ = 0;

    cudaError_t err = cudaMalloc(&d_in_, requiredBytes);
    if (err != cudaSuccess) {
        write_err(errBuf, errBufSize, "cudaMalloc(d_in)", err);
        return false;
    }
    err = cudaMalloc(&d_out_, requiredBytes);
    if (err != cudaSuccess) {
        cudaFree(d_in_);
        d_in_ = nullptr;
        write_err(errBuf, errBufSize, "cudaMalloc(d_out)", err);
        return false;
    }
    capacityBytes_ = requiredBytes;
    return true;
}

bool CudaProcessor::uploadGaussianKernel(int radius, char* errBuf, size_t errBufSize) {
    const int r = clamp_i(radius, 1, MAX_GAUSS_RADIUS);
    if (cachedRadius_ == r) return true;

    const int d = 2 * r + 1;
    const float sigma = 2.5f * (static_cast<float>(r) / 4.0f);
    const float inv_two_sigma2 = 1.0f / (2.0f * sigma * sigma);
    std::vector<float> h_kernel(static_cast<size_t>(d) * d, 0.0f);
    float sum = 0.0f;
    for (int dy = -r; dy <= r; ++dy) {
        for (int dx = -r; dx <= r; ++dx) {
            const float dist2 = static_cast<float>(dx * dx + dy * dy);
            const float w = std::exp(-dist2 * inv_two_sigma2);
            h_kernel[static_cast<size_t>(dy + r) * d + (dx + r)] = w;
            sum += w;
        }
    }
    const float inv_sum = 1.0f / sum;
    for (float& w : h_kernel) w *= inv_sum;

    const cudaError_t err = cudaMemcpyToSymbol(
        d_gaussKernel, h_kernel.data(), h_kernel.size() * sizeof(float)
    );
    if (err != cudaSuccess) {
        write_err(errBuf, errBufSize, "cudaMemcpyToSymbol", err);
        return false;
    }
    cachedRadius_ = r;
    return true;
}

bool CudaProcessor::warmup() {
    std::lock_guard<std::mutex> lock(cuda_op_mutex());
    int dev_count = 0;
    if (cudaGetDeviceCount(&dev_count) != cudaSuccess || dev_count <= 0) {
        return false;
    }
    if (cudaSetDevice(0) != cudaSuccess || cudaFree(nullptr) != cudaSuccess) {
        return false;
    }
    char errBuf[256]{};
    return ensureEvents(errBuf, sizeof(errBuf)) &&
           ensureBuffers(1920ULL * 1080ULL * 4ULL, errBuf, sizeof(errBuf)) &&
           uploadGaussianKernel(4, errBuf, sizeof(errBuf));
}

CudaExecutionMetrics CudaProcessor::runFilter(
    const unsigned char* h_in,
    unsigned char* h_out,
    int width,
    int height,
    int channels,
    int stride,
    KernelOp op,
    int radius
) {
    CudaExecutionMetrics metrics{};
    metrics.success = false;

    if (!h_in || !h_out || width <= 0 || height <= 0 || channels < 3 || stride < width * channels) {
        std::snprintf(metrics.errorMessage, sizeof(metrics.errorMessage), "Parametros de imagem invalidos.");
        return metrics;
    }

    std::lock_guard<std::mutex> lock(cuda_op_mutex());

    int dev_count = 0;
    cudaError_t err = cudaGetDeviceCount(&dev_count);
    if (err != cudaSuccess || dev_count <= 0) {
        std::snprintf(metrics.errorMessage, sizeof(metrics.errorMessage), "Nenhuma GPU CUDA disponivel.");
        return metrics;
    }

    const size_t totalBytes = static_cast<size_t>(stride) * static_cast<size_t>(height);
    if (!ensureEvents(metrics.errorMessage, sizeof(metrics.errorMessage)) ||
        !ensureBuffers(totalBytes, metrics.errorMessage, sizeof(metrics.errorMessage))) {
        return metrics;
    }

    const int safeRadius = clamp_i(radius, 1, MAX_GAUSS_RADIUS);
    if (op == KernelOp::GaussianBlur) {
        if (!uploadGaussianKernel(safeRadius, metrics.errorMessage, sizeof(metrics.errorMessage))) {
            return metrics;
        }
    }

    cudaEvent_t evStart = static_cast<cudaEvent_t>(evStart_);
    cudaEvent_t evH2d = static_cast<cudaEvent_t>(evH2d_);
    cudaEvent_t evKernel = static_cast<cudaEvent_t>(evKernel_);
    cudaEvent_t evD2h = static_cast<cudaEvent_t>(evD2h_);

    const dim3 blockDim(16, 16);
    const dim3 gridDim((width + blockDim.x - 1) / blockDim.x, (height + blockDim.y - 1) / blockDim.y);

    const auto t0 = std::chrono::high_resolution_clock::now();

    cudaEventRecord(evStart, 0);
    err = cudaMemcpy(d_in_, h_in, totalBytes, cudaMemcpyHostToDevice);
    if (err != cudaSuccess) {
        write_err(metrics.errorMessage, sizeof(metrics.errorMessage), "cudaMemcpy H2D", err);
        return metrics;
    }
    cudaEventRecord(evH2d, 0);

    if (op == KernelOp::GaussianBlur) {
        gaussianBlurKernel<<<gridDim, blockDim>>>(d_in_, d_out_, width, height, channels, stride, safeRadius);
    } else if (op == KernelOp::SobelEdge) {
        sobelKernel<<<gridDim, blockDim>>>(d_in_, d_out_, width, height, channels, stride);
    } else {
        pointFilterKernel<<<gridDim, blockDim>>>(d_in_, d_out_, width, height, channels, stride, static_cast<int>(op));
    }

    err = cudaGetLastError();
    if (err != cudaSuccess) {
        write_err(metrics.errorMessage, sizeof(metrics.errorMessage), "Kernel launch", err);
        return metrics;
    }
    cudaEventRecord(evKernel, 0);

    err = cudaMemcpy(h_out, d_out_, totalBytes, cudaMemcpyDeviceToHost);
    if (err != cudaSuccess) {
        write_err(metrics.errorMessage, sizeof(metrics.errorMessage), "cudaMemcpy D2H", err);
        return metrics;
    }
    cudaEventRecord(evD2h, 0);
    err = cudaEventSynchronize(evD2h);
    if (err != cudaSuccess) {
        write_err(metrics.errorMessage, sizeof(metrics.errorMessage), "cudaEventSynchronize", err);
        return metrics;
    }

    const auto t1 = std::chrono::high_resolution_clock::now();

    float h2d = 0.0f, krn = 0.0f, d2h = 0.0f;
    cudaEventElapsedTime(&h2d, evStart, evH2d);
    cudaEventElapsedTime(&krn, evH2d, evKernel);
    cudaEventElapsedTime(&d2h, evKernel, evD2h);

    metrics.h2dMs = static_cast<double>(h2d);
    metrics.kernelMs = static_cast<double>(krn);
    metrics.d2hMs = static_cast<double>(d2h);
    metrics.totalMs = std::chrono::duration<double, std::milli>(t1 - t0).count();
    metrics.success = true;
    return metrics;
}

CudaExecutionMetrics CudaProcessor::applySepia(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int stride) {
    return runFilter(h_in, h_out, width, height, channels, stride, KernelOp::Sepia, 4);
}

CudaExecutionMetrics CudaProcessor::applyBW(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int stride) {
    return runFilter(h_in, h_out, width, height, channels, stride, KernelOp::BlackAndWhite, 4);
}

CudaExecutionMetrics CudaProcessor::applyGaussianBlur(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int stride, int radius) {
    return runFilter(h_in, h_out, width, height, channels, stride, KernelOp::GaussianBlur, radius);
}

CudaExecutionMetrics CudaProcessor::applySobelEdge(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int stride) {
    return runFilter(h_in, h_out, width, height, channels, stride, KernelOp::SobelEdge, 4);
}

CudaExecutionMetrics CudaProcessor::applyInvert(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int stride) {
    return runFilter(h_in, h_out, width, height, channels, stride, KernelOp::Invert, 4);
}

CudaExecutionMetrics CudaProcessor::applyMixedFilter(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int stride) {
    return runFilter(h_in, h_out, width, height, channels, stride, KernelOp::MixedQuadrant, 4);
}

void CudaProcessor::applyBlur(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int radius) {
    applyGaussianBlur(h_in, h_out, width, height, channels, width * channels, radius);
}

std::vector<int> CudaProcessor::calculateHistogram(const unsigned char* h_img, int width, int height, int channels, int stride, int channel_idx) {
    std::vector<int> histogram(256, 0);
    if (!h_img || width <= 0 || height <= 0 || channel_idx < 0 || channel_idx >= channels || stride < width * channels) {
        return histogram;
    }
    for (int y = 0; y < height; ++y) {
        const unsigned char* row = h_img + static_cast<size_t>(y) * stride;
        for (int x = 0; x < width; ++x) {
            const unsigned char val = row[x * channels + channel_idx];
            histogram[val]++;
        }
    }
    return histogram;
}
