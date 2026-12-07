// VideoCaptureNative.h
#pragma once

#include <chrono>
#include <string>

class VideoCaptureNative {
public:
    VideoCaptureNative();
    ~VideoCaptureNative();

    bool openFile(const wchar_t* path);
    bool openWebcam(int deviceIndex = 0);
    bool openSynthetic(int width = 640, int height = 480);

    bool readFrameBGRA(unsigned char* dstBGRA, int dstStride, int& outW, int& outH);
    void close();

    bool isOpen() const { return opened_; }
    bool isSynthetic() const { return synthetic_; }
    int getWidth() const { return width_; }
    int getHeight() const { return height_; }
    const std::string& getLastError() const { return lastError_; }

private:
    bool configureSourceReaderRGB32();
    void renderSyntheticFrameBGRA(unsigned char* dstBGRA, int dstStride);

    bool opened_ = false;
    bool synthetic_ = false;
    bool isFile_ = false;
    int width_ = 0;
    int height_ = 0;
    std::string lastError_;
    std::chrono::high_resolution_clock::time_point startTime_;

#ifdef _WIN32
    struct Impl;
    Impl* impl_ = nullptr;
#endif
};
