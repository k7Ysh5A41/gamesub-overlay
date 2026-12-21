// Stand in for Vodka's LoadLibraryW and GameSub's short-lived launcher.
// The build creates a private test directory, never use an actual installation.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

#define CHECK(e) do { if (!(e)) { fprintf(stderr, "line %d: %s (Win32 %lu)\n", __LINE__, #e, GetLastError()); ExitProcess(1); } } while (0)

static HANDLE spawn(const WCHAR *exe, WCHAR *command)
{
    PROCESS_INFORMATION pi;
    STARTUPINFOW si = {0};
    si.cb = sizeof si;
    CHECK(CreateProcessW(exe, command, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi));
    CloseHandle(pi.hThread);
    return pi.hProcess;
}

int wmain(int argc, WCHAR **argv)
{
    WCHAR name[128];
    if (argc > 1 && !wcscmp(argv[1], L"host")) {
        CHECK(GetEnvironmentVariableW(L"GS_STOP", name, 128));
        HANDLE stop = OpenEventW(SYNCHRONIZE, FALSE, name);
        CHECK(stop && LoadLibraryW(L"mods\\GameSubVodka.dll"));
        CHECK(WaitForSingleObject(stop, 30000) == WAIT_OBJECT_0);
        return 0;
    }
    if (argc > 1 && !wcscmp(argv[1], L"worker")) {
        CHECK(GetEnvironmentVariableW(L"GS_ALIVE", name, 128));
        HANDLE alive = OpenEventW(EVENT_MODIFY_STATE, FALSE, name);
        CHECK(alive && SetEvent(alive));
        Sleep(30000); // keep this handle alive while running
        return 0;
    }
    WCHAR self[1024];
    CHECK(GetModuleFileNameW(NULL, self, 1024));
    if (!_wcsicmp(wcsrchr(self, L'\\') + 1, L"GameSubOverlay.exe")) {
        WCHAR arg[] = L"game worker";
        CloseHandle(spawn(L".\\GameSubOverlay.exe", arg));
        return 0;
    }
    CHECK(GetFileAttributesW(L"mods\\GameSubVodka.dll") != INVALID_FILE_ATTRIBUTES);
    CHECK(GetFileAttributesW(L"test-only.marker") != INVALID_FILE_ATTRIBUTES);
    CHECK(CopyFileW(self, L"vodka.exe", FALSE));
    CHECK(CopyFileW(self, L"GameSubOverlay\\GameSubOverlay.exe", FALSE));
    swprintf(name, 128, L"gs-stop-%lu", GetCurrentProcessId());
    CHECK(SetEnvironmentVariableW(L"GS_STOP", name));
    HANDLE stop = CreateEventW(NULL, TRUE, FALSE, name);
    CHECK(stop);
    swprintf(name, 128, L"gs-alive-%lu", GetCurrentProcessId());
    CHECK(SetEnvironmentVariableW(L"GS_ALIVE", name));
    for (int crash = 0; crash < 2; ++crash) {
        if (crash) {
            WCHAR path[1200];
            CHECK(GetFullPathNameW(L"Custom \u5b57\u5e55\\GameSubOverlay.exe", 1200, path, NULL));
            CHECK(MoveFileExW(L"GameSubOverlay\\GameSubOverlay.exe", path, MOVEFILE_REPLACE_EXISTING));
            FILE *f = fopen("mods/GameSubVodka.path.txt", "wb");
            CHECK(f);
            char utf8[4096];
            CHECK(WideCharToMultiByte(CP_UTF8, 0, path, -1, utf8, sizeof utf8, NULL, NULL));
            fprintf(f, "\xef\xbb\xbf\"%s\"\r\n", utf8);
            fclose(f);
        }
        ResetEvent(stop);
        HANDLE alive = CreateEventW(NULL, TRUE, FALSE, name);
        WCHAR cmd[] = L"vodka.exe host";
        HANDLE host = spawn(L".\\vodka.exe", cmd);
        CHECK(WaitForSingleObject(alive, 5000) == WAIT_OBJECT_0);
        CloseHandle(alive);
        Sleep(150);
        HANDLE probe = OpenEventW(SYNCHRONIZE, FALSE, name);
        CHECK(probe);
        CloseHandle(probe);
        if (crash) CHECK(TerminateProcess(host, 2));
        else CHECK(SetEvent(stop));
        CHECK(WaitForSingleObject(host, 5000) == WAIT_OBJECT_0);
        CloseHandle(host);
        for (int i = 0; i < 100; ++i) {
            probe = OpenEventW(SYNCHRONIZE, FALSE, name);
            if (!probe) break;
            CloseHandle(probe);
            Sleep(25);
        }
        CHECK(!probe);
        puts(crash ? "Forced exit and custom path OK" : "Normal exit and default path OK");
    }
    CHECK(DeleteFileW(L"mods\\GameSubVodka.path.txt"));
    return 0;
}
