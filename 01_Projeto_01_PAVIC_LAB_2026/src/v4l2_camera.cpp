#include "engine.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstring>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <mutex>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/select.h>
#include <unistd.h>
#include <vector>

namespace {

constexpr int MAX_CAMS = 8;
constexpr int NUM_MMAP_BUFS = 4;

struct MmapBuffer {
    void* start = MAP_FAILED;
    size_t length = 0;
};

struct CamSlot {
    bool in_use = false;
    int fd = -1;
    int width = 0;
    int height = 0;
    int bytesperline = 0;
    uint32_t pixfmt = 0;
    bool streaming = false;
    std::vector<MmapBuffer> buffers;
};

std::mutex g_cam_mutex;
CamSlot g_cams[MAX_CAMS];

int xioctl(int fd, unsigned long request, void* arg) {
    int r = 0;
    do {
        r = ioctl(fd, request, arg);
    } while (r == -1 && errno == EINTR);
    return r;
}

inline uint8_t clamp_byte(int v) {
    if (v < 0) return 0;
    if (v > 255) return 255;
    return static_cast<uint8_t>(v);
}

void yuyv_to_rgb24(const uint8_t* yuyv, int width, int height, int stride, uint8_t* dst) {
    const int min_stride = width * 2;
    const int row_stride = stride >= min_stride ? stride : min_stride;

    for (int y = 0; y < height; ++y) {
        const uint8_t* src_row = yuyv + y * row_stride;
        uint8_t* dst_row = dst + y * width * 3;
        for (int x = 0; x < width; x += 2) {
            const int s = x * 2;
            const int y0 = static_cast<int>(src_row[s]) - 16;
            const int u  = static_cast<int>(src_row[s + 1]) - 128;
            const int y1 = static_cast<int>(src_row[s + 2]) - 16;
            const int v  = static_cast<int>(src_row[s + 3]) - 128;

            const int c0 = 298 * (y0 < 0 ? 0 : y0);
            const int c1 = 298 * (y1 < 0 ? 0 : y1);
            const int r_off = 409 * v + 128;
            const int g_off = -100 * u - 208 * v + 128;
            const int b_off = 516 * u + 128;

            const int d0 = x * 3;
            dst_row[d0]     = clamp_byte((c0 + r_off) >> 8);
            dst_row[d0 + 1] = clamp_byte((c0 + g_off) >> 8);
            dst_row[d0 + 2] = clamp_byte((c0 + b_off) >> 8);

            if (x + 1 < width) {
                dst_row[d0 + 3] = clamp_byte((c1 + r_off) >> 8);
                dst_row[d0 + 4] = clamp_byte((c1 + g_off) >> 8);
                dst_row[d0 + 5] = clamp_byte((c1 + b_off) >> 8);
            }
        }
    }
}

void release_slot_locked(CamSlot& slot) {
    if (slot.streaming && slot.fd >= 0) {
        enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        xioctl(slot.fd, VIDIOC_STREAMOFF, &type);
        slot.streaming = false;
    }
    for (auto& buf : slot.buffers) {
        if (buf.start != MAP_FAILED && buf.start != nullptr) {
            munmap(buf.start, buf.length);
        }
    }
    slot.buffers.clear();
    if (slot.fd >= 0) {
        close(slot.fd);
        slot.fd = -1;
    }
    slot.width = 0;
    slot.height = 0;
    slot.bytesperline = 0;
    slot.pixfmt = 0;
    slot.in_use = false;
}

}  // namespace

