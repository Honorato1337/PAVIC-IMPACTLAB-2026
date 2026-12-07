// VideoCaptureNative.cpp
#include "VideoCaptureNative.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <mferror.h>

#pragma comment(lib, "mfplat.lib")
#pragma comment(lib, "mfreadwrite.lib")
#pragma comment(lib, "mfuuid.lib")
#pragma comment(lib, "ole32.lib")

namespace {
template <class T>
void SafeRelease(T** ppT) {
    if (*ppT) {
        (*ppT)->Release();
        *ppT = nullptr;
    }
}
}  // namespace

struct VideoCaptureNative::Impl {
    bool comInit = false;
    bool mfInit = false;
    IMFSourceReader* reader = nullptr;
    IMFMediaSource* mediaSource = nullptr;
};
#endif

VideoCaptureNative::VideoCaptureNative() {
#ifdef _WIN32
    impl_ = new Impl();
#endif
    startTime_ = std::chrono::high_resolution_clock::now();
}

VideoCaptureNative::~VideoCaptureNative() {
    close();
#ifdef _WIN32
    delete impl_;
    impl_ = nullptr;
#endif
}

bool VideoCaptureNative::openSynthetic(int width, int height) {
    close();
    width_ = width > 0 ? width : 640;
    height_ = height > 0 ? height : 480;
    synthetic_ = true;
    opened_ = true;
    isFile_ = false;
    lastError_.clear();
    startTime_ = std::chrono::high_resolution_clock::now();
    return true;
}

bool VideoCaptureNative::openFile(const wchar_t* path) {
    close();
    if (!path || path[0] == L'\0') {
        lastError_ = "Caminho do arquivo de video vazio.";
        return false;
    }

#ifdef _WIN32
    HRESULT hr = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (SUCCEEDED(hr)) {
        impl_->comInit = true;
    } else if (hr != RPC_E_CHANGED_MODE) {
        lastError_ = "Falha ao inicializar COM.";
        return false;
    }

    hr = MFStartup(MF_VERSION);
    if (FAILED(hr)) {
        lastError_ = "Falha ao inicializar Windows Media Foundation.";
        close();
        return false;
    }
    impl_->mfInit = true;

    IMFAttributes* pAttrs = nullptr;
    hr = MFCreateAttributes(&pAttrs, 1);
    if (SUCCEEDED(hr)) {
        hr = pAttrs->SetUINT32(MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING, TRUE);
    }
    if (SUCCEEDED(hr)) {
        hr = MFCreateSourceReaderFromURL(path, pAttrs, &impl_->reader);
    }
    SafeRelease(&pAttrs);

    if (FAILED(hr) || !impl_->reader) {
        lastError_ = "Nao foi possivel abrir o arquivo de video.";
        close();
        return false;
    }

    if (!configureSourceReaderRGB32()) {
        close();
        return false;
    }

    isFile_ = true;
    synthetic_ = false;
    opened_ = true;
    lastError_.clear();
    return true;
#else
    (void)path;
    lastError_ = "Media Foundation disponivel apenas no Windows.";
    return false;
#endif
}

bool VideoCaptureNative::openWebcam(int deviceIndex) {
    close();
#ifdef _WIN32
    HRESULT hr = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (SUCCEEDED(hr)) {
        impl_->comInit = true;
    } else if (hr != RPC_E_CHANGED_MODE) {
        lastError_ = "Falha ao inicializar COM para webcam.";
        return false;
    }

    hr = MFStartup(MF_VERSION);
    if (FAILED(hr)) {
        lastError_ = "Falha ao inicializar Media Foundation para webcam.";
        close();
        return false;
    }
    impl_->mfInit = true;

    IMFAttributes* pDevAttrs = nullptr;
    IMFActivate** ppDevices = nullptr;
    UINT32 count = 0;

    hr = MFCreateAttributes(&pDevAttrs, 1);
    if (SUCCEEDED(hr)) {
        hr = pDevAttrs->SetGUID(
            MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE,
            MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_GUID
        );
    }
    if (SUCCEEDED(hr)) {
        hr = MFEnumDeviceSources(pDevAttrs, &ppDevices, &count);
    }
    SafeRelease(&pDevAttrs);

    if (FAILED(hr) || count == 0 || deviceIndex < 0 || static_cast<UINT32>(deviceIndex) >= count) {
        for (UINT32 i = 0; i < count; ++i) {
            SafeRelease(&ppDevices[i]);
        }
        CoTaskMemFree(ppDevices);
        lastError_ = "Nenhuma webcam detectada pelo Windows.";
        close();
        return false;
    }

    hr = ppDevices[deviceIndex]->ActivateObject(IID_PPV_ARGS(&impl_->mediaSource));
    for (UINT32 i = 0; i < count; ++i) {
        SafeRelease(&ppDevices[i]);
    }
    CoTaskMemFree(ppDevices);

    if (FAILED(hr) || !impl_->mediaSource) {
        lastError_ = "Falha ao ativar a webcam selecionada.";
        close();
        return false;
    }

    IMFAttributes* pReaderAttrs = nullptr;
    hr = MFCreateAttributes(&pReaderAttrs, 1);
    if (SUCCEEDED(hr)) {
        hr = pReaderAttrs->SetUINT32(MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING, TRUE);
    }
    if (SUCCEEDED(hr)) {
        hr = MFCreateSourceReaderFromMediaSource(impl_->mediaSource, pReaderAttrs, &impl_->reader);
    }
    SafeRelease(&pReaderAttrs);

    if (FAILED(hr) || !impl_->reader) {
        lastError_ = "Falha ao criar SourceReader da webcam.";
        close();
        return false;
    }

    if (!configureSourceReaderRGB32()) {
        close();
        return false;
    }

    isFile_ = false;
    synthetic_ = false;
    opened_ = true;
    lastError_.clear();
    return true;
#else
    (void)deviceIndex;
    lastError_ = "Captura via Media Foundation disponivel apenas no Windows.";
    return false;
#endif
}

