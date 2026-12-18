// Native Vodka mod for the standalone Windows GameSub Overlay portable build.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <wchar.h>
#include <stdlib.h>
#include <string.h>

#define CAP 4096
static const WCHAR launcher[] = L"GameSubOverlay.exe";

static BOOL file_exists(const WCHAR *path)
{
    DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

static BOOL split_module(HMODULE module, WCHAR *path, const WCHAR *expected)
{
    DWORD n = GetModuleFileNameW(module, path, CAP);
    if (!n || n >= CAP) return FALSE;
    WCHAR *sep = wcsrchr(path, L'\\');
    if (!sep || (expected && _wcsicmp(sep + 1, expected))) return FALSE;
    *sep = 0;
    return TRUE;
}

static void report(const WCHAR *folder, const char *status, DWORD error)
{
    WCHAR path[CAP];
    char message[256];
    if (swprintf(path, CAP, L"%ls\\GameSubVodka.log", folder) < 0) return;
    int n = snprintf(message, sizeof message, "GameSubVodka: %s (Win32=%lu)\r\n", status, error);
    if (n <= 0 || (size_t)n >= sizeof message) return;
    OutputDebugStringA(message);
    HANDLE log = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS,
                             FILE_ATTRIBUTE_NORMAL, NULL);
    if (log != INVALID_HANDLE_VALUE) {
        DWORD written;
        WriteFile(log, message, (DWORD)n, &written, NULL);
        CloseHandle(log);
    }
}

// The optional file is a single UTF-8 path, never a command line.
static DWORD resolve_path(const WCHAR *host, const WCHAR *mods, WCHAR *exe)
{
    WCHAR path[CAP];
    if (swprintf(path, CAP, L"%ls\\GameSubVodka.path.txt", mods) < 0)
        return ERROR_FILENAME_EXCED_RANGE;
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) {
        DWORD err = GetLastError();
        if (err != ERROR_FILE_NOT_FOUND) return err;
    } else {
        char buf[CAP * 4];
        DWORD n;
        BOOL ok = ReadFile(f, buf, sizeof buf, &n, NULL);
        DWORD err = ok ? ERROR_SUCCESS : GetLastError();
        CloseHandle(f);
        if (!ok) return err;
        if (n == sizeof buf || memchr(buf, 0, n)) return ERROR_INVALID_DATA;
        buf[n] = 0;
        char *start = buf;
        if (!strncmp(start, "\xef\xbb\xbf", 3)) start += 3;
        start += strspn(start, " \t\r\n");
        char *end = buf + n;
        while (end > start && strchr(" \t\r\n", end[-1])) --end;
        if (end > start) {
            if (end - start >= 2 && *start == '"' && end[-1] == '"') { ++start; --end; }
            *end = 0;
            if (strpbrk(start, "\"\r\n") || !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
                                                                start, -1, exe, CAP))
                return ERROR_INVALID_DATA;
            WCHAR *sep = wcsrchr(exe, L'\\');
            BOOL drive = (exe[0] >= L'A' && exe[0] <= L'Z') || (exe[0] >= L'a' && exe[0] <= L'z');
            if (!sep || _wcsicmp(sep + 1, launcher) || !drive
                || exe[1] != L':' || exe[2] != L'\\') return ERROR_BAD_PATHNAME;
            return ERROR_SUCCESS;
        }
    }
    return swprintf(exe, CAP, L"%ls\\GameSubOverlay\\%ls", host, launcher) < 0
        ? ERROR_FILENAME_EXCED_RANGE : ERROR_SUCCESS;
}

