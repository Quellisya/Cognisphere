import ctypes
from pathlib import Path
import re


def codex_package():
    """Current user's registered package, even when AppX cmdlets deny access."""
    kernel = ctypes.WinDLL("kernel32")
    family = "OpenAI.Codex_2p2nqsd0c76g0"
    n, size = ctypes.c_ulong(), ctypes.c_ulong()
    ref = ctypes.byref
    error = kernel.GetPackagesByPackageFamily(family, ref(n), None, ref(size), None)
    if not error and not n.value:
        return None
    if error != 122 or not 0 < n.value <= 32 or not 0 < size.value <= 32768:
        raise OSError("package enumeration")
    names = (ctypes.c_wchar_p * n.value)()
    buffer = ctypes.create_unicode_buffer(size.value)
    if kernel.GetPackagesByPackageFamily(family, ref(n), names, ref(size), buffer):
        raise OSError("package changed")
    candidates = []
    for name in names[:n.value]:
        match = re.fullmatch(r"OpenAI\.Codex_([0-9]+(?:\.[0-9]+){3})_(?:x64|arm64)__2p2nqsd0c76g0", name)
        if match:
            candidates.append((name, match[1]))
    if len(candidates) != 1:
        raise OSError("ambiguous package")
    name, version = candidates[0]
    size.value = 32768
    root = ctypes.create_unicode_buffer(size.value)
    if kernel.GetPackagePathByFullName(name, ref(size), root):
        raise OSError("package path")
    directory = Path(root.value)
    if directory.name != name or directory.parent.name != "WindowsApps" or not directory.is_absolute():
        raise OSError("unsupported package location")
    return directory / "app" / "resources" / "codex.exe", version


def container(name, create=False, *, disposable=False):
    """Use Windows' own per-user container directory, never a supplied profile."""
    from ctypes import wintypes as w
    import cli_process as process

    userenv = process._userenv
    sid = w.LPVOID()
    created = False
    if create:
        result = userenv.CreateAppContainerProfile(name, name, name, None, 0, ctypes.byref(sid))
        created = result == 0
        if result and (disposable or result != -2147024713):  # HRESULT_FROM_WIN32(ERROR_ALREADY_EXISTS)
            raise OSError(f"CreateAppContainerProfile {result & 0xffffffff:08x}")
    if not sid.value and userenv.DeriveAppContainerSidFromAppContainerName(name, ctypes.byref(sid)):
        raise OSError("container_sid")
    text, folder = w.LPWSTR(), w.LPWSTR()
    try:
        process._check(process._advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)))
        if userenv.GetAppContainerFolderPath(text, ctypes.byref(folder)) or not folder.value:
            raise OSError("container_folder")
        boundary = process.WindowsAppContainer(text.value)
        boundary.verify()
        return boundary, process._directory(Path(folder.value))
    except BaseException:
        if created and disposable and userenv.DeleteAppContainerProfile(name):
            raise OSError("container_cleanup_failed")
        raise
    finally:
        if folder:
            process._ole32.CoTaskMemFree(ctypes.cast(folder, w.LPVOID))
        if text:
            process._kernel32.LocalFree(ctypes.cast(text, w.HANDLE))
        ctypes.windll.advapi32.FreeSid(sid)