bool VideoCaptureNative::configureSourceReaderRGB32() {
#ifdef _WIN32
    if (!impl_->reader) return false;

    IMFMediaType* pTypeOut = nullptr;
    HRESULT hr = MFCreateMediaType(&pTypeOut);
    if (SUCCEEDED(hr)) hr = pTypeOut->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video);
    if (SUCCEEDED(hr)) hr = pTypeOut->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_RGB32);
    if (SUCCEEDED(hr)) {
        hr = impl_->reader->SetCurrentMediaType(
            static_cast<DWORD>(MF_SOURCE_READER_FIRST_VIDEO_STREAM), nullptr, pTypeOut
        );
    }
    SafeRelease(&pTypeOut);
    if (FAILED(hr)) {
        lastError_ = "Nao foi possivel negociar formato RGB32 no fluxo de video.";
        return false;
    }

    IMFMediaType* pCurrentType = nullptr;
    hr = impl_->reader->GetCurrentMediaType(
        static_cast<DWORD>(MF_SOURCE_READER_FIRST_VIDEO_STREAM), &pCurrentType
    );
    if (FAILED(hr) || !pCurrentType) {
        lastError_ = "Falha ao consultar resolucao do video.";
        return false;
    }

    UINT32 w = 0, h = 0;
    hr = MFGetAttributeSize(pCurrentType, MF_MT_FRAME_SIZE, &w, &h);
    SafeRelease(&pCurrentType);
    if (FAILED(hr) || w == 0 || h == 0) {
        lastError_ = "Dimensoes de video invalidas.";
        return false;
    }

    width_ = static_cast<int>(w);
    height_ = static_cast<int>(h);
    return true;
#else
    return false;
#endif
}

bool VideoCaptureNative::readFrameBGRA(unsigned char* dstBGRA, int dstStride, int& outW, int& outH) {
    if (!opened_ || !dstBGRA || dstStride < width_ * 4) {
        return false;
    }

    outW = width_;
    outH = height_;

    if (synthetic_) {
        renderSyntheticFrameBGRA(dstBGRA, dstStride);
        return true;
    }

#ifdef _WIN32
    if (!impl_->reader) return false;

    for (int attempt = 0; attempt < 5; ++attempt) {
        DWORD streamIndex = 0;
        DWORD flags = 0;
        LONGLONG timestamp = 0;
        IMFSample* pSample = nullptr;

        HRESULT hr = impl_->reader->ReadSample(
            static_cast<DWORD>(MF_SOURCE_READER_FIRST_VIDEO_STREAM),
            0,
            &streamIndex,
            &flags,
            &timestamp,
            &pSample
        );

        if (FAILED(hr)) {
            SafeRelease(&pSample);
            lastError_ = "Erro ao ler quadro de video.";
            return false;
        }

        if (flags & MF_SOURCE_READERF_ENDOFSTREAM) {
            SafeRelease(&pSample);
            if (isFile_) {
                PROPVARIANT var{};
                var.vt = VT_I8;
                var.hVal.QuadPart = 0;
                impl_->reader->SetCurrentPosition(GUID_NULL, var);
                continue;
            }
            return false;
        }

        if (!pSample) {
            continue;
        }

        IMFMediaBuffer* pBuffer = nullptr;
        hr = pSample->ConvertToContiguousBuffer(&pBuffer);
        if (SUCCEEDED(hr) && pBuffer) {
            BYTE* pData = nullptr;
            DWORD cbMax = 0, cbCurr = 0;
            hr = pBuffer->Lock(&pData, &cbMax, &cbCurr);
            if (SUCCEEDED(hr) && pData && cbCurr > 0) {
                const int rowBytes = width_ * 4;
                const int srcStride = (static_cast<int>(cbCurr) >= rowBytes * height_)
                                      ? (static_cast<int>(cbCurr) / height_)
                                      : rowBytes;
                for (int y = 0; y < height_; ++y) {
                    const BYTE* srcRow = pData + static_cast<size_t>(y) * srcStride;
                    unsigned char* dstRow = dstBGRA + static_cast<size_t>(y) * dstStride;
                    std::memcpy(dstRow, srcRow, static_cast<size_t>(rowBytes));
                    for (int x = 0; x < width_; ++x) {
                        dstRow[x * 4 + 3] = 255;
                    }
                }
                pBuffer->Unlock();
                SafeRelease(&pBuffer);
                SafeRelease(&pSample);
                return true;
            }
            SafeRelease(&pBuffer);
        }
        SafeRelease(&pSample);
    }
    return false;
#else
    return false;
#endif
}

