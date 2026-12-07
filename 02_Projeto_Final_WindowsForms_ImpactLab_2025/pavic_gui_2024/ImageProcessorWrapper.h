// ImageProcessorWrapper.h
#pragma once

#include "cpuProcessor.h"
#include "CudaProcessor.h"
#include "VideoCaptureNative.h"

public enum class ProcessingMode {
    CpuSingleThread = 0,
    CpuMultiThread = 1,
    GpuCuda = 2
};

public enum class FilterKind {
    Sepia = 0,
    BlackAndWhite = 1,
    GaussianBlur = 2,
    SobelEdge = 3,
    Invert = 4,
    MixedQuadrant = 5
};

public value struct ProcessingResult {
    System::Drawing::Bitmap^ OutputBitmap;
    double TotalMs;
    double KernelMs;
    double TransferMs;
    int ThreadsUsed;
    bool Success;
    System::String^ ErrorMessage;
};

public ref class ImageProcessorWrapper {
public:
    ImageProcessorWrapper();
    ~ImageProcessorWrapper();

    int GetHardwareThreads();
    bool WarmupCuda();

    ProcessingResult ProcessBitmap(
        System::Drawing::Bitmap^ inputBitmap,
        FilterKind filter,
        ProcessingMode mode
    );

    System::Drawing::Bitmap^ ApplyBlurToBitmap(System::Drawing::Bitmap^ inputBitmap, int radius);
    System::Drawing::Bitmap^ ApplyMixedFilterToBitmap(System::Drawing::Bitmap^ inputBitmap);
    System::Drawing::Bitmap^ GenerateHistogramImage(System::Drawing::Bitmap^ inputBitmap);

    // Captura de video / webcam (Atividade Extra)
    bool OpenVideoFile(System::String^ filePath);
    bool OpenWebcam(int deviceIndex);
    bool OpenSyntheticVideo(int width, int height);
    System::Drawing::Bitmap^ ReadVideoFrame();
    void CloseVideo();
    System::String^ GetVideoError();

protected:
    !ImageProcessorWrapper();

private:
    cpuProcessor* cpuProc_;
    CudaProcessor* cudaProc_;
    VideoCaptureNative* videoCap_;
};
