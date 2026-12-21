// WASAPI process loopback (Windows build 20348+). All audio objects live on
// the calling capture thread. The UI can cancel even during async activation.
#include <windows.h>
#include <audioclient.h>
#include <audioclientactivationparams.h>
#include <mmdeviceapi.h>
#include <wrl.h>
#include <wrl/wrappers/corewrappers.h>

namespace {
using namespace Microsoft::WRL;
using Wrappers::Event;
using Push = int (*)(const BYTE* pcm, UINT32 frames, UINT64 playout_us, int discontinuity);

class Activation final : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                            IActivateAudioInterfaceCompletionHandler, FtmBase> {
public:
    Event done{CreateEventW(nullptr, FALSE, FALSE, nullptr)};
    HRESULT result = E_PENDING;
    ComPtr<IAudioClient> client;

    STDMETHODIMP ActivateCompleted(IActivateAudioInterfaceAsyncOperation* op) override {
        ComPtr<IUnknown> object;
        HRESULT activated = E_FAIL;
        result = op->GetActivateResult(&activated, &object);
        if (SUCCEEDED(result)) result = activated;
        if (SUCCEEDED(result)) result = object.As(&client);
        SetEvent(done.Get());
        return S_OK;
    }
};

HRESULT run(DWORD pid, HANDLE stop, Push push) {
    auto activation = Make<Activation>();
    if (!activation || !activation->done.IsValid()) return E_OUTOFMEMORY;
    AUDIOCLIENT_ACTIVATION_PARAMS params{};
    params.ActivationType = AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK;
    params.ProcessLoopbackParams.TargetProcessId = pid;
    params.ProcessLoopbackParams.ProcessLoopbackMode = PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE;
    PROPVARIANT input{};
    input.vt = VT_BLOB;
    input.blob = {sizeof(params), reinterpret_cast<BYTE*>(&params)};
    ComPtr<IActivateAudioInterfaceAsyncOperation> operation;
    HRESULT hr = ActivateAudioInterfaceAsync(VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK, __uuidof(IAudioClient),
                                             &input, activation.Get(), &operation);
    if (FAILED(hr)) return hr;
    HANDLE events[] = {stop, activation->done.Get()};
    DWORD wait = WaitForMultipleObjects(2, events, FALSE, 10000);
    if (wait == WAIT_OBJECT_0) return S_OK;
    if (wait == WAIT_TIMEOUT) return HRESULT_FROM_WIN32(ERROR_TIMEOUT);
    if (wait != WAIT_OBJECT_0 + 1) return HRESULT_FROM_WIN32(GetLastError());
    if (FAILED(activation->result)) return activation->result;

    // The virtual endpoint has no physical mix format. Request signed 16-bit stereo.
    auto client = activation->client;
    WAVEFORMATEX format{WAVE_FORMAT_PCM, 2, 48000, 48000 * 4, 4, 16, 0};
    hr = client->Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_LOOPBACK |
                            AUDCLNT_STREAMFLAGS_EVENTCALLBACK | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM,
                            200000, 0, &format, nullptr);
    if (FAILED(hr)) return hr;
    Event ready{CreateEventW(nullptr, FALSE, FALSE, nullptr)};
    if (!ready.IsValid()) return HRESULT_FROM_WIN32(GetLastError());
    hr = client->SetEventHandle(ready.Get());
    if (FAILED(hr)) return hr;
    ComPtr<IAudioCaptureClient> capture;
    hr = client->GetService(IID_PPV_ARGS(&capture));
    if (FAILED(hr)) return hr;
    hr = client->Start();
    if (FAILED(hr)) return hr;
    if (!push(nullptr, 0, 0, 0)) return E_ABORT;  // started, even without a rendering stream
    events[1] = ready.Get();
    for (;;) {
        wait = WaitForMultipleObjects(2, events, FALSE, INFINITE);
        if (wait == WAIT_OBJECT_0) break;
        if (wait != WAIT_OBJECT_0 + 1) return HRESULT_FROM_WIN32(GetLastError());
        for (;;) {
            BYTE* data = nullptr;
            UINT32 frames = 0;
            DWORD flags = 0;
            UINT64 qpc = 0;
            hr = capture->GetBuffer(&data, &frames, &flags, nullptr, &qpc);
            if (FAILED(hr)) return hr;
            if (hr == AUDCLNT_S_BUFFER_EMPTY) break;
            // Data is valid only until ReleaseBuffer. QPC units here are 100 ns.
            int keep = push(flags & AUDCLNT_BUFFERFLAGS_SILENT ? nullptr : data, frames,
                            flags & AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR ? 0 : qpc / 10,
                            flags & AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY);
            hr = capture->ReleaseBuffer(frames);
            if (FAILED(hr)) return hr;
            if (!keep) return E_ABORT;
            if (WaitForSingleObject(stop, 0) == WAIT_OBJECT_0) break;
        }
    }
    return client->Stop();
}
}  // namespace

extern "C" __declspec(dllexport) HRESULT capture_process(DWORD pid, HANDLE stop, Push push) {
    if (!pid || !stop || !push) return E_INVALIDARG;
    HRESULT hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if (FAILED(hr)) return hr;
    hr = run(pid, stop, push);
    CoUninitialize();
    return hr;
}
