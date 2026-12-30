"""Pinned Windows CLI launches into a dedicated, host-provisioned AppContainer.

The host provisions the AppContainer, its file and network permissions, the
dedicated CLI profile and the binary pin. The Job controls process lifetime.
POSIX process groups support lifecycle tests only until an OS boundary is wired.
"""

from __future__ import annotations

import hashlib
import os
import re
import signal
import stat
import subprocess
import threading
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path


class ProcessFault(ValueError):
    pass


def _stream_sha256(binary):
    """Hash the already-locked executable without requiring Python 3.11+."""
    value = hashlib.sha256()
    for chunk in iter(lambda: binary.read(1024 * 1024), b""):
        value.update(chunk)
    return value.hexdigest()


def _directory(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir():
        raise ProcessFault("unsafe_directory")
    return path


@contextmanager
def _scratch_directory(root):
    # Python 3.13 mkdir(0700) strips inherited AppContainer ACLs on Windows.
    import secrets
    import shutil
    path = _directory(root) / ("sky-" + secrets.token_hex(16))
    path.mkdir(mode=0o755)
    try:
        yield _directory(path)
    finally:
        shutil.rmtree(path)


def _environment(profile, cwd, supplied, probing):
    profile = _directory(profile)
    if profile == cwd or profile in cwd.parents or cwd in profile.parents:
        raise ProcessFault("unsafe_profile")
    result = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                            "CODEX_HOME", "CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME",
                            "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"), str(profile))
    result.update(TMP=str(cwd), TEMP=str(cwd), TMPDIR=str(cwd), LANG="C.UTF-8")
    if os.name == "nt":
        system_root = _windows_directory()
        result.update(SYSTEMROOT=system_root, WINDIR=system_root,
                      HOMEDRIVE=profile.drive, HOMEPATH=str(profile)[len(profile.drive):])
    if not probing and "SKY_MCP_TOKEN" in supplied:
        result["SKY_MCP_TOKEN"] = supplied["SKY_MCP_TOKEN"]
    return result


@dataclass(frozen=True)
class WindowsAppContainer:
    """Select a child token and an explicit set of Windows capability SIDs."""

    sid: str
    capabilities: tuple[str, ...] = ()

    def verify(self):
        if os.name != "nt" or not re.fullmatch(r"S-1-15-2-(?:\d+-){6}\d+", self.sid):
            raise ProcessFault("isolation_required")
        if (type(self.capabilities) is not tuple or any(
                not re.fullmatch(r"S-1-15-3(?:-\d+)+", sid) for sid in self.capabilities)):
            raise ProcessFault("isolation_required")
        if _appcontainer_sid(_kernel32.GetCurrentProcess()) == self.sid:
            raise ProcessFault("isolation_required")
        _verify_registered_container(self.sid)


@dataclass(frozen=True)
class PinnedProcess:
    executable: Path
    sha256: str
    profile: Path
    boundary: WindowsAppContainer
    scratch: Path | None = None

    def _verify_boundary(self):
        if type(self.boundary) is not WindowsAppContainer:
            raise ProcessFault("isolation_required")
        self.boundary.verify()

    @contextmanager
    def _verified_binary(self):
        path = Path(self.executable)
        if (not path.is_absolute() or path.suffix.lower() != ".exe" or
                not re.fullmatch(r"[a-f0-9]{64}", self.sha256)):
            raise ProcessFault("unsafe_path")
        with _locked_executable(path) as binary:
            if not _is_pe_executable(binary):
                raise ProcessFault("unsafe_path")
            binary.seek(0)
            if _stream_sha256(binary) != self.sha256:
                raise ProcessFault("binary_changed")
            yield path

    def verify(self):
        self._verify_boundary()
        _directory(self.profile)
        with self._verified_binary():
            pass

    @contextmanager
    def __call__(self, argv, cwd, env, *, probing=False):
        if not argv or Path(argv[0]) != Path(self.executable):
            raise ProcessFault("unsafe_path")
        self._verify_boundary()
        cwd = _directory(cwd)
        with ExitStack() as process_scope:
            if self.scratch is not None:
                cwd = process_scope.enter_context(_scratch_directory(self.scratch))
            child_env = _environment(self.profile, cwd, env, probing)
            with self._verified_binary() as executable:
                proc = process_scope.enter_context(
                    _start_tree([str(executable), *argv[1:]], cwd, child_env, probing, self.boundary))
            yield proc


