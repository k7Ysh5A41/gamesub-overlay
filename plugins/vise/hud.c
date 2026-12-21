// VISE 1.10 HUD plugin. The host owns the render thread and DX12 resources.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <vise.h>

// Keep in sync with gamesub_overlay/vodka_hud.py. One local channel per host.
#define MAGIC 0x31485347u
#define MAX_AGE 600u
typedef struct {
    uint32_t magic, sequence, stamp, width, height, fit, drawn;
    uint8_t rgba[2048 * 1024 * 4];
} Frame;

static HANDLE guard, mapping;
static Frame *frame;
static vise_handle_t registration;
static uint32_t canvas[2], width, height, sequence, last_frame, fit;

static void detach(void)
{
    if (frame) UnmapViewOfFile(frame);
    if (mapping) CloseHandle(mapping);
    if (guard) CloseHandle(guard);
    frame = NULL;
    guard = mapping = NULL;
}

static int attach(void)
{
    char name[80];
    snprintf(name, sizeof name, "Local\\GameSubHUD.v1.%lu.frame", GetCurrentProcessId());
    mapping = CreateFileMappingA(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, sizeof(Frame), name);
    if (!mapping || GetLastError() == ERROR_ALREADY_EXISTS) return 0;
    frame = (Frame *)MapViewOfFile(mapping, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Frame));
    if (!frame) return 0;
    frame->magic = MAGIC;
    snprintf(name, sizeof name, "Local\\GameSubHUD.v1.%lu.lock", GetCurrentProcessId());
    guard = CreateMutexA(NULL, FALSE, name);
    return guard && GetLastError() != ERROR_ALREADY_EXISTS;
}

static void release_tiles(const vise_draw_api_v1 *draw)
{
    for (int i = 0; i < 2; ++i) {
        if (canvas[i]) draw->destroy_canvas(draw->ctx, canvas[i]);
        canvas[i] = 0;
    }
    width = height = sequence = 0;
}

// VISE live canvases are limited to 1024x1024. Both halves use the original stride.
static int upload(const vise_draw_api_v1 *draw, uint32_t w, uint32_t h, uint32_t seq)
{
    if (width != w || height != h) release_tiles(draw);
    if (sequence == seq) return 1;
    for (uint32_t x = 0; x < w; x += 1024) {
        const uint32_t tile = min(w - x, 1024u);
        uint32_t *id = &canvas[x / 1024];
        if (!*id) *id = draw->create_canvas(draw->ctx, tile, h);
        if (!*id || !draw->update_canvas(draw->ctx, *id, frame->rgba + 4 * x,
                                         4 * (w * h - x), 4 * w)) {
            release_tiles(draw);
            return 0;
        }
    }
    width = w;
    height = h;
    sequence = seq;
    return 1;
}

static int paint(const vise_draw_api_v1 *draw)
{
    float w = draw->viewport_width, h = draw->viewport_height;
    if (fit) {
        w = min(w, h * (16.0f / 9.0f));
        h = min(h, w * (9.0f / 16.0f));
    }
    const float left = (draw->viewport_width - w) * .5f;
    const float top = (draw->viewport_height - h) * .5f;
    for (uint32_t x = 0; x < width; x += 1024) {
        float a = w * x / width, b = w * min(width, x + 1024) / width;
        if (!draw->draw_canvas(draw->ctx, canvas[x / 1024], left + a, top, b - a, h, 1, 1, 1, 1))
            return 0;
    }
    return 1;
}

static void VISE_CALL render(void *user, const vise_draw_api_v1 *draw)
{
    (void)user;
    if (!draw || draw->size < offsetof(vise_draw_api_v1, destroy_canvas) + sizeof(draw->destroy_canvas)
        || !draw->create_canvas || !draw->update_canvas || !draw->draw_canvas || !draw->destroy_canvas)
        return;
    // Never wait for the publisher. Reuse the last textures while a frame
    // is being copied and expire them if GameSub exits.
    DWORD lock = WaitForSingleObject(guard, 0);
    DWORD now = GetTickCount();
    if (lock == WAIT_TIMEOUT) {
        if (sequence && now - last_frame < MAX_AGE) paint(draw);
        return;
    }
    if (lock != WAIT_OBJECT_0 && lock != WAIT_ABANDONED) return;
    uint32_t w = frame->width, h = frame->height, seq = frame->sequence;
    if (lock == WAIT_ABANDONED || frame->magic != MAGIC || !seq ||
        !w || w > 2048 || !h || h > 1024 || now - frame->stamp >= MAX_AGE) {
        if (lock == WAIT_ABANDONED) frame->sequence = 0;
        frame->drawn = sequence = 0;
        if (width && now - last_frame > 3000) release_tiles(draw);
    } else if (upload(draw, w, h, seq)) {
        fit = frame->fit;
        last_frame = frame->stamp;
        if (paint(draw)) frame->drawn = now;
        else {
            frame->drawn = 0;
            release_tiles(draw);
        }
    } else {
        frame->drawn = 0;
    }
    ReleaseMutex(guard);
}

VISE_PLUGIN_ENTRY(const vise_host_api_v1 *host, vise_plugin_info_v1 *info)
{
    if (!vise_host_compatible(host) || !host->register_hud || !host->unregister_hud ||
        !info) return VISE_ERR_ABI_MISMATCH;
    static const vise_plugin_info_v1 meta = {
        sizeof(meta), VISE_ABI_MAJOR, VISE_ABI_MINOR,
        {"GameSubHUD", 10}, {"0.1.0", 5}, {"GameSub Overlay", 15}
    };
    *info = meta;
    if (!attach()) {
        detach();
        return VISE_ERR_UNAVAILABLE;
    }
    vise_status_t status = host->register_hud(host->ctx, render, NULL, &registration);
    if (status != VISE_OK) detach();
    return status;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1 *host)
{
    if (vise_handle_valid(registration)) host->unregister_hud(host->ctx, registration);
    // The draw table is borrowed only during render. VISE owns the remaining
    // textures and releases them with its renderer.
    detach();
}
