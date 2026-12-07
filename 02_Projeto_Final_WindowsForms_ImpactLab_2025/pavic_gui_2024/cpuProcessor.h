// cpuProcessor.h
#pragma once

enum class ImageFilterType {
    Sepia = 0,
    BlackAndWhite = 1,
    GaussianBlur = 2,
    SobelEdge = 3,
    Invert = 4,
    MixedQuadrant = 5
};

class cpuProcessor {
public:
    cpuProcessor();
    ~cpuProcessor();

    int getHardwareThreads() const;

    // Execucao Single-Thread e Multi-Thread (std::thread) retornando o tempo em milissegundos (ms)
    double applyFilterSingleThread(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride,
        ImageFilterType filter,
        int radius = 4
    );

    double applyFilterMultiThread(
        const unsigned char* h_in,
        unsigned char* h_out,
        int width,
        int height,
        int channels,
        int stride,
        ImageFilterType filter,
        int radius = 4,
        int numThreads = 0
    );

    // Metodos auxiliares de compatibilidade com a assinatura original (assumem stride = width * channels)
    double cpuapplySepia(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels);
    double cpuapplyBW(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels);
    double cpuapplyBlur(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int radius = 4);
    double cpuapplySobel(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels);
    double cpuapplyInvert(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels);
};
