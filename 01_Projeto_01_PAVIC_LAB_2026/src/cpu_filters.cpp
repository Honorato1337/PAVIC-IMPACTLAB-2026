#include "engine.h"
#include "filter_math.h"

#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <mutex>
#include <omp.h>
#include <string>
#include <thread>
#include <vector>

namespace {

struct FilterTables {
    float gauss9x9[pavic::GAUSS_KERNEL_SIZE];
    float bilat_spatial9x9[pavic::BILAT_KERNEL_SIZE];

    FilterTables() {
        pavic::build_gaussian_9x9(gauss9x9);
        pavic::build_bilateral_spatial_9x9(bilat_spatial9x9);
    }
};

const FilterTables& get_tables() {
    static const FilterTables tables;
    return tables;
}

void process_row(
    const uint8_t* src,
    uint8_t* dst,
    int width,
    int height,
    int y,
    int filter_type,
    float intensity,
    const FilterTables& tables
) {
    const int row_offset = y * width * 3;
    const uint8_t* row_src = src + row_offset;
    uint8_t* row_dst = dst + row_offset;

    if (filter_type == FILTER_NONE || intensity <= 0.001f) {
        std::memcpy(row_dst, row_src, static_cast<size_t>(width) * 3);
        return;
    }

    if (filter_type == FILTER_GRAYSCALE || filter_type == FILTER_INVERT || filter_type == FILTER_SEPIA) {
        for (int x = 0; x < width; ++x) {
            const int i = x * 3;
            pavic::eval_point_filter(
                row_src[i], row_src[i + 1], row_src[i + 2],
                filter_type, intensity,
                row_dst[i], row_dst[i + 1], row_dst[i + 2]
            );
        }
        return;
    }

    if (filter_type == FILTER_SOBEL || filter_type == FILTER_SHARPEN || filter_type == FILTER_EMBOSS) {
        const int y_m1 = pavic::clamp_i(y - 1, 0, height - 1);
        const int y_p1 = pavic::clamp_i(y + 1, 0, height - 1);
        const uint8_t* r0 = src + y_m1 * width * 3;
        const uint8_t* r1 = row_src;
        const uint8_t* r2 = src + y_p1 * width * 3;

        for (int x = 0; x < width; ++x) {
            const int x_m1 = pavic::clamp_i(x - 1, 0, width - 1) * 3;
            const int x_0 = x * 3;
            const int x_p1 = pavic::clamp_i(x + 1, 0, width - 1) * 3;

            uint8_t p[9][3] = {
                {r0[x_m1], r0[x_m1 + 1], r0[x_m1 + 2]},
                {r0[x_0],  r0[x_0 + 1],  r0[x_0 + 2]},
                {r0[x_p1], r0[x_p1 + 1], r0[x_p1 + 2]},
                {r1[x_m1], r1[x_m1 + 1], r1[x_m1 + 2]},
                {r1[x_0],  r1[x_0 + 1],  r1[x_0 + 2]},
                {r1[x_p1], r1[x_p1 + 1], r1[x_p1 + 2]},
                {r2[x_m1], r2[x_m1 + 1], r2[x_m1 + 2]},
                {r2[x_0],  r2[x_0 + 1],  r2[x_0 + 2]},
                {r2[x_p1], r2[x_p1 + 1], r2[x_p1 + 2]}
            };

            pavic::eval_stencil_3x3(
                p, filter_type, intensity,
                row_dst[x_0], row_dst[x_0 + 1], row_dst[x_0 + 2]
            );
        }
        return;
    }

    if (filter_type == FILTER_GAUSSIAN_BLUR) {
        const float* k = tables.gauss9x9;
        for (int x = 0; x < width; ++x) {
            float sr = 0.0f, sg = 0.0f, sb = 0.0f;
            int k_idx = 0;
            for (int dy = -pavic::GAUSS_RADIUS; dy <= pavic::GAUSS_RADIUS; ++dy) {
                const int sy = pavic::clamp_i(y + dy, 0, height - 1);
                const uint8_t* srow = src + sy * width * 3;
                for (int dx = -pavic::GAUSS_RADIUS; dx <= pavic::GAUSS_RADIUS; ++dx) {
                    const int sx = pavic::clamp_i(x + dx, 0, width - 1) * 3;
                    const float w = k[k_idx++];
                    sr += w * static_cast<float>(srow[sx]);
                    sg += w * static_cast<float>(srow[sx + 1]);
                    sb += w * static_cast<float>(srow[sx + 2]);
                }
            }
            const int dst_i = x * 3;
            row_dst[dst_i]     = pavic::blend_u8(row_src[dst_i],     pavic::clamp_u8(sr), intensity);
            row_dst[dst_i + 1] = pavic::blend_u8(row_src[dst_i + 1], pavic::clamp_u8(sg), intensity);
            row_dst[dst_i + 2] = pavic::blend_u8(row_src[dst_i + 2], pavic::clamp_u8(sb), intensity);
        }
        return;
    }

    if (filter_type == FILTER_BILATERAL) {
        const float* ws = tables.bilat_spatial9x9;
        const float inv_two_sigma_r2 = 1.0f / (2.0f * pavic::BILAT_SIGMA_R * pavic::BILAT_SIGMA_R);

        for (int x = 0; x < width; ++x) {
            const int dst_i = x * 3;
            const float cr = static_cast<float>(row_src[dst_i]);
            const float cg = static_cast<float>(row_src[dst_i + 1]);
            const float cb = static_cast<float>(row_src[dst_i + 2]);

            float sum_r = 0.0f, sum_g = 0.0f, sum_b = 0.0f, sum_w = 0.0f;
            int k_idx = 0;

            for (int dy = -pavic::BILAT_RADIUS; dy <= pavic::BILAT_RADIUS; ++dy) {
                const int sy = pavic::clamp_i(y + dy, 0, height - 1);
                const uint8_t* srow = src + sy * width * 3;
                for (int dx = -pavic::BILAT_RADIUS; dx <= pavic::BILAT_RADIUS; ++dx) {
                    const int sx = pavic::clamp_i(x + dx, 0, width - 1) * 3;
                    const float pr = static_cast<float>(srow[sx]);
                    const float pg = static_cast<float>(srow[sx + 1]);
                    const float pb = static_cast<float>(srow[sx + 2]);

                    const float dr = pr - cr;
                    const float dg = pg - cg;
                    const float db = pb - cb;
                    const float diff2 = (dr * dr + dg * dg + db * db) * (1.0f / 3.0f);
                    const float w = ws[k_idx++] * std::exp(-diff2 * inv_two_sigma_r2);

                    sum_r += w * pr;
                    sum_g += w * pg;
                    sum_b += w * pb;
                    sum_w += w;
                }
            }

            const float inv_w = sum_w > 1e-6f ? (1.0f / sum_w) : 1.0f;
            row_dst[dst_i]     = pavic::blend_u8(row_src[dst_i],     pavic::clamp_u8(sum_r * inv_w), intensity);
            row_dst[dst_i + 1] = pavic::blend_u8(row_src[dst_i + 1], pavic::clamp_u8(sum_g * inv_w), intensity);
            row_dst[dst_i + 2] = pavic::blend_u8(row_src[dst_i + 2], pavic::clamp_u8(sum_b * inv_w), intensity);
        }
        return;
    }

    std::memcpy(row_dst, row_src, static_cast<size_t>(width) * 3);
}

void process_row_range(
    const uint8_t* src,
    uint8_t* dst,
    int width,
    int height,
    int y_start,
    int y_end,
    int filter_type,
    float intensity
) {
    const FilterTables& tables = get_tables();
    for (int y = y_start; y < y_end; ++y) {
        process_row(src, dst, width, height, y, filter_type, intensity, tables);
    }
}

class PersistentThreadPool {
public:
    PersistentThreadPool() = default;

