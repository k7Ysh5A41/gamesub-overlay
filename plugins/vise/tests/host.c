// Offline VISE HUD host. No game, renderer or installed VISE runtime required.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include <vise.h>

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "line %d: %s\n", __LINE__, #expr); ExitProcess(1); } } while (0)

static vise_hud_fn callback;
static uint32_t widths[3], heights[3], created, uploads, draws, destroyed;
static float left[3], span[3], top_y, span_y;
static uint8_t first[3], last[3];
static int transparent, visible;

static vise_status_t VISE_CALL subscribe(void *ctx, vise_hud_fn fn, void *user, vise_handle_t *out)
{
    CHECK(!callback && !user);
    callback = fn;
    out->id = 1;
    return VISE_OK;
}

static vise_status_t VISE_CALL unsubscribe(void *ctx, vise_handle_t handle)
{
    CHECK(handle.id == 1);
    callback = NULL;
    return VISE_OK;
}

static uint32_t VISE_CALL create(void *ctx, uint32_t w, uint32_t h)
{
    CHECK(w && w <= 1024 && h && h <= 1024);
    for (int i = 1; i <= 2; ++i) if (!widths[i]) {
        widths[i] = w;
        heights[i] = h;
        created++;
        return i;
    }
    return 0;
}

static int32_t VISE_CALL update(void *ctx, uint32_t id, const uint8_t *data, size_t bytes, uint32_t stride)
{
    CHECK(id && id <= 2 && widths[id] && stride >= widths[id] * 4);
    size_t required = (heights[id] - 1) * stride + 4 * widths[id];
    CHECK(bytes >= required);
    first[id] = data[0];
    last[id] = data[required - 1];
    for (uint32_t y = 0; y < heights[id]; ++y) {
        for (uint32_t x = 0; x < widths[id]; ++x) {
            uint8_t alpha = data[y * stride + 4 * x + 3];
            if (alpha == 0) transparent = 1;
            if (alpha > 128) visible = 1;
        }
    }
    uploads++;
    return 1;
}

static int32_t VISE_CALL paint(void *ctx, uint32_t id, float x, float y, float w, float h,
                               float r, float g, float b, float a)
{
    CHECK(id && id <= 2 && widths[id] && r == 1 && g == 1 && b == 1 && a == 1);
    left[id] = x;
    span[id] = w;
    top_y = y;
    span_y = h;
    draws++;
    return 1;
}

static void VISE_CALL destroy(void *ctx, uint32_t id)
{
    CHECK(id && id <= 2 && widths[id]);
    widths[id] = 0;
    destroyed++;
}

int wmain(int argc, wchar_t **argv)
{
    HMODULE plugin = LoadLibraryW(L"GameSubHUD.asi");
    CHECK(plugin);
    vise_plugin_entry_fn init = (vise_plugin_entry_fn)GetProcAddress(plugin, "vise_plugin_init");
    vise_plugin_shutdown_fn stop = (vise_plugin_shutdown_fn)GetProcAddress(plugin, "vise_plugin_shutdown");
    CHECK(init && stop);
    vise_host_api_v1 host = {0};
    host.size = sizeof(host);
    host.abi_major = VISE_ABI_MAJOR;
    host.register_hud = subscribe;
    host.unregister_hud = unsubscribe;
    vise_plugin_info_v1 info = {0};
    CHECK(init(&host, &info) == VISE_ERR_ABI_MISMATCH);
    host.abi_minor = VISE_ABI_MINOR;
    CHECK(init(&host, &info) == VISE_OK && callback);
    vise_draw_api_v1 draw = {0};
    draw.size = sizeof(draw);
    draw.viewport_width = 2560;
    draw.viewport_height = 1080;
    draw.create_canvas = create;
    draw.update_canvas = update;
    draw.draw_canvas = paint;
    draw.destroy_canvas = destroy;
    if (argc == 2) {
        int qml = wcscmp(argv[1], L"--qml") == 0;
        CHECK(qml || wcscmp(argv[1], L"--live") == 0);
        printf("%lu\n", GetCurrentProcessId());
        fflush(stdout);
        for (int i = 0; i < 1000 && (!draws || (qml && !visible)); ++i) {
            callback(NULL, &draw);
            Sleep(10);
        }
        if (qml) {
            CHECK(draws >= 2 && visible && transparent);
            for (int i = 0; i < 150; ++i) {
                callback(NULL, &draw);
                Sleep(10);
            }
        } else {
            CHECK(draws == 2 && first[1] == 11 && first[2] == 33 && last[2] == 77);
            Sleep(200);
        }
    } else {
        char name[80];
        snprintf(name, sizeof name, "Local\\GameSubHUD.v1.%lu.frame", GetCurrentProcessId());
        HANDLE mapping = OpenFileMappingA(FILE_MAP_ALL_ACCESS, FALSE, name);
        CHECK(mapping);
        uint32_t *f = (uint32_t *)MapViewOfFile(mapping, FILE_MAP_ALL_ACCESS, 0, 0, 0);
        CHECK(f && f[0] == 0x31485347u);
        callback(NULL, &draw);
        CHECK(draws == 0);
        f[1] = 1; f[2] = GetTickCount(); f[3] = 1820; f[4] = 1024; f[5] = 1;
        uint8_t *rgba = (uint8_t *)(f + 7);
        rgba[0] = 11; rgba[1024 * 4] = 33; rgba[1820 * 1024 * 4 - 1] = 77;
        callback(NULL, &draw);
        CHECK(f[6] && draws == 2 && uploads == 2 && first[1] == 11 && first[2] == 33 && last[2] == 77);
        CHECK(left[1] == 320 && fabsf(left[2] - left[1] - span[1]) < .01f);
        CHECK(fabsf(left[2] + span[2] - 2240) < .01f && top_y == 0 && span_y == 1080);
        callback(NULL, &draw);
        CHECK(draws == 4 && uploads == 2);
        f[1]++; f[3] = 640; f[4] = 480; f[5] = 0;
        callback(NULL, &draw);
        CHECK(destroyed == 2 && draws == 5 && span[1] == 2560 && left[1] == 0);
        f[3] = 2049;
        callback(NULL, &draw);
        CHECK(draws == 5 && f[6] == 0);
        f[3] = 640; f[2] = GetTickCount() - 700;
        callback(NULL, &draw);
        CHECK(draws == 5 && f[6] == 0);
        f[2] = GetTickCount(); f[1] = 0;
        callback(NULL, &draw);
        CHECK(draws == 5 && f[6] == 0);
        UnmapViewOfFile(f);
        CloseHandle(mapping);
    }
    stop(&host);
    CHECK(!callback);
    FreeLibrary(plugin);
    puts("GameSubHUD offline host OK");
    return 0;
}