// Avoid GameSub's "already running" dialog. A stale Qt lock alone must not block relaunch.
static BOOL running_manually(void)
{
    WCHAR dir[CAP], path[CAP];
    DWORD n = GetEnvironmentVariableW(L"APPDATA", dir, CAP);
    if (!n || n >= CAP || swprintf(path, CAP, L"%ls\\GameSubOverlay\\instance.lock", dir) < 0)
        return FALSE;
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                           NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) return FALSE;
    char buf[32] = {0};
    BOOL ok = ReadFile(f, buf, sizeof buf - 1, &n, NULL);
    CloseHandle(f);
    if (!ok || !n) return FALSE;
    char *end;
    DWORD pid = strtoul(buf, &end, 10);
    if (!pid || (*end != '\n' && *end != '\r')) return FALSE;
    HANDLE p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, pid);
    if (!p) return FALSE;
    n = CAP;
    ok = WaitForSingleObject(p, 0) == WAIT_TIMEOUT && QueryFullProcessImageNameW(p, 0, path, &n);
    CloseHandle(p);
    if (!ok) return FALSE;
    WCHAR *name = wcsrchr(path, L'\\');
    return name && (!_wcsicmp(name + 1, L"pythonw.exe") || !_wcsicmp(name + 1, L"python.exe"));
}

// Assign the launcher at creation, before it can spawn pythonw and exit.
// Vodka alone holds the non-inheritable job handle. Windows closes it on host
// termination, including crashes. No lookup or termination by process name.
static DWORD start_managed(const WCHAR *exe, const WCHAR *cwd)
{
    WCHAR cmd[CAP + 2];
    if (swprintf(cmd, CAP + 2, L"\"%ls\"", exe) < 0) return ERROR_FILENAME_EXCED_RANGE;
    HANDLE job = CreateJobObjectW(NULL, NULL);
    if (!job) return GetLastError();
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits = {0};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    DWORD err = ERROR_SUCCESS;
    STARTUPINFOEXW si = {0};
    PROCESS_INFORMATION pi = {0};
    SIZE_T size = 0;
    BOOL initialized = FALSE, assigned = FALSE;
    if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof limits)) {
        err = GetLastError();
        goto done;
    }
    InitializeProcThreadAttributeList(NULL, 1, 0, &size);
    si.lpAttributeList = HeapAlloc(GetProcessHeap(), 0, size);
    if (!si.lpAttributeList) {
        err = ERROR_OUTOFMEMORY;
        goto done;
    }
    initialized = InitializeProcThreadAttributeList(si.lpAttributeList, 1, 0, &size);
    if (!initialized || !UpdateProcThreadAttribute(si.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_JOB_LIST,
                                                    &job, sizeof job, NULL, NULL)) {
        err = GetLastError();
        goto done;
    }
    si.StartupInfo.cb = sizeof si;
    if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED,
                        NULL, cwd, &si.StartupInfo, &pi)) {
        err = GetLastError();
        goto done;
    }
    // Some compatibility layers accept JOB_LIST but ignore it.
    if (!IsProcessInJob(pi.hProcess, job, &assigned) ||
        (!assigned && !AssignProcessToJobObject(job, pi.hProcess)) ||
        ResumeThread(pi.hThread) == (DWORD)-1) {
        err = GetLastError();
        TerminateProcess(pi.hProcess, 1);
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
done:
    if (initialized) DeleteProcThreadAttributeList(si.lpAttributeList);
    if (si.lpAttributeList) HeapFree(GetProcessHeap(), 0, si.lpAttributeList);
    if (err) CloseHandle(job);  // on success deliberately held for Vodka's lifetime
    return err;
}

static DWORD WINAPI launch(void *module)
{
    WCHAR host[CAP], mods[CAP], exe[CAP], cwd[CAP];
    if (!split_module(NULL, host, L"vodka.exe") || !split_module((HMODULE)module, mods, NULL))
        return 0;
    if (running_manually()) {
        report(mods, "GameSub already running; existing process left alone", 0);
        return 0;
    }
    DWORD err = resolve_path(host, mods, exe);
    if (err || !file_exists(exe)) {
        report(mods, "Check GameSubOverlay folder or GameSubVodka.path.txt", err ? err : ERROR_FILE_NOT_FOUND);
        return 0;
    }
    memcpy(cwd, exe, (wcslen(exe) + 1) * sizeof(WCHAR));
    *wcsrchr(cwd, L'\\') = 0;
    err = start_managed(exe, cwd);
    report(mods, err ? "Failed to start managed GameSub" : "Started managed GameSub launcher", err);
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        // Vodka keeps native mods loaded until process exit. Never wait under the loader lock.
        HANDLE thread = CreateThread(NULL, 0, launch, module, 0, NULL);
        if (thread) CloseHandle(thread);
    }
    return TRUE;
}