    ~PersistentThreadPool() {
        shutdown();
    }

    void dispatch(
        const uint8_t* src,
        uint8_t* dst,
        int width,
        int height,
        int filter_type,
        float intensity,
        int num_threads
    ) {
        if (num_threads <= 1 || height <= 1) {
            process_row_range(src, dst, width, height, 0, height, filter_type, intensity);
            return;
        }

        std::unique_lock<std::mutex> lock(dispatch_mutex_);
        ensure_workers_locked(num_threads);

        {
            std::lock_guard<std::mutex> state_lock(state_mutex_);
            job_src_ = src;
            job_dst_ = dst;
            job_width_ = width;
            job_height_ = height;
            job_filter_ = filter_type;
            job_intensity_ = intensity;
            active_workers_ = num_threads;
            remaining_workers_ = num_threads;
            ++generation_;
        }
        cv_start_.notify_all();

        std::unique_lock<std::mutex> wait_lock(state_mutex_);
        cv_done_.wait(wait_lock, [this]() { return remaining_workers_ == 0; });
    }

private:
    void ensure_workers_locked(int count) {
        if (static_cast<int>(workers_.size()) >= count) {
            return;
        }
        const int existing = static_cast<int>(workers_.size());
        for (int tid = existing; tid < count; ++tid) {
            workers_.emplace_back([this, tid]() { worker_loop(tid); });
        }
    }

    void worker_loop(int tid) {
        uint64_t seen_gen = 0;
        while (true) {
            const uint8_t* src = nullptr;
            uint8_t* dst = nullptr;
            int width = 0;
            int height = 0;
            int filter_type = 0;
            float intensity = 1.0f;
            int active = 0;

            {
                std::unique_lock<std::mutex> lock(state_mutex_);
                cv_start_.wait(lock, [this, seen_gen]() {
                    return stop_ || generation_ != seen_gen;
                });
                if (stop_) {
                    return;
                }
                seen_gen = generation_;
                active = active_workers_;
                src = job_src_;
                dst = job_dst_;
                width = job_width_;
                height = job_height_;
                filter_type = job_filter_;
                intensity = job_intensity_;
            }

            if (tid < active) {
                const int y_start = (tid * height) / active;
                const int y_end = ((tid + 1) * height) / active;
                process_row_range(src, dst, width, height, y_start, y_end, filter_type, intensity);

                std::lock_guard<std::mutex> lock(state_mutex_);
                if (--remaining_workers_ == 0) {
                    cv_done_.notify_one();
                }
            }
        }
    }

