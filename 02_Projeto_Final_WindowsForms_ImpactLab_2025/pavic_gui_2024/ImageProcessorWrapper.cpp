// ImageProcessorWrapper.cpp
#include "ImageProcessorWrapper.h"

#include <cstring>
#include <msclr/marshal_cppstd.h>
#include <vector>

using namespace System;
using namespace System::Drawing;
using namespace System::Drawing::Imaging;

namespace {

Bitmap^ EnsureWorkingFormat(Bitmap^ src, bool& ownsCopy) {
    ownsCopy = false;
    if (src == nullptr) return nullptr;

    PixelFormat pf = src->PixelFormat;
    if (pf == PixelFormat::Format24bppRgb ||
        pf == PixelFormat::Format32bppArgb ||
        pf == PixelFormat::Format32bppRgb) {
        return src;
    }

    Bitmap^ converted = gcnew Bitmap(src->Width, src->Height, PixelFormat::Format24bppRgb);
    Graphics^ g = Graphics::FromImage(converted);
    try {
        g->DrawImage(src, 0, 0, src->Width, src->Height);
    }
    finally {
        delete g;
    }
    ownsCopy = true;
    return converted;
}

ImageFilterType ToNativeFilter(FilterKind kind) {
    switch (kind) {
        case FilterKind::Sepia: return ImageFilterType::Sepia;
        case FilterKind::BlackAndWhite: return ImageFilterType::BlackAndWhite;
        case FilterKind::GaussianBlur: return ImageFilterType::GaussianBlur;
        case FilterKind::SobelEdge: return ImageFilterType::SobelEdge;
        case FilterKind::Invert: return ImageFilterType::Invert;
        case FilterKind::MixedQuadrant: return ImageFilterType::MixedQuadrant;
        default: return ImageFilterType::Sepia;
    }
}

}  // namespace

ImageProcessorWrapper::ImageProcessorWrapper() {
    cpuProc_ = new cpuProcessor();
    cudaProc_ = new CudaProcessor();
    videoCap_ = new VideoCaptureNative();
}

ImageProcessorWrapper::~ImageProcessorWrapper() {
    this->!ImageProcessorWrapper();
}

ImageProcessorWrapper::!ImageProcessorWrapper() {
    if (videoCap_) {
        videoCap_->close();
        delete videoCap_;
        videoCap_ = nullptr;
    }
    if (cudaProc_) {
        delete cudaProc_;
        cudaProc_ = nullptr;
    }
    if (cpuProc_) {
        delete cpuProc_;
        cpuProc_ = nullptr;
    }
}

int ImageProcessorWrapper::GetHardwareThreads() {
    return cpuProc_ ? cpuProc_->getHardwareThreads() : 4;
}

bool ImageProcessorWrapper::WarmupCuda() {
    return cudaProc_ ? cudaProc_->warmup() : false;
}

