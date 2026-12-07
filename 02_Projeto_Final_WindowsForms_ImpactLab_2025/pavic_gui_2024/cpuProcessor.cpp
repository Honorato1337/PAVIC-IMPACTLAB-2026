// cpuProcessor.cpp
#include "cpuProcessor.h"

#include <chrono>
#include <cmath>
#include <cstring>
#include <thread>
#include <vector>

namespace {

inline int clamp_int(int v, int lo, int hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

inline unsigned char clamp_u8(float v) {
    if (v <= 0.0f) return 0;
    if (v >= 255.0f) return 255;
    return static_cast<unsigned char>(v + 0.5f);
}

inline float bgr_luminance(unsigned char b, unsigned char g, unsigned char r) {
    return 0.299f * static_cast<float>(r) +
           0.587f * static_cast<float>(g) +
           0.114f * static_cast<float>(b);
}

std::vector<float> build_gaussian_kernel(int radius) {
    const int r = clamp_int(radius, 1, 10);
    const int d = 2 * r + 1;
    const float sigma = 2.5f * (static_cast<float>(r) / 4.0f);
    const float inv_two_sigma2 = 1.0f / (2.0f * sigma * sigma);
    std::vector<float> kernel(static_cast<size_t>(d) * d, 0.0f);
    float sum = 0.0f;
    for (int dy = -r; dy <= r; ++dy) {
        for (int dx = -r; dx <= r; ++dx) {
            const float dist2 = static_cast<float>(dx * dx + dy * dy);
            const float w = std::exp(-dist2 * inv_two_sigma2);
            kernel[static_cast<size_t>(dy + r) * d + (dx + r)] = w;
            sum += w;
        }
    }
    const float inv_sum = 1.0f / sum;
    for (float& w : kernel) {
        w *= inv_sum;
    }
    return kernel;
}

inline void apply_sepia_pixel(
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

inline void apply_bw_pixel(
    unsigned char b, unsigned char g, unsigned char r,
    unsigned char& out_b, unsigned char& out_g, unsigned char& out_r
) {
    const unsigned char gray = clamp_u8(bgr_luminance(b, g, r));
    out_b = gray;
    out_g = gray;
    out_r = gray;
}

void process_rows(
    const unsigned char* h_in,
    unsigned char* h_out,
    int width,
    int height,
    int channels,
    int stride,
    int y_start,
    int y_end,
    ImageFilterType filter,
    int radius,
    const float* gauss_kernel
) {
    const int r = clamp_int(radius, 1, 10);
    const int d = 2 * r + 1;

    for (int y = y_start; y < y_end; ++y) {
        const unsigned char* row_in = h_in + static_cast<size_t>(y) * stride;
        unsigned char* row_out = h_out + static_cast<size_t>(y) * stride;

        for (int x = 0; x < width; ++x) {
            const int idx = x * channels;
            const unsigned char b = row_in[idx + 0];
            const unsigned char g = row_in[idx + 1];
            const unsigned char rv = row_in[idx + 2];
            unsigned char out_b = b, out_g = g, out_r = rv;

            switch (filter) {
                case ImageFilterType::Sepia:
                    apply_sepia_pixel(b, g, rv, out_b, out_g, out_r);
                    break;

                case ImageFilterType::BlackAndWhite:
                    apply_bw_pixel(b, g, rv, out_b, out_g, out_r);
                    break;

                case ImageFilterType::Invert:
                    out_b = static_cast<unsigned char>(255 - b);
                    out_g = static_cast<unsigned char>(255 - g);
                    out_r = static_cast<unsigned char>(255 - rv);
                    break;

                case ImageFilterType::MixedQuadrant:
                    if (x < width / 2 && y < height / 2) {
                        apply_sepia_pixel(b, g, rv, out_b, out_g, out_r);
                    } else if (x >= width / 2 && y >= height / 2) {
                        apply_bw_pixel(b, g, rv, out_b, out_g, out_r);
                    }
                    break;

                case ImageFilterType::SobelEdge: {
                    float lum[3][3];
                    for (int dy = -1; dy <= 1; ++dy) {
                        const int sy = clamp_int(y + dy, 0, height - 1);
                        const unsigned char* srow = h_in + static_cast<size_t>(sy) * stride;
                        for (int dx = -1; dx <= 1; ++dx) {
                            const int sx = clamp_int(x + dx, 0, width - 1) * channels;
                            lum[dy + 1][dx + 1] = bgr_luminance(srow[sx + 0], srow[sx + 1], srow[sx + 2]);
                        }
                    }
                    const float gx = -lum[0][0] + lum[0][2] - 2.0f * lum[1][0] + 2.0f * lum[1][2] - lum[2][0] + lum[2][2];
                    const float gy = -lum[0][0] - 2.0f * lum[0][1] - lum[0][2] + lum[2][0] + 2.0f * lum[2][1] + lum[2][2];
                    const unsigned char mag = clamp_u8(std::sqrt(gx * gx + gy * gy));
                    out_b = mag;
                    out_g = mag;
                    out_r = mag;
                    break;
                }

                case ImageFilterType::GaussianBlur: {
                    float sb = 0.0f, sg = 0.0f, sr = 0.0f;
                    int k_idx = 0;
                    for (int dy = -r; dy <= r; ++dy) {
                        const int sy = clamp_int(y + dy, 0, height - 1);
                        const unsigned char* srow = h_in + static_cast<size_t>(sy) * stride;
                        for (int dx = -r; dx <= r; ++dx) {
                            const int sx = clamp_int(x + dx, 0, width - 1) * channels;
                            const float w = gauss_kernel[k_idx++];
                            sb += w * static_cast<float>(srow[sx + 0]);
                            sg += w * static_cast<float>(srow[sx + 1]);
                            sr += w * static_cast<float>(srow[sx + 2]);
                        }
                    }
                    (void)d;
                    out_b = clamp_u8(sb);
                    out_g = clamp_u8(sg);
                    out_r = clamp_u8(sr);
                    break;
                }
            }

            row_out[idx + 0] = out_b;
            row_out[idx + 1] = out_g;
            row_out[idx + 2] = out_r;
            if (channels == 4) {
                row_out[idx + 3] = row_in[idx + 3];
            }
        }
    }
}

}  // namespace

cpuProcessor::cpuProcessor() = default;
cpuProcessor::~cpuProcessor() = default;

int cpuProcessor::getHardwareThreads() const {
    const unsigned int hw = std::thread::hardware_concurrency();
    return hw > 0 ? static_cast<int>(hw) : 4;
}

double cpuProcessor::applyFilterSingleThread(
    const unsigned char* h_in,
    unsigned char* h_out,
    int width,
    int height,
    int channels,
    int stride,
    ImageFilterType filter,
    int radius
) {
    if (!h_in || !h_out || width <= 0 || height <= 0 || channels < 3 || stride < width * channels) {
        return -1.0;
    }

    const std::vector<float> kernel =
        (filter == ImageFilterType::GaussianBlur) ? build_gaussian_kernel(radius) : std::vector<float>();
    const float* k_ptr = kernel.empty() ? nullptr : kernel.data();

    const auto t0 = std::chrono::high_resolution_clock::now();
    process_rows(h_in, h_out, width, height, channels, stride, 0, height, filter, radius, k_ptr);
    const auto t1 = std::chrono::high_resolution_clock::now();
    return std::chrono::duration<double, std::milli>(t1 - t0).count();
}

double cpuProcessor::applyFilterMultiThread(
    const unsigned char* h_in,
    unsigned char* h_out,
    int width,
    int height,
    int channels,
    int stride,
    ImageFilterType filter,
    int radius,
    int numThreads
) {
    if (!h_in || !h_out || width <= 0 || height <= 0 || channels < 3 || stride < width * channels) {
        return -1.0;
    }

    const int n_threads = clamp_int(numThreads > 0 ? numThreads : getHardwareThreads(), 1, height);
    if (n_threads <= 1) {
        return applyFilterSingleThread(h_in, h_out, width, height, channels, stride, filter, radius);
    }

    const std::vector<float> kernel =
        (filter == ImageFilterType::GaussianBlur) ? build_gaussian_kernel(radius) : std::vector<float>();
    const float* k_ptr = kernel.empty() ? nullptr : kernel.data();

    const auto t0 = std::chrono::high_resolution_clock::now();

    std::vector<std::thread> workers;
    workers.reserve(static_cast<size_t>(n_threads));
    for (int tid = 0; tid < n_threads; ++tid) {
        const int y0 = (tid * height) / n_threads;
        const int y1 = ((tid + 1) * height) / n_threads;
        workers.emplace_back([=]() {
            process_rows(h_in, h_out, width, height, channels, stride, y0, y1, filter, radius, k_ptr);
        });
    }
    for (auto& t : workers) {
        t.join();
    }

    const auto t1 = std::chrono::high_resolution_clock::now();
    return std::chrono::duration<double, std::milli>(t1 - t0).count();
}

double cpuProcessor::cpuapplySepia(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels) {
    return applyFilterSingleThread(h_in, h_out, width, height, channels, width * channels, ImageFilterType::Sepia);
}

double cpuProcessor::cpuapplyBW(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels) {
    return applyFilterSingleThread(h_in, h_out, width, height, channels, width * channels, ImageFilterType::BlackAndWhite);
}

double cpuProcessor::cpuapplyBlur(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels, int radius) {
    return applyFilterSingleThread(h_in, h_out, width, height, channels, width * channels, ImageFilterType::GaussianBlur, radius);
}

double cpuProcessor::cpuapplySobel(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels) {
    return applyFilterSingleThread(h_in, h_out, width, height, channels, width * channels, ImageFilterType::SobelEdge);
}

double cpuProcessor::cpuapplyInvert(const unsigned char* h_in, unsigned char* h_out, int width, int height, int channels) {
    return applyFilterSingleThread(h_in, h_out, width, height, channels, width * channels, ImageFilterType::Invert);
}