    void shutdown() {
        {
            std::lock_guard<std::mutex> lock(state_mutex_);
            stop_ = true;
            ++generation_;
        }
        cv_start_.notify_all();
        for (auto& t : workers_) {
            if (t.joinable()) {
                t.join();
            }
        }
        workers_.clear();
    }

    std::mutex dispatch_mutex_;
    std::mutex state_mutex_;
    std::condition_variable cv_start_;
    std::condition_variable cv_done_;
    std::vector<std::thread> workers_;
    bool stop_ = false;
    uint64_t generation_ = 0;
    int active_workers_ = 0;
    int remaining_workers_ = 0;

    const uint8_t* job_src_ = nullptr;
    uint8_t* job_dst_ = nullptr;
    int job_width_ = 0;
    int job_height_ = 0;
    int job_filter_ = 0;
    float job_intensity_ = 1.0f;
};

PersistentThreadPool& get_thread_pool() {
    static PersistentThreadPool pool;
    return pool;
}

std::string read_cpu_model_name() {
    std::ifstream cpuinfo("/proc/cpuinfo");
    std::string line;
    while (std::getline(cpuinfo, line)) {
        if (line.rfind("model name", 0) == 0) {
            const size_t colon = line.find(':');
            if (colon != std::string::npos) {
                std::string name = line.substr(colon + 1);
                const size_t first = name.find_first_not_of(" \t");
                if (first != std::string::npos) {
                    return name.substr(first);
                }
            }
        }
    }
    return "x86_64 CPU";
}

}  // namespace

extern "C" {

void pavic_get_hardware_info(HardwareInfo* info) {
    if (!info) return;
    std::memset(info, 0, sizeof(HardwareInfo));

    const std::string cpu = read_cpu_model_name();
    std::snprintf(info->cpu_model, sizeof(info->cpu_model), "%s", cpu.c_str());

    const unsigned int hw = std::thread::hardware_concurrency();
    info->cpu_threads = hw > 0 ? static_cast<int>(hw) : 4;
    info->omp_max_threads = omp_get_max_threads();

    info->cuda_available = pavic_cuda_query_device(
        info->gpu_name,
        static_cast<int>(sizeof(info->gpu_name)),
        &info->gpu_cc_major,
        &info->gpu_cc_minor,
        &info->gpu_sm_count,
        &info->gpu_vram_mb
    );
}

int pavic_apply_filter(
    const uint8_t* src_rgb,
    uint8_t* dst_rgb,
    int width,
    int height,
    int filter_type,
    int backend_type,
    int num_threads,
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

    const float clamped_intensity = pavic::clamp_f(intensity, 0.0f, 1.0f);
    const int hw_threads = std::max(1, static_cast<int>(std::thread::hardware_concurrency()));
    int threads = num_threads > 0 ? num_threads : hw_threads;
    threads = pavic::clamp_i(threads, 1, 64);

    if (backend_type == BACKEND_CUDA) {
        const int rc = pavic_cuda_apply_filter(
            src_rgb, dst_rgb, width, height, filter_type, clamped_intensity, &metrics
        );
        if (out_metrics) *out_metrics = metrics;
        return rc;
    }

    const FilterTables& tables = get_tables();
    const auto t0 = std::chrono::steady_clock::now();

    if (backend_type == BACKEND_SEQUENTIAL) {
        metrics.threads_used = 1;
        process_row_range(src_rgb, dst_rgb, width, height, 0, height, filter_type, clamped_intensity);
    } else if (backend_type == BACKEND_OPENMP) {
        metrics.threads_used = threads;
        #pragma omp parallel for schedule(static) num_threads(threads)
        for (int y = 0; y < height; ++y) {
            process_row(src_rgb, dst_rgb, width, height, y, filter_type, clamped_intensity, tables);
        }
    } else if (backend_type == BACKEND_MULTITHREAD) {
        metrics.threads_used = threads;
        get_thread_pool().dispatch(
            src_rgb, dst_rgb, width, height, filter_type, clamped_intensity, threads
        );
    } else {
        metrics.status_code = -2;
        if (out_metrics) *out_metrics = metrics;
        return -2;
    }

    const auto t1 = std::chrono::steady_clock::now();
    const double elapsed_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    metrics.total_ms = elapsed_ms;
    metrics.kernel_ms = elapsed_ms;
    metrics.h2d_ms = 0.0;
    metrics.d2h_ms = 0.0;
    metrics.status_code = 0;

    if (out_metrics) *out_metrics = metrics;
    return 0;
}

}  // extern "C"
