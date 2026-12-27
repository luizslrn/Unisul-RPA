// O processo da interface é este executável. Só a preparação usa cmd.exe.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>
#include <stdexcept>

namespace fs = std::filesystem;
using std::wstring;

#ifdef ROBOT
const wchar_t produto[] = L"Robot";
#else
const wchar_t produto[] = L"Studio";
#endif

struct Handle {
    HANDLE h;
    explicit Handle(HANDLE value) : h(value) {
        if (!h || h == INVALID_HANDLE_VALUE) throw std::runtime_error("handle");
    }
    ~Handle() { CloseHandle(h); }
    Handle(const Handle&) = delete;
};

struct Temporario {
    wchar_t nome[MAX_PATH]{};
    Temporario() {
        wchar_t pasta[MAX_PATH];
        DWORD n = GetTempPathW(MAX_PATH, pasta);
        if (!n || n >= MAX_PATH || !GetTempFileNameW(pasta, L"URP", 0, nome))
            throw std::runtime_error("temp");
    }
    ~Temporario() { DeleteFileW(nome); }
};

static INT_PTR CALLBACK progresso(HWND, UINT msg, WPARAM, LPARAM) {
    return msg == WM_CLOSE;
}

static void preparar(HINSTANCE instancia, const fs::path& log, bool silencioso) {
    SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
    Handle saida(CreateFileW(log.c_str(), GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa,
                             CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr));
    Handle entrada(CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                               &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr));
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = si.hStdError = saida.h;
    si.hStdInput = entrada.h;
    PROCESS_INFORMATION pi{};
    wchar_t sistema[MAX_PATH];
    UINT n = GetSystemDirectoryW(sistema, MAX_PATH);
    if (!n || n >= MAX_PATH) throw std::runtime_error("system");
    auto cmd = fs::path(sistema) / L"cmd.exe";
    wchar_t args[] = L"cmd.exe /d /c .\\iniciar.bat --preparar --nativo";
    if (!CreateProcessW(cmd.c_str(), args, nullptr, nullptr, TRUE, CREATE_NO_WINDOW,
                        nullptr, nullptr, &si, &pi)) throw std::runtime_error("cmd");
    Handle processo(pi.hProcess), thread(pi.hThread);
    HWND janela = nullptr;
    if (!silencioso && WaitForSingleObject(processo.h, 700) == WAIT_TIMEOUT) {
        janela = CreateDialogW(instancia, MAKEINTRESOURCEW(101), nullptr, progresso);
        if (janela) ShowWindow(janela, SW_SHOWNORMAL);
    }
    while (MsgWaitForMultipleObjects(1, &processo.h, FALSE, INFINITE, QS_ALLINPUT) == WAIT_OBJECT_0 + 1) {
        MSG mensagem;
        while (PeekMessageW(&mensagem, nullptr, 0, 0, PM_REMOVE)) {
            TranslateMessage(&mensagem);
            DispatchMessageW(&mensagem);
        }
    }
    if (janela) DestroyWindow(janela);
    DWORD codigo;
    if (!GetExitCodeProcess(processo.h, &codigo) || codigo != 0)
        throw std::runtime_error("preparar");
}

static int abrir(HINSTANCE instancia, const fs::path& log, bool teste, bool login) {
    wstring python, dll, base;
    {
        Temporario info;
        if (!SetEnvironmentVariableW(L"UNISUL_RUNTIME_INFO", info.nome))
            throw std::runtime_error("env");
        preparar(instancia, log, teste || login);
        SetEnvironmentVariableW(L"UNISUL_RUNTIME_INFO", nullptr);
        auto tamanho = fs::file_size(info.nome);
        if (!tamanho || tamanho > 200000 || tamanho % 2) throw std::runtime_error("runtime");
        wstring dados(tamanho / 2, 0);
        std::ifstream arquivo(info.nome, std::ios::binary);
        if (!arquivo.read(reinterpret_cast<char*>(dados.data()), tamanho))
            throw std::runtime_error("runtime");
        auto a = dados.find(L'\n'), b = dados.rfind(L'\n');
        if (a == b) throw std::runtime_error("runtime");
        python = dados.substr(0, a);
        dll = dados.substr(a + 1, b - a - 1);
        base = dados.substr(b + 1);
    }
    if (!fs::path(dll).is_absolute() || !fs::is_regular_file(dll))
        throw std::runtime_error("dll");
    // Mesma indicação de ambiente usada pelo launcher do venv do CPython.
    if (!SetEnvironmentVariableW(L"__PYVENV_LAUNCHER__", python.c_str()))
        throw std::runtime_error("venv");
    auto lib = LoadLibraryExW(dll.c_str(), nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if (!lib) throw std::runtime_error("LoadLibrary");
    using PyMain = int (__cdecl *)(int, wchar_t**);
    auto executar = reinterpret_cast<PyMain>(GetProcAddress(lib, "Py_Main"));
    if (!executar) throw std::runtime_error("Py_Main");
    std::vector<wstring> args{python, L"-E", L"-B", L"-m", L"unisul.sistema.nativo",
                              produto, python, base, teste ? L"teste" : login ? L"login" : L"abrir"};
    std::vector<wchar_t*> argv;
    for (auto& arg : args) argv.push_back(arg.data());
    argv.push_back(nullptr);
    return executar(static_cast<int>(args.size()), argv.data());
}

int WINAPI wWinMain(HINSTANCE instancia, HINSTANCE, PWSTR, int) {
    int argc = 0;
    auto args = CommandLineToArgvW(GetCommandLineW(), &argc);
    bool teste = args && argc == 2 && !wcscmp(args[1], L"--verificar");
    bool login = args && argc == 2 && !wcscmp(args[1], L"--robot-login");
    LocalFree(args);
    wstring titulo = wstring(L"Unisul ") + produto;
    fs::path log;
    try {
        wchar_t exe[32768], local[32768];
        DWORD n = GetModuleFileNameW(nullptr, exe, 32768);
        DWORD m = GetEnvironmentVariableW(L"LOCALAPPDATA", local, 32768);
        if (!n || n >= 32768 || !m || m >= 32768) throw std::runtime_error("pasta");
        fs::current_path(fs::path(exe).parent_path());
        log = fs::path(local) / L"Unisul RPA" / L"Logs" / (wstring(produto) + L"-inicio.log");
        fs::create_directories(log.parent_path());
        return abrir(instancia, log, teste, login);
    } catch (const std::exception& erro) {
        if (!teste && !login) {
            wstring msg = L"Falha ao preparar o programa. Confira o Python de 64 bits e a internet.\n"
                          L"Para diagnóstico, execute iniciar.bat na pasta instalada.\n\n";
            msg += log.wstring();
            MessageBoxW(nullptr, msg.c_str(), titulo.c_str(), MB_OK | MB_ICONERROR);
        }
        std::ofstream(log, std::ios::app) << "\nFalha de inicializacao: " << erro.what() << "\n";
        return 1;
    }
}