extern "C" {

int pavic_cam_open(const char* device_path, int width, int height) {
    if (!device_path) return -1;
    const int req_w = width > 0 ? width : 640;
    const int req_h = height > 0 ? height : 480;

    std::lock_guard<std::mutex> lock(g_cam_mutex);
    int handle = -1;
    for (int i = 0; i < MAX_CAMS; ++i) {
        if (!g_cams[i].in_use) {
            handle = i;
            break;
        }
    }
    if (handle < 0) return -2;

    CamSlot& slot = g_cams[handle];
    slot.in_use = true;
    slot.fd = open(device_path, O_RDWR | O_NONBLOCK, 0);
    if (slot.fd < 0) {
        release_slot_locked(slot);
        return -3;
    }

    struct v4l2_capability cap{};
    if (xioctl(slot.fd, VIDIOC_QUERYCAP, &cap) == -1) {
        release_slot_locked(slot);
        return -4;
    }
    if (!(cap.capabilities & V4L2_CAP_VIDEO_CAPTURE) || !(cap.capabilities & V4L2_CAP_STREAMING)) {
        release_slot_locked(slot);
        return -5;
    }

    struct v4l2_format fmt{};
    fmt.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    fmt.fmt.pix.width = static_cast<uint32_t>(req_w);
    fmt.fmt.pix.height = static_cast<uint32_t>(req_h);
    fmt.fmt.pix.pixelformat = V4L2_PIX_FMT_YUYV;
    fmt.fmt.pix.field = V4L2_FIELD_ANY;

    if (xioctl(slot.fd, VIDIOC_S_FMT, &fmt) == -1) {
        release_slot_locked(slot);
        return -6;
    }

    if (fmt.fmt.pix.pixelformat != V4L2_PIX_FMT_YUYV) {
        release_slot_locked(slot);
        return -7;
    }

    slot.width = static_cast<int>(fmt.fmt.pix.width);
    slot.height = static_cast<int>(fmt.fmt.pix.height);
    slot.bytesperline = static_cast<int>(fmt.fmt.pix.bytesperline);
    slot.pixfmt = fmt.fmt.pix.pixelformat;

    struct v4l2_requestbuffers req{};
    req.count = NUM_MMAP_BUFS;
    req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    req.memory = V4L2_MEMORY_MMAP;
    if (xioctl(slot.fd, VIDIOC_REQBUFS, &req) == -1 || req.count < 2) {
        release_slot_locked(slot);
        return -8;
    }

    slot.buffers.resize(req.count);
    for (uint32_t i = 0; i < req.count; ++i) {
        struct v4l2_buffer buf{};
        buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        buf.memory = V4L2_MEMORY_MMAP;
        buf.index = i;
        if (xioctl(slot.fd, VIDIOC_QUERYBUF, &buf) == -1) {
            release_slot_locked(slot);
            return -9;
        }
        slot.buffers[i].length = buf.length;
        slot.buffers[i].start = mmap(
            nullptr, buf.length, PROT_READ | PROT_WRITE, MAP_SHARED, slot.fd, buf.m.offset
        );
        if (slot.buffers[i].start == MAP_FAILED) {
            release_slot_locked(slot);
            return -10;
        }
        if (xioctl(slot.fd, VIDIOC_QBUF, &buf) == -1) {
            release_slot_locked(slot);
            return -11;
        }
    }

    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    if (xioctl(slot.fd, VIDIOC_STREAMON, &type) == -1) {
        release_slot_locked(slot);
        return -12;
    }
    slot.streaming = true;
    return handle;
}

int pavic_cam_get_size(int handle, int* out_w, int* out_h) {
    std::lock_guard<std::mutex> lock(g_cam_mutex);
    if (handle < 0 || handle >= MAX_CAMS || !g_cams[handle].in_use) {
        return -1;
    }
    if (out_w) *out_w = g_cams[handle].width;
    if (out_h) *out_h = g_cams[handle].height;
    return 0;
}

int pavic_cam_read_rgb(int handle, uint8_t* dst_rgb, int* out_w, int* out_h, int timeout_ms) {
    if (!dst_rgb) return -1;
    std::lock_guard<std::mutex> lock(g_cam_mutex);
    if (handle < 0 || handle >= MAX_CAMS || !g_cams[handle].in_use) {
        return -2;
    }

    CamSlot& slot = g_cams[handle];
    const int wait_ms = timeout_ms > 0 ? timeout_ms : 1000;

    for (int attempt = 0; attempt < 5; ++attempt) {
        fd_set fds;
        FD_ZERO(&fds);
        FD_SET(slot.fd, &fds);

        struct timeval tv{};
        tv.tv_sec = wait_ms / 1000;
        tv.tv_usec = (wait_ms % 1000) * 1000;

        const int r = select(slot.fd + 1, &fds, nullptr, nullptr, &tv);
        if (r == -1) {
            if (errno == EINTR) continue;
            return -3;
        }
        if (r == 0) {
            return -4;  // timeout
        }

        struct v4l2_buffer buf{};
        buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        buf.memory = V4L2_MEMORY_MMAP;
        if (xioctl(slot.fd, VIDIOC_DQBUF, &buf) == -1) {
            if (errno == EAGAIN) continue;
            return -5;
        }

        const uint8_t* raw = static_cast<const uint8_t*>(slot.buffers[buf.index].start);
        yuyv_to_rgb24(raw, slot.width, slot.height, slot.bytesperline, dst_rgb);
        if (out_w) *out_w = slot.width;
        if (out_h) *out_h = slot.height;

        if (xioctl(slot.fd, VIDIOC_QBUF, &buf) == -1) {
            return -6;
        }
        return 0;
    }

    return -7;
}

void pavic_cam_close(int handle) {
    std::lock_guard<std::mutex> lock(g_cam_mutex);
    if (handle < 0 || handle >= MAX_CAMS || !g_cams[handle].in_use) {
        return;
    }
    release_slot_locked(g_cams[handle]);
}

void pavic_cam_synthetic_frame(uint8_t* dst_rgb, int width, int height, double time_sec) {
    if (!dst_rgb || width <= 0 || height <= 0) return;

    const float cx1 = (0.5f + 0.28f * std::cos(static_cast<float>(time_sec * 1.4))) * width;
    const float cy1 = (0.5f + 0.24f * std::sin(static_cast<float>(time_sec * 1.9))) * height;
    const float r1 = 0.16f * static_cast<float>(std::min(width, height));
    const float r1_sq = r1 * r1;

    const float cx2 = (0.5f - 0.26f * std::sin(static_cast<float>(time_sec * 1.1))) * width;
    const float cy2 = (0.5f + 0.22f * std::cos(static_cast<float>(time_sec * 1.5))) * height;
    const float r2 = 0.11f * static_cast<float>(std::min(width, height));
    const float r2_sq = r2 * r2;

    const float inv_w = 1.0f / static_cast<float>(width);
    const float inv_h = 1.0f / static_cast<float>(height);
    const int phase_x = static_cast<int>(time_sec * 90.0) % 64;

    for (int y = 0; y < height; ++y) {
        const float fy = static_cast<float>(y) * inv_h;
        uint8_t* row = dst_rgb + y * width * 3;
        const bool in_band = (y > height * 7 / 10) && (y < height * 9 / 10);

        for (int x = 0; x < width; ++x) {
            const float fx = static_cast<float>(x) * inv_w;

            // Rich gradient sky + warm horizon + subtle grid lines for edge filters
            float rf = 24.0f + 180.0f * fx * (1.0f - 0.4f * fy);
            float gf = 42.0f + 145.0f * (1.0f - fy) + 45.0f * std::sin(fx * 6.283f + static_cast<float>(time_sec));
            float bf = 90.0f + 150.0f * fy;

            if (((x + phase_x) % 48 == 0) || (y % 48 == 0)) {
                rf *= 0.65f;
                gf *= 0.65f;
                bf = std::min(255.0f, bf + 35.0f);
            }

            if (in_band) {
                const int checker = (((x + phase_x * 2) / 20) + (y / 20)) & 1;
                if (checker) {
                    rf = 235.0f; gf = 238.0f; bf = 245.0f;
                } else {
                    rf = 25.0f; gf = 32.0f; bf = 48.0f;
                }
            }

            // Sphere 1 (amber/orange metallic shading)
            const float dx1 = static_cast<float>(x) - cx1;
            const float dy1 = static_cast<float>(y) - cy1;
            const float d1_sq = dx1 * dx1 + dy1 * dy1;
            if (d1_sq < r1_sq) {
                const float nz = std::sqrt(std::max(0.0f, 1.0f - d1_sq / r1_sq));
                const float light = std::max(0.12f, 0.7f * nz - 0.35f * (dx1 / r1) - 0.35f * (dy1 / r1));
                rf = 255.0f * light;
                gf = 165.0f * light;
                bf = 55.0f * light;
            }

            // Sphere 2 (emerald/cyan)
            const float dx2 = static_cast<float>(x) - cx2;
            const float dy2 = static_cast<float>(y) - cy2;
            const float d2_sq = dx2 * dx2 + dy2 * dy2;
            if (d2_sq < r2_sq) {
                const float nz = std::sqrt(std::max(0.0f, 1.0f - d2_sq / r2_sq));
                const float light = std::max(0.15f, 0.75f * nz - 0.35f * (dx2 / r2) - 0.3f * (dy2 / r2));
                rf = 45.0f * light;
                gf = 235.0f * light;
                bf = 190.0f * light;
            }

            const int i = x * 3;
            row[i]     = clamp_byte(static_cast<int>(rf));
            row[i + 1] = clamp_byte(static_cast<int>(gf));
            row[i + 2] = clamp_byte(static_cast<int>(bf));
        }
    }
}

}  // extern "C"
