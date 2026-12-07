// CudaProcessor.h
#pragma once

#include <cstddef>
#include <vector>

struct CudaExecutionMetrics {
    double totalMs;
    double kernelMs;
    double h2dMs;
    double d2hMs;
    bool success;
    char errorMessage[256];
};

class CudaProcessor {
public:
    CudaProcessor();
    ~CudaProcessor();

    bool warmup();

    CudaExecutionMetrics applySepia(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride
    );

    CudaExecutionMetrics applyBW(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride
    );

    CudaExecutionMetrics applyGaussianBlur(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride,
        int radius = 4
    );

    CudaExecutionMetrics applySobelEdge(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride
    );

    CudaExecutionMetrics applyInvert(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride
    );

    CudaExecutionMetrics applyMixedFilter(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride
    );

    // Assinatura de compatibilidade (assume stride = width * channels)
    void applyBlur(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int radius = 4
    );

    std::vector<int> calculateHistogram(
        const unsigned char* h_img,
        int width,
        int height,
        int channels,
        int stride,
        int channel_idx
    );

private:
    enum class KernelOp {
        Sepia = 0,
        BlackAndWhite = 1,
        GaussianBlur = 2,
        SobelEdge = 3,
        Invert = 4,
        MixedQuadrant = 5
    };

    CudaExecutionMetrics runFilter(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride,
        KernelOp op,
        int radius
    );

    bool ensureBuffers(size_t requiredBytes, char* errBuf, size_t errBufSize);
    bool ensureEvents(char* errBuf, size_t errBufSize);
    bool uploadGaussianKernel(int radius, char* errBuf, size_t errBufSize);
    void releaseResources();

    unsigned char* d_in_ = nullptr;
    unsigned char* d_out_ = nullptr;
    size_t capacityBytes_ = 0;
    int cachedRadius_ = -1;

    bool eventsReady_ = false;
    void* evStart_ = nullptr;
    void* evH2d_ = nullptr;
    void* evKernel_ = nullptr;
    void* evD2h_ = nullptr;
};
