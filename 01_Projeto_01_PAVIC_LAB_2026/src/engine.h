#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    FILTER_NONE = 0,
    FILTER_GRAYSCALE = 1,
    FILTER_INVERT = 2,
    FILTER_SEPIA = 3,
    FILTER_SOBEL = 4,
    FILTER_SHARPEN = 5,
    FILTER_EMBOSS = 6,
    FILTER_GAUSSIAN_BLUR = 7,
    FILTER_BILATERAL = 8
} FilterType;

typedef enum {
    BACKEND_SEQUENTIAL = 0,
    BACKEND_OPENMP = 1,
    BACKEND_MULTITHREAD = 2,
    BACKEND_CUDA = 3
} BackendType;

typedef struct {
    double total_ms;
    double kernel_ms;
    double h2d_ms;
    double d2h_ms;
    int threads_used;
    int status_code;
} ExecutionMetrics;

typedef struct {
    char cpu_model[128];
    int cpu_threads;
    int omp_max_threads;
    int cuda_available;
    char gpu_name[128];
    int gpu_cc_major;
    int gpu_cc_minor;
    int gpu_sm_count;
    double gpu_vram_mb;
} HardwareInfo;

void pavic_get_hardware_info(HardwareInfo* info);
int pavic_cuda_warmup(void);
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
);
void pavic_cuda_cleanup(void);

int pavic_cam_open(const char* device_path, int width, int height);
int pavic_cam_get_size(int handle, int* out_w, int* out_h);
int pavic_cam_read_rgb(int handle, uint8_t* dst_rgb, int* out_w, int* out_h, int timeout_ms);
void pavic_cam_close(int handle);
void pavic_cam_synthetic_frame(uint8_t* dst_rgb, int width, int height, double time_sec);

#ifdef __cplusplus
}
#endif