ProcessingResult ImageProcessorWrapper::ProcessBitmap(
    Bitmap^ inputBitmap,
    FilterKind filter,
    ProcessingMode mode
) {
    ProcessingResult result{};
    result.Success = false;
    result.OutputBitmap = nullptr;
    result.ErrorMessage = String::Empty;

    if (inputBitmap == nullptr) {
        result.ErrorMessage = "Nenhuma imagem carregada.";
        return result;
    }

    bool ownsCopy = false;
    Bitmap^ working = EnsureWorkingFormat(inputBitmap, ownsCopy);
    Bitmap^ outputBitmap = nullptr;

    BitmapData^ inData = nullptr;
    BitmapData^ outData = nullptr;
    bool inLocked = false;
    bool outLocked = false;

    try {
        const int width = working->Width;
        const int height = working->Height;
        Rectangle rect(0, 0, width, height);

        inData = working->LockBits(rect, ImageLockMode::ReadOnly, working->PixelFormat);
        inLocked = true;

        const int channels = Bitmap::GetPixelFormatSize(inData->PixelFormat) / 8;
        if (channels < 3) {
            result.ErrorMessage = "Formato de pixel nao suportado (requer 24 ou 32 bpp).";
            return result;
        }

        outputBitmap = gcnew Bitmap(width, height, working->PixelFormat);
        outData = outputBitmap->LockBits(rect, ImageLockMode::WriteOnly, outputBitmap->PixelFormat);
        outLocked = true;

        const unsigned char* h_in = static_cast<const unsigned char*>(inData->Scan0.ToPointer());
        unsigned char* h_out = static_cast<unsigned char*>(outData->Scan0.ToPointer());
        const int inStride = inData->Stride;
        const int outStride = outData->Stride;

        std::vector<unsigned char> fallbackOut;
        unsigned char* targetPtr = h_out;
        if (outStride != inStride) {
            fallbackOut.resize(static_cast<size_t>(inStride) * height);
            targetPtr = fallbackOut.data();
        }

        ImageFilterType nativeFilter = ToNativeFilter(filter);

        if (mode == ProcessingMode::CpuSingleThread) {
            double ms = cpuProc_->applyFilterSingleThread(
                h_in, targetPtr, width, height, channels, inStride, nativeFilter, 4
            );
            result.TotalMs = ms;
            result.KernelMs = ms;
            result.TransferMs = 0.0;
            result.ThreadsUsed = 1;
            result.Success = (ms >= 0.0);
        } else if (mode == ProcessingMode::CpuMultiThread) {
            int threads = cpuProc_->getHardwareThreads();
            double ms = cpuProc_->applyFilterMultiThread(
                h_in, targetPtr, width, height, channels, inStride, nativeFilter, 4, threads
            );
            result.TotalMs = ms;
            result.KernelMs = ms;
            result.TransferMs = 0.0;
            result.ThreadsUsed = threads;
            result.Success = (ms >= 0.0);
        } else {
            CudaExecutionMetrics cm{};
            switch (filter) {
                case FilterKind::Sepia:
                    cm = cudaProc_->applySepia(h_in, targetPtr, width, height, channels, inStride);
                    break;
                case FilterKind::BlackAndWhite:
                    cm = cudaProc_->applyBW(h_in, targetPtr, width, height, channels, inStride);
                    break;
                case FilterKind::GaussianBlur:
                    cm = cudaProc_->applyGaussianBlur(h_in, targetPtr, width, height, channels, inStride, 4);
                    break;
                case FilterKind::SobelEdge:
                    cm = cudaProc_->applySobelEdge(h_in, targetPtr, width, height, channels, inStride);
                    break;
                case FilterKind::Invert:
                    cm = cudaProc_->applyInvert(h_in, targetPtr, width, height, channels, inStride);
                    break;
                case FilterKind::MixedQuadrant:
                    cm = cudaProc_->applyMixedFilter(h_in, targetPtr, width, height, channels, inStride);
                    break;
            }
            result.TotalMs = cm.totalMs;
            result.KernelMs = cm.kernelMs;
            result.TransferMs = cm.h2dMs + cm.d2hMs;
            result.ThreadsUsed = width * height;
            result.Success = cm.success;
            if (!cm.success) {
                result.ErrorMessage = gcnew String(cm.errorMessage);
            }
        }

        if (result.Success && outStride != inStride) {
            const int copyBytes = width * channels;
            for (int y = 0; y < height; ++y) {
                std::memcpy(
                    h_out + static_cast<size_t>(y) * outStride,
                    fallbackOut.data() + static_cast<size_t>(y) * inStride,
                    static_cast<size_t>(copyBytes)
                );
            }
        }
    }
    finally {
        if (outLocked && outputBitmap != nullptr && outData != nullptr) {
            outputBitmap->UnlockBits(outData);
        }
        if (inLocked && working != nullptr && inData != nullptr) {
            working->UnlockBits(inData);
        }
        if (ownsCopy && working != nullptr) {
            delete working;
        }
    }

    if (result.Success) {
        result.OutputBitmap = outputBitmap;
    } else if (outputBitmap != nullptr) {
        delete outputBitmap;
    }

    return result;
}

Bitmap^ ImageProcessorWrapper::ApplyBlurToBitmap(Bitmap^ inputBitmap, int radius) {
    (void)radius;
    ProcessingResult res = ProcessBitmap(inputBitmap, FilterKind::GaussianBlur, ProcessingMode::GpuCuda);
    if (!res.Success) {
        throw gcnew Exception(res.ErrorMessage);
    }
    return res.OutputBitmap;
}

Bitmap^ ImageProcessorWrapper::ApplyMixedFilterToBitmap(Bitmap^ inputBitmap) {
    ProcessingResult res = ProcessBitmap(inputBitmap, FilterKind::MixedQuadrant, ProcessingMode::GpuCuda);
    if (!res.Success) {
        throw gcnew Exception(res.ErrorMessage);
    }
    return res.OutputBitmap;
}

