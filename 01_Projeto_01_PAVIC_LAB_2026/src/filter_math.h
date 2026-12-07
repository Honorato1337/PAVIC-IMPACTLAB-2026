#pragma once

#include <cmath>
#include <cstdint>
#include "engine.h"

#ifdef __CUDACC__
#define PAVIC_HD __host__ __device__ __forceinline__
#else
#define PAVIC_HD inline
#endif

namespace pavic {

constexpr float REC709_R = 0.2126f;
constexpr float REC709_G = 0.7152f;
constexpr float REC709_B = 0.0722f;

constexpr int GAUSS_RADIUS = 4;
constexpr int GAUSS_DIAMETER = 9;
constexpr int GAUSS_KERNEL_SIZE = 81;
constexpr float GAUSS_SIGMA = 2.5f;

constexpr int BILAT_RADIUS = 4;
constexpr int BILAT_DIAMETER = 9;
constexpr int BILAT_KERNEL_SIZE = 81;
constexpr float BILAT_SIGMA_S = 3.0f;
constexpr float BILAT_SIGMA_R = 35.0f;

PAVIC_HD int clamp_i(int v, int lo, int hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

PAVIC_HD float clamp_f(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

PAVIC_HD uint8_t clamp_u8(float v) {
    if (v <= 0.0f) return 0;
    if (v >= 255.0f) return 255;
    return static_cast<uint8_t>(v + 0.5f);
}

PAVIC_HD uint8_t blend_u8(uint8_t orig, uint8_t filt, float intensity) {
    if (intensity >= 0.999f) return filt;
    if (intensity <= 0.001f) return orig;
    float mixed = static_cast<float>(orig) * (1.0f - intensity) + static_cast<float>(filt) * intensity;
    return clamp_u8(mixed);
}

PAVIC_HD float rgb_luminance(uint8_t r, uint8_t g, uint8_t b) {
    return REC709_R * static_cast<float>(r) +
           REC709_G * static_cast<float>(g) +
           REC709_B * static_cast<float>(b);
}

inline void build_gaussian_9x9(float* out_kernel) {
    const float inv_two_sigma2 = 1.0f / (2.0f * GAUSS_SIGMA * GAUSS_SIGMA);
    float sum = 0.0f;
    for (int dy = -GAUSS_RADIUS; dy <= GAUSS_RADIUS; ++dy) {
        for (int dx = -GAUSS_RADIUS; dx <= GAUSS_RADIUS; ++dx) {
            const float d2 = static_cast<float>(dx * dx + dy * dy);
            const float w = std::exp(-d2 * inv_two_sigma2);
            const int idx = (dy + GAUSS_RADIUS) * GAUSS_DIAMETER + (dx + GAUSS_RADIUS);
            out_kernel[idx] = w;
            sum += w;
        }
    }
    const float inv_sum = 1.0f / sum;
    for (int i = 0; i < GAUSS_KERNEL_SIZE; ++i) {
        out_kernel[i] *= inv_sum;
    }
}

inline void build_bilateral_spatial_9x9(float* out_spatial) {
    const float inv_two_sigma_s2 = 1.0f / (2.0f * BILAT_SIGMA_S * BILAT_SIGMA_S);
    for (int dy = -BILAT_RADIUS; dy <= BILAT_RADIUS; ++dy) {
        for (int dx = -BILAT_RADIUS; dx <= BILAT_RADIUS; ++dx) {
            const float d2 = static_cast<float>(dx * dx + dy * dy);
            const int idx = (dy + BILAT_RADIUS) * BILAT_DIAMETER + (dx + BILAT_RADIUS);
            out_spatial[idx] = std::exp(-d2 * inv_two_sigma_s2);
        }
    }
}

PAVIC_HD void eval_point_filter(
    uint8_t r, uint8_t g, uint8_t b,
    int filter_type, float intensity,
    uint8_t& out_r, uint8_t& out_g, uint8_t& out_b
) {
    uint8_t fr = r, fg = g, fb = b;
    switch (filter_type) {
        case FILTER_GRAYSCALE: {
            uint8_t gray = clamp_u8(rgb_luminance(r, g, b));
            fr = gray;
            fg = gray;
            fb = gray;
            break;
        }
        case FILTER_INVERT: {
            fr = static_cast<uint8_t>(255 - r);
            fg = static_cast<uint8_t>(255 - g);
            fb = static_cast<uint8_t>(255 - b);
            break;
        }
        case FILTER_SEPIA: {
            const float rf = static_cast<float>(r);
            const float gf = static_cast<float>(g);
            const float bf = static_cast<float>(b);
            fr = clamp_u8(0.393f * rf + 0.769f * gf + 0.189f * bf);
            fg = clamp_u8(0.349f * rf + 0.686f * gf + 0.168f * bf);
            fb = clamp_u8(0.272f * rf + 0.534f * gf + 0.131f * bf);
            break;
        }
        case FILTER_NONE:
        default:
            break;
    }
    out_r = blend_u8(r, fr, intensity);
    out_g = blend_u8(g, fg, intensity);
    out_b = blend_u8(b, fb, intensity);
}

// Evaluates 3x3 stencil filters from a 3x3 neighborhood of RGB values (row-major 0..8)
PAVIC_HD void eval_stencil_3x3(
    const uint8_t p[9][3],
    int filter_type, float intensity,
    uint8_t& out_r, uint8_t& out_g, uint8_t& out_b
) {
    const uint8_t cr = p[4][0];
    const uint8_t cg = p[4][1];
    const uint8_t cb = p[4][2];
    uint8_t fr = cr, fg = cg, fb = cb;

    if (filter_type == FILTER_SOBEL) {
        float l[9];
        for (int i = 0; i < 9; ++i) {
            l[i] = rgb_luminance(p[i][0], p[i][1], p[i][2]);
        }
        const float gx = -l[0] + l[2] - 2.0f * l[3] + 2.0f * l[5] - l[6] + l[8];
        const float gy = -l[0] - 2.0f * l[1] - l[2] + l[6] + 2.0f * l[7] + l[8];
        const float mag = sqrtf(gx * gx + gy * gy);
        const uint8_t v = clamp_u8(mag);
        fr = v;
        fg = v;
        fb = v;
    } else if (filter_type == FILTER_SHARPEN) {
        for (int c = 0; c < 3; ++c) {
            const float val = 5.0f * static_cast<float>(p[4][c])
                            - static_cast<float>(p[1][c])
                            - static_cast<float>(p[3][c])
                            - static_cast<float>(p[5][c])
                            - static_cast<float>(p[7][c]);
            const uint8_t u = clamp_u8(val);
            if (c == 0) fr = u;
            else if (c == 1) fg = u;
            else fb = u;
        }
    } else if (filter_type == FILTER_EMBOSS) {
        // Kernel: [[-2,-1,0],[-1,1,1],[0,1,2]] + 128
        for (int c = 0; c < 3; ++c) {
            const float val = -2.0f * static_cast<float>(p[0][c])
                            - 1.0f * static_cast<float>(p[1][c])
                            - 1.0f * static_cast<float>(p[3][c])
                            + 1.0f * static_cast<float>(p[4][c])
                            + 1.0f * static_cast<float>(p[5][c])
                            + 1.0f * static_cast<float>(p[7][c])
                            + 2.0f * static_cast<float>(p[8][c])
                            + 128.0f;
            const uint8_t u = clamp_u8(val);
            if (c == 0) fr = u;
            else if (c == 1) fg = u;
            else fb = u;
        }
    }

    out_r = blend_u8(cr, fr, intensity);
    out_g = blend_u8(cg, fg, intensity);
    out_b = blend_u8(cb, fb, intensity);
}

}  // namespace pavic

#ifdef __cplusplus
extern "C" {
#endif

int pavic_cuda_query_device(
    char* gpu_name, int max_len,
    int* cc_major, int* cc_minor,
    int* sm_count, double* vram_mb
);

int pavic_cuda_apply_filter(
    const uint8_t* src_rgb,
    uint8_t* dst_rgb,
    int width,
    int height,
    int filter_type,
    float intensity,
    ExecutionMetrics* out_metrics
);

#ifdef __cplusplus
}
#endif
