// Standalone Windows GUI host. Loads the private runtime next to this file.
#define WIN32_LEAN_AND_MEAN
#ifndef UNICODE
#define UNICODE
#endif
#include <windows.h>
#include <wchar.h>
#include <shellapi.h>

typedef int (*PythonMain)(int, wchar_t **);

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE old, PWSTR cmd, int show) {
    static wchar_t path[32768];
    DWORD count = GetModuleFileNameW(NULL, path, 32768);
    if (!count || count > 32660) return 2;
    wchar_t *slash = wcsrchr(path, L'\\');
    if (!slash) return 2;
    *slash = 0;
    if (!SetCurrentDirectoryW(path)) return 3;
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    wcscat(path,L"\\runtime");
    if (!AddDllDirectory(path)) return 4;
    wcscat(path,L"\\python312.dll");
    HMODULE lib=LoadLibraryExW(path,NULL,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    PythonMain run=lib?(PythonMain)GetProcAddress(lib,"Py_Main"):NULL;
    int argc=0;
    wchar_t **args=CommandLineToArgvW(GetCommandLineW(), &argc);
    int test=argc==2 && (!wcscmp(args[1], L"--self-test") || !wcscmp(args[1], L"--gui-test"));
    int code=5;
    if (run && args) {
        wchar_t *python[]={args[0],L"-I",L"-B",L"-X",L"utf8",L"-m",L"xiangyin",test?args[1]:NULL,NULL};
        code=run(test?8:7,python);
    }
    if (args) LocalFree(args);
    if(code && !test) MessageBoxW(NULL,L"请先将整个 ZIP 解压到本地文件夹，再运行乡音输入。若系统缺少运行库，请安装微软 Visual C++ 2015–2022 x64 运行库。",L"乡音输入 · 启动失败",MB_OK|MB_ICONERROR);
    return code;
}