Bitmap^ ImageProcessorWrapper::GenerateHistogramImage(Bitmap^ inputBitmap) {
    if (inputBitmap == nullptr) return nullptr;

    bool ownsCopy = false;
    Bitmap^ working = EnsureWorkingFormat(inputBitmap, ownsCopy);
    BitmapData^ bmpData = nullptr;
    bool locked = false;

    std::vector<int> histB, histG, histR;
    try {
        Rectangle rect(0, 0, working->Width, working->Height);
        bmpData = working->LockBits(rect, ImageLockMode::ReadOnly, working->PixelFormat);
        locked = true;

        const int channels = Bitmap::GetPixelFormatSize(bmpData->PixelFormat) / 8;
        const unsigned char* ptr = static_cast<const unsigned char*>(bmpData->Scan0.ToPointer());
        histB = cudaProc_->calculateHistogram(ptr, bmpData->Width, bmpData->Height, channels, bmpData->Stride, 0);
        histG = cudaProc_->calculateHistogram(ptr, bmpData->Width, bmpData->Height, channels, bmpData->Stride, 1);
        histR = cudaProc_->calculateHistogram(ptr, bmpData->Width, bmpData->Height, channels, bmpData->Stride, 2);
    }
    finally {
        if (locked && working != nullptr && bmpData != nullptr) {
            working->UnlockBits(bmpData);
        }
        if (ownsCopy && working != nullptr) {
            delete working;
        }
    }

    int maxVal = 1;
    for (int i = 0; i < 256; ++i) {
        if (histB[i] > maxVal) maxVal = histB[i];
        if (histG[i] > maxVal) maxVal = histG[i];
        if (histR[i] > maxVal) maxVal = histR[i];
    }

    const int histW = 512;
    const int histH = 240;
    Bitmap^ histBmp = gcnew Bitmap(histW, histH, PixelFormat::Format24bppRgb);
    Graphics^ g = Graphics::FromImage(histBmp);
    try {
        g->Clear(Color::FromArgb(18, 24, 38));
        Pen^ penB = gcnew Pen(Color::FromArgb(96, 165, 250), 1.5f);
        Pen^ penG = gcnew Pen(Color::FromArgb(74, 222, 128), 1.5f);
        Pen^ penR = gcnew Pen(Color::FromArgb(248, 113, 113), 1.5f);

        for (int i = 1; i < 256; ++i) {
            float x0 = static_cast<float>((i - 1) * 2);
            float x1 = static_cast<float>(i * 2);
            float yb0 = histH - 12.0f - (static_cast<float>(histB[i - 1]) / maxVal) * (histH - 24.0f);
            float yb1 = histH - 12.0f - (static_cast<float>(histB[i]) / maxVal) * (histH - 24.0f);
            float yg0 = histH - 12.0f - (static_cast<float>(histG[i - 1]) / maxVal) * (histH - 24.0f);
            float yg1 = histH - 12.0f - (static_cast<float>(histG[i]) / maxVal) * (histH - 24.0f);
            float yr0 = histH - 12.0f - (static_cast<float>(histR[i - 1]) / maxVal) * (histH - 24.0f);
            float yr1 = histH - 12.0f - (static_cast<float>(histR[i]) / maxVal) * (histH - 24.0f);
            g->DrawLine(penB, x0, yb0, x1, yb1);
            g->DrawLine(penG, x0, yg0, x1, yg1);
            g->DrawLine(penR, x0, yr0, x1, yr1);
        }
        delete penB;
        delete penG;
        delete penR;
    }
    finally {
        delete g;
    }
    return histBmp;
}

bool ImageProcessorWrapper::OpenVideoFile(String^ filePath) {
    if (!videoCap_ || String::IsNullOrWhiteSpace(filePath)) return false;
    std::wstring wpath = msclr::interop::marshal_as<std::wstring>(filePath);
    return videoCap_->openFile(wpath.c_str());
}

bool ImageProcessorWrapper::OpenWebcam(int deviceIndex) {
    return videoCap_ ? videoCap_->openWebcam(deviceIndex) : false;
}

bool ImageProcessorWrapper::OpenSyntheticVideo(int width, int height) {
    return videoCap_ ? videoCap_->openSynthetic(width, height) : false;
}

Bitmap^ ImageProcessorWrapper::ReadVideoFrame() {
    if (!videoCap_ || !videoCap_->isOpen()) return nullptr;
    const int w = videoCap_->getWidth();
    const int h = videoCap_->getHeight();
    if (w <= 0 || h <= 0) return nullptr;

    Bitmap^ frameBmp = gcnew Bitmap(w, h, PixelFormat::Format32bppRgb);
    BitmapData^ bmpData = nullptr;
    bool locked = false;
    bool ok = false;

    try {
        Rectangle rect(0, 0, w, h);
        bmpData = frameBmp->LockBits(rect, ImageLockMode::WriteOnly, frameBmp->PixelFormat);
        locked = true;
        int outW = 0, outH = 0;
        ok = videoCap_->readFrameBGRA(
            static_cast<unsigned char*>(bmpData->Scan0.ToPointer()),
            bmpData->Stride,
            outW,
            outH
        );
    }
    finally {
        if (locked && frameBmp != nullptr && bmpData != nullptr) {
            frameBmp->UnlockBits(bmpData);
        }
    }

    if (!ok) {
        delete frameBmp;
        return nullptr;
    }
    return frameBmp;
}

void ImageProcessorWrapper::CloseVideo() {
    if (videoCap_) {
        videoCap_->close();
    }
}

String^ ImageProcessorWrapper::GetVideoError() {
    if (!videoCap_) return String::Empty;
    return gcnew String(videoCap_->getLastError().c_str());
}
