import hashlib
import os
import shutil
import socket
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cli_process
from cli_process import PinnedProcess, ProcessFault, WindowsAppContainer, _environment, _start_tree


PYTHON = Path(sys._base_executable)
UNPROVISIONED_SID = "S-1-15-2-1-2-3-4-5-6-7"
GRANDCHILD = """
import socket
import sys
with socket.create_connection(('127.0.0.1', int(sys.argv[1])), timeout=10) as conn:
    conn.sendall(b'1')
    conn.recv(1)
"""
CHILD = """
import subprocess
import sys
import time
subprocess.Popen([sys.executable, '-I', '-c', sys.argv[1], sys.argv[2]])
if sys.argv[3] == 'wait':
    time.sleep(10)
"""


def digest(path):
    with path.open("rb") as stream:
        value = hashlib.sha256()
        while chunk := stream.read(65536):
            value.update(chunk)
        return value.hexdigest()


class ProcessTests(unittest.TestCase):
    def test_environment_uses_only_dedicated_profile_and_task_token(self):
        with TemporaryDirectory() as root:
            cwd = Path(root).resolve() / "cwd"
            profile = cwd.with_name("profile")
            cwd.mkdir()
            profile.mkdir()
            supplied = dict(HOME="private", USERPROFILE="private", PATH="untrusted",
                            PYTHONPATH="untrusted", OPENAI_API_KEY="secret", SKY_MCP_TOKEN="task")
            with patch.dict(os.environ, SYSTEMROOT="untrusted", **supplied):
                result = _environment(profile, cwd, supplied, probing=False)
                probe = _environment(profile, cwd, supplied, probing=True)
            self.assertEqual(result.pop("SKY_MCP_TOKEN"), "task")
            self.assertEqual(result, probe)
            for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                        "CODEX_HOME", "CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME"):
                self.assertEqual(result[key], str(profile))
            for key in ("PATH", "PYTHONPATH", "OPENAI_API_KEY"):
                self.assertNotIn(key, result)
            if os.name == "nt":
                self.assertTrue(Path(result["SYSTEMROOT"]).is_dir())

    def test_launch_requires_matching_os_container_and_rejects_verifier_objects(self):
        with TemporaryDirectory() as root:
            profile = Path(root).resolve()
            for boundary in (WindowsAppContainer(UNPROVISIONED_SID), True, lambda: True):
                pinned = PinnedProcess(PYTHON, digest(PYTHON), profile, boundary)
                with self.subTest(boundary=boundary), self.assertRaisesRegex(ProcessFault, "isolation_required"):
                    pinned.verify()
                with self.assertRaisesRegex(ProcessFault, "isolation_required"):
                    with pinned([PYTHON, "-I", "-c", "raise SystemExit(99)"], profile, {}):
                        self.fail("an unconfined process launched")

    @unittest.skipUnless(os.name == "nt", "Windows executable pin")
    def test_native_executable_must_be_absolute_and_match_digest(self):
        with TemporaryDirectory() as root:
            profile = Path(root).resolve()
            executable = profile / "test.exe"
            shutil.copyfile(PYTHON, executable)
            pinned = PinnedProcess(executable, digest(executable), profile, None)
            with pinned._verified_binary():
                with self.assertRaises(PermissionError):
                    with executable.open("ab"):
                        self.fail("a verified binary could be modified while locked")
            with executable.open("ab") as binary:
                binary.write(b"changed")
            with self.assertRaisesRegex(ProcessFault, "binary_changed"):
                with pinned._verified_binary():
                    self.fail("a replaced binary was accepted")
            executable.write_bytes(b"@echo this is not a native executable")
            for path in (executable, Path("test.exe"), executable.with_suffix(".cmd")):
                candidate = PinnedProcess(path, digest(executable), profile, None)
                with self.assertRaisesRegex(ProcessFault, "unsafe_path"):
                    with candidate._verified_binary():
                        self.fail("an unsafe path was accepted")

    def test_explicit_kill_terminates_running_child_and_grandchild(self):
        with TemporaryDirectory() as cwd, socket.create_server(("127.0.0.1", 0)) as server:
            server.settimeout(5)
            with self.start_grandchild(server, cwd, "wait") as proc:
                conn, _ = server.accept()
                with conn:
                    conn.settimeout(5)
                    self.assertEqual(conn.recv(1), b"1")
                    self.assertIsNone(proc.poll())
                    proc.kill()
                    proc.kill()
                    self.assertNotEqual(proc.wait(timeout=5), 0)
                    self.assert_disconnected(conn)

    def test_context_exit_terminates_grandchild_after_child_exits(self):
        with TemporaryDirectory() as cwd, socket.create_server(("127.0.0.1", 0)) as server:
            server.settimeout(5)
            conn = None
            try:
                with self.start_grandchild(server, cwd, "exit") as proc:
                    conn, _ = server.accept()
                    conn.settimeout(5)
                    self.assertEqual(conn.recv(1), b"1")
                    self.assertEqual(proc.wait(timeout=5), 0)
                self.assert_disconnected(conn)
            finally:
                if conn is not None:
                    conn.close()

    @unittest.skipUnless(os.name == "nt", "Windows job assignment")
    def test_job_assignment_failure_never_runs_the_child(self):
        with TemporaryDirectory() as root:
            root = Path(root).resolve()
            marker = root / "started"
            script = "import sys; from pathlib import Path; Path(sys.argv[1]).touch()"
            with patch.object(cli_process._kernel32, "AssignProcessToJobObject", return_value=False):
                with self.assertRaises(OSError):
                    with _start_tree([str(PYTHON), "-I", "-c", script, str(marker)], root, os.environ):
                        self.fail("the unassigned process was returned")
            self.assertFalse(marker.exists())

    def start_grandchild(self, server, cwd, mode):
        root = Path(cwd).resolve()
        profile, cwd = root / "profile", root / "cwd"
        profile.mkdir()
        cwd.mkdir()
        return _start_tree([str(PYTHON), "-I", "-c", CHILD, GRANDCHILD,
                            str(server.getsockname()[1]), mode], cwd,
                           _environment(profile, cwd, {}, False))

    def assert_disconnected(self, conn):
        try:
            self.assertEqual(conn.recv(1), b"")
        except ConnectionResetError:
            pass  # Windows aborts the connection when the job terminates its owner.


if __name__ == "__main__":
    unittest.main()