def _is_pe_executable(binary):
    dos_header = binary.read(64)
    if len(dos_header) != 64 or dos_header[:2] != b"MZ":
        return False
    offset = int.from_bytes(dos_header[60:64], "little")
    if offset < 64:
        return False
    binary.seek(offset)
    header = binary.read(26)
    if len(header) != 26 or header[:4] != b"PE\0\0":
        return False
    characteristics = int.from_bytes(header[22:24], "little")
    return (characteristics & 0x2002 == 2 and
            header[24:26] in (b"\x0b\x01", b"\x0b\x02"))


class _ProcessTree:
    def __init__(self, proc, job):
        self._proc, self._job = proc, job
        self._lock = threading.Lock()
        self._killed = False
        self.stdin, self.stdout = proc.stdin, proc.stdout

    def poll(self):
        return self._proc.poll()

    def wait(self, timeout=None):
        return self._proc.wait(timeout=timeout)

    def kill(self):
        with self._lock:
            if self._killed:
                return
            if self._job is not None:
                _check(_kernel32.TerminateJobObject(self._job, 1))
            else:
                try:
                    os.killpg(self._proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            self._killed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc_details):
        try:
            self.kill()
        finally:
            if self._job is not None:
                _close(self._job)
            with self._proc:
                pass


def _start_tree(argv, cwd, env, probing=False, boundary=None):
    if os.name == "nt":
        return _start_windows_tree(argv, cwd, env, probing, boundary)
    options = dict(cwd=cwd, env=env, shell=False, close_fds=True,
                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT if probing else subprocess.DEVNULL)
    return _ProcessTree(subprocess.Popen(argv, start_new_session=True, **options), None)