void VideoCaptureNative::renderSyntheticFrameBGRA(unsigned char* dstBGRA, int dstStride) {
    const auto now = std::chrono::high_resolution_clock::now();
    const float t = std::chrono::duration<float>(now - startTime_).count();

    const float cx1 = (0.5f + 0.28f * std::cos(t * 1.4f)) * width_;
    const float cy1 = (0.5f + 0.24f * std::sin(t * 1.9f)) * height_;
    const float r1 = 0.16f * static_cast<float>(std::min(width_, height_));
    const float r1Sq = r1 * r1;

    const float cx2 = (0.5f - 0.26f * std::sin(t * 1.1f)) * width_;
    const float cy2 = (0.5f + 0.22f * std::cos(t * 1.5f)) * height_;
    const float r2 = 0.11f * static_cast<float>(std::min(width_, height_));
    const float r2Sq = r2 * r2;

    const int shiftX = static_cast<int>(t * 80.0f) % 64;

    for (int y = 0; y < height_; ++y) {
        const float fy = static_cast<float>(y) / height_;
        unsigned char* row = dstBGRA + static_cast<size_t>(y) * dstStride;
        const bool band = (y > height_ * 7 / 10) && (y < height_ * 9 / 10);

        for (int x = 0; x < width_; ++x) {
            const float fx = static_cast<float>(x) / width_;
            float rf = 28.0f + 170.0f * fx * (1.0f - 0.35f * fy);
            float gf = 46.0f + 145.0f * (1.0f - fy) + 35.0f * std::sin(fx * 6.283f + t);
            float bf = 92.0f + 145.0f * fy;

            if (((x + shiftX) % 48 == 0) || (y % 48 == 0)) {
                rf *= 0.65f;
                gf *= 0.65f;
                bf = std::min(255.0f, bf + 35.0f);
            }

            if (band) {
                const int chk = (((x + shiftX * 2) / 20) + (y / 20)) & 1;
                if (chk) {
                    rf = 235.0f; gf = 238.0f; bf = 245.0f;
                } else {
                    rf = 24.0f; gf = 32.0f; bf = 48.0f;
                }
            }

            const float dx1 = static_cast<float>(x) - cx1;
            const float dy1 = static_cast<float>(y) - cy1;
            const float d1 = dx1 * dx1 + dy1 * dy1;
            if (d1 < r1Sq) {
                const float nz = std::sqrt(std::max(0.0f, 1.0f - d1 / r1Sq));
                const float l = std::max(0.15f, 0.7f * nz - 0.35f * (dx1 / r1) - 0.35f * (dy1 / r1));
                rf = 255.0f * l; gf = 165.0f * l; bf = 55.0f * l;
            }

            const float dx2 = static_cast<float>(x) - cx2;
            const float dy2 = static_cast<float>(y) - cy2;
            const float d2 = dx2 * dx2 + dy2 * dy2;
            if (d2 < r2Sq) {
                const float nz = std::sqrt(std::max(0.0f, 1.0f - d2 / r2Sq));
                const float l = std::max(0.15f, 0.75f * nz - 0.35f * (dx2 / r2) - 0.3f * (dy2 / r2));
                rf = 45.0f * l; gf = 235.0f * l; bf = 190.0f * l;
            }

            const int i = x * 4;
            row[i + 0] = static_cast<unsigned char>(std::min(255.0f, std::max(0.0f, bf)));
            row[i + 1] = static_cast<unsigned char>(std::min(255.0f, std::max(0.0f, gf)));
            row[i + 2] = static_cast<unsigned char>(std::min(255.0f, std::max(0.0f, rf)));
            row[i + 3] = 255;
        }
    }
}

void VideoCaptureNative::close() {
#ifdef _WIN32
    if (impl_) {
        SafeRelease(&impl_->reader);
        if (impl_->mediaSource) {
            impl_->mediaSource->Shutdown();
            SafeRelease(&impl_->mediaSource);
        }
        if (impl_->mfInit) {
            MFShutdown();
            impl_->mfInit = false;
        }
        if (impl_->comInit) {
            CoUninitialize();
            impl_->comInit = false;
        }
    }
#endif
    opened_ = false;
    synthetic_ = false;
    isFile_ = false;
    width_ = 0;
    height_ = 0;
}