if os.name == "nt":
    import _winapi
    import ctypes
    import math
    import msvcrt
    from ctypes import wintypes as w

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    _userenv = ctypes.WinDLL("userenv", use_last_error=True)
    _ole32 = ctypes.WinDLL("ole32", use_last_error=True)
    _invalid_handle = ctypes.c_void_p(-1).value
    _CREATE_SUSPENDED = 0x00000004
    _CREATE_UNICODE_ENVIRONMENT = 0x00000400
    _EXTENDED_STARTUPINFO_PRESENT = 0x00080000
    _PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x00020002
    _PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES = 0x00020009

    class _BasicLimits(ctypes.Structure):
        _fields_ = [("per_process_time", ctypes.c_int64), ("per_job_time", ctypes.c_int64),
                    ("flags", w.DWORD), ("min_working_set", ctypes.c_size_t),
                    ("max_working_set", ctypes.c_size_t), ("active_processes", w.DWORD),
                    ("affinity", ctypes.c_size_t), ("priority_class", w.DWORD),
                    ("scheduling_class", w.DWORD)]

    class _ExtendedLimits(ctypes.Structure):
        _fields_ = [("basic", _BasicLimits), ("io_counters", ctypes.c_uint64 * 6),
                    ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                    ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t)]

    class _StartupInfo(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR),
                    ("title", w.LPWSTR), ("x", w.DWORD), ("y", w.DWORD), ("width", w.DWORD),
                    ("height", w.DWORD), ("columns", w.DWORD), ("rows", w.DWORD),
                    ("fill", w.DWORD), ("flags", w.DWORD), ("show", w.WORD),
                    ("reserved_size", w.WORD), ("reserved_bytes", w.LPVOID),
                    ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE)]

    class _StartupInfoEx(ctypes.Structure):
        _fields_ = [("startup", _StartupInfo), ("attributes", w.LPVOID)]

    class _ProcessInformation(ctypes.Structure):
        _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE),
                    ("pid", w.DWORD), ("tid", w.DWORD)]

    class _SidAndAttributes(ctypes.Structure):
        _fields_ = [("sid", w.LPVOID), ("flags", w.DWORD)]

    class _SecurityCapabilities(ctypes.Structure):
        _fields_ = [("appcontainer_sid", w.LPVOID),
                    ("capabilities", ctypes.POINTER(_SidAndAttributes)),
                    ("capability_count", w.DWORD), ("reserved", w.DWORD)]

    def _signature(library, name, result, *args):
        function = getattr(library, name)
        function.restype = result
        function.argtypes = args

    _signature(_kernel32, "CreateJobObjectW", w.HANDLE, w.LPVOID, w.LPCWSTR)
    _signature(_kernel32, "SetInformationJobObject", w.BOOL, w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD)
    _signature(_kernel32, "AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
    _signature(_kernel32, "TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
    _signature(_kernel32, "ResumeThread", w.DWORD, w.HANDLE)
    _signature(_kernel32, "CloseHandle", w.BOOL, w.HANDLE)
    _signature(_kernel32, "GetCurrentProcess", w.HANDLE)
    _signature(_kernel32, "LocalFree", w.HANDLE, w.HANDLE)
    _signature(_kernel32, "GetSystemWindowsDirectoryW", w.UINT, w.LPWSTR, w.UINT)
    _signature(_kernel32, "CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD,
               w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
    _signature(_kernel32, "InitializeProcThreadAttributeList", w.BOOL,
               w.LPVOID, w.DWORD, w.DWORD, ctypes.POINTER(ctypes.c_size_t))
    _signature(_kernel32, "UpdateProcThreadAttribute", w.BOOL, w.LPVOID, w.DWORD,
               ctypes.c_size_t, w.LPVOID, ctypes.c_size_t, w.LPVOID, w.LPVOID)
    _signature(_kernel32, "DeleteProcThreadAttributeList", None, w.LPVOID)
    _signature(_kernel32, "CreateProcessW", w.BOOL, w.LPCWSTR, w.LPWSTR, w.LPVOID,
               w.LPVOID, w.BOOL, w.DWORD, w.LPVOID, w.LPCWSTR,
               ctypes.POINTER(_StartupInfoEx), ctypes.POINTER(_ProcessInformation))
    _signature(_advapi32, "OpenProcessToken", w.BOOL, w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE))
    _signature(_advapi32, "GetTokenInformation", w.BOOL, w.HANDLE, ctypes.c_int, w.LPVOID,
               w.DWORD, ctypes.POINTER(w.DWORD))
    _signature(_advapi32, "ConvertSidToStringSidW", w.BOOL, w.LPVOID, ctypes.POINTER(w.LPWSTR))
    _signature(_advapi32, "ConvertStringSidToSidW", w.BOOL, w.LPCWSTR, ctypes.POINTER(w.LPVOID))
    _signature(_userenv, "GetAppContainerFolderPath", ctypes.c_long, w.LPCWSTR,
               ctypes.POINTER(w.LPWSTR))
    _signature(_ole32, "CoTaskMemFree", None, w.LPVOID)

    def _check(ok):
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    def _close(handle):
        _check(_kernel32.CloseHandle(handle))

    def _new_job(single_process=False):
        job = _kernel32.CreateJobObjectW(None, None)
        _check(job)
        try:
            limits = _ExtendedLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if single_process:
                limits.basic.flags |= 0x8  # JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                limits.basic.active_processes = 1
            _check(_kernel32.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        except BaseException:
            _close(job)
            raise
        return job

    class _WindowsProcess:
        def __init__(self, handle, argv, stdin, stdout):
            self._handle, self._argv = handle, argv
            self.stdin, self.stdout = stdin, stdout
            self._lock = threading.Lock()
            self._status = None

        def wait(self, timeout=None):
            milliseconds = _winapi.INFINITE if timeout is None else max(0, math.ceil(timeout * 1000))
            with self._lock:
                if self._status is None:
                    if _winapi.WaitForSingleObject(self._handle, milliseconds) == _winapi.WAIT_TIMEOUT:
                        raise subprocess.TimeoutExpired(self._argv, timeout)
                    self._status = _winapi.GetExitCodeProcess(self._handle)
                return self._status

        def poll(self):
            try:
                return self.wait(0)
            except subprocess.TimeoutExpired:
                return None

        def __enter__(self):
            return self

        def __exit__(self, *exc_details):
            try:
                with ExitStack() as cleanup:
                    cleanup.callback(self.wait)
                    cleanup.callback(self.stdout.close)
                    cleanup.callback(self.stdin.close)
            finally:
                _close(self._handle)

    def _create_pipe(resources, startup_resources, *, child_reads):
        read, write = os.pipe()
        child, host = (read, write) if child_reads else (write, read)
        startup_resources.callback(os.close, child)
        try:
            stream = os.fdopen(host, "wb" if child_reads else "rb")
        except BaseException:
            os.close(host)
            raise
        resources.enter_context(stream)
        os.set_inheritable(child, True)
        return msvcrt.get_osfhandle(child), stream

    def _set_attribute(attributes, key, value):
        _check(_kernel32.UpdateProcThreadAttribute(attributes, 0, key, ctypes.byref(value),
                                                   ctypes.sizeof(value), None, None))

    def _security_capabilities(boundary, resources):
        appcontainer_sid = _allocate_sid(boundary.sid, resources)
        capabilities = (_SidAndAttributes * len(boundary.capabilities))()
        for index, sid in enumerate(boundary.capabilities):
            capabilities[index] = _SidAndAttributes(_allocate_sid(sid, resources), 0x4)  # SE_GROUP_ENABLED
        return _SecurityCapabilities(appcontainer_sid, capabilities if capabilities else None,
                                     len(capabilities), 0)

    def _allocate_sid(text, resources):
        sid = w.LPVOID()
        _check(_advapi32.ConvertStringSidToSidW(text, ctypes.byref(sid)))
        resources.callback(_kernel32.LocalFree, sid)
        return sid

    def _terminate_suspended_process(process):
        if _winapi.WaitForSingleObject(process, 0) == _winapi.WAIT_TIMEOUT:
            _winapi.TerminateProcess(process, 1)
            _winapi.WaitForSingleObject(process, _winapi.INFINITE)

    def _start_windows_tree(argv, cwd, env, probing, boundary):
        with ExitStack() as resources, ExitStack() as startup_resources:
            job = _new_job(single_process=boundary is not None)
            resources.callback(_close, job)
            child_stdin, stdin = _create_pipe(resources, startup_resources, child_reads=True)
            child_stdout, stdout = _create_pipe(resources, startup_resources, child_reads=False)
            child_stderr = child_stdout
            if not probing:
                devnull = startup_resources.enter_context(open(os.devnull, "wb"))
                os.set_inheritable(devnull.fileno(), True)
                child_stderr = msvcrt.get_osfhandle(devnull.fileno())

            size = ctypes.c_size_t()
            count = 2 if boundary else 1
            _kernel32.InitializeProcThreadAttributeList(None, count, 0, ctypes.byref(size))
            _check(size.value > 0)
            attributes = ctypes.create_string_buffer(size.value)
            _check(_kernel32.InitializeProcThreadAttributeList(attributes, count, 0, ctypes.byref(size)))
            startup_resources.callback(_kernel32.DeleteProcThreadAttributeList, attributes)
            inherited = tuple(dict.fromkeys((child_stdin, child_stdout, child_stderr)))
            handles = (w.HANDLE * len(inherited))(*inherited)
            _set_attribute(attributes, _PROC_THREAD_ATTRIBUTE_HANDLE_LIST, handles)
            if boundary is not None:
                security = _security_capabilities(boundary, startup_resources)
                _set_attribute(attributes, _PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES, security)

            startup = _StartupInfoEx()
            startup.startup.cb = ctypes.sizeof(startup)
            startup.startup.flags = 0x100  # STARTF_USESTDHANDLES
            startup.startup.stdin = child_stdin
            startup.startup.stdout = child_stdout
            startup.startup.stderr = child_stderr
            startup.attributes = ctypes.cast(attributes, w.LPVOID)
            result = _ProcessInformation()
            args = [os.fsdecode(arg) for arg in argv]
            if any("\0" in arg for arg in args) or any("\0" in value for value in env.values()):
                raise ProcessFault("unsafe_process_data")
            command = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
            environment = ctypes.create_unicode_buffer("\0".join(
                f"{key}={env[key]}" for key in sorted(env, key=str.upper)) + "\0")
            flags = _CREATE_SUSPENDED | _CREATE_UNICODE_ENVIRONMENT | _EXTENDED_STARTUPINFO_PRESENT
            _check(_kernel32.CreateProcessW(args[0], command, None, None, True, flags, environment,
                                            os.fsdecode(cwd), ctypes.byref(startup), ctypes.byref(result)))
            resources.callback(_close, result.process)
            resources.callback(_terminate_suspended_process, result.process)
            startup_resources.callback(_close, result.thread)
            _check(_kernel32.AssignProcessToJobObject(job, result.process))
            if boundary is not None and _appcontainer_sid(result.process) != boundary.sid:
                raise ProcessFault("isolation_required")
            if _kernel32.ResumeThread(result.thread) != 1:
                raise ProcessFault("process_start_failed")
            startup_resources.close()
            proc = _WindowsProcess(result.process, args, stdin, stdout)
            resources.pop_all()
        return _ProcessTree(proc, job)

    def _verify_registered_container(sid):
        folder = w.LPWSTR()
        result = _userenv.GetAppContainerFolderPath(sid, ctypes.byref(folder))
        try:
            if result != 0 or not folder.value or not Path(folder.value).is_dir():
                raise ProcessFault("isolation_required")
        finally:
            if folder:
                _ole32.CoTaskMemFree(ctypes.cast(folder, w.LPVOID))

    def _appcontainer_sid(process):
        token = w.HANDLE()
        _check(_advapi32.OpenProcessToken(process, 0x0008, ctypes.byref(token)))
        try:
            length = w.DWORD()
            confined = w.DWORD()
            _check(_advapi32.GetTokenInformation(token, 29, ctypes.byref(confined),
                                                 ctypes.sizeof(confined), ctypes.byref(length)))
            if not confined.value:
                return None
            _advapi32.GetTokenInformation(token, 31, None, 0, ctypes.byref(length))
            _check(length.value > 0)
            data = ctypes.create_string_buffer(length.value)
            _check(_advapi32.GetTokenInformation(token, 31, data, length, ctypes.byref(length)))
            sid = ctypes.cast(data, ctypes.POINTER(w.LPVOID)).contents
            sid_text = w.LPWSTR()
            _check(_advapi32.ConvertSidToStringSidW(sid, ctypes.byref(sid_text)))
            try:
                return sid_text.value
            finally:
                _kernel32.LocalFree(ctypes.cast(sid_text, w.HANDLE))
        finally:
            _close(token)

    def _windows_directory():
        result = ctypes.create_unicode_buffer(32768)
        length = _kernel32.GetSystemWindowsDirectoryW(result, len(result))
        _check(0 < length < len(result))
        return result.value

    def _open_pinned_path(path, directory):
        # OPEN_REPARSE_POINT prevents traversal at this component. Parent handles
        # are acquired first and held without FILE_SHARE_DELETE through startup.
        access = 0 if directory else 0x80000000  # GENERIC_READ
        share = 0x3 if directory else 0x1  # FILE_SHARE_READ | FILE_SHARE_WRITE
        flags = 0x00200000 | (0x02000000 if directory else 0)
        handle = _kernel32.CreateFileW(str(path), access, share, None, 3, flags, None)
        _check(handle != _invalid_handle)
        try:
            info = path.lstat()
            if (info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or
                    not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))):
                raise ProcessFault("unsafe_path")
        except BaseException:
            _close(handle)
            raise
        return handle

    @contextmanager
    def _locked_executable(path):
        if (not re.fullmatch(r"[A-Za-z]:", path.drive) or
                any(":" in part or part.endswith((".", " ")) for part in path.parts[1:])):
            raise ProcessFault("unsafe_path")
        with ExitStack() as locks:
            for directory in reversed(path.parents):
                locks.callback(_close, _open_pinned_path(directory, directory=True))
            handle = _open_pinned_path(path, directory=False)
            try:
                descriptor = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)
            except BaseException:
                _close(handle)
                raise
            with os.fdopen(descriptor, "rb") as binary:
                yield binary
