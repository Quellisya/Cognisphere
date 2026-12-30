"""Workspace choices on a desktop host or inside a persistent Docker volume."""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path,PureWindowsPath
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from portable import DB, META, destination_path
import notes

volume = Path(os.environ["COGNISPHERE_VOLUME"]) if os.getenv("COGNISPHERE_VOLUME") else None


def browse(existing):
    # A separate process keeps Tk on its main thread and out of the web server.
    program = """
import tkinter as tk, sys
from tkinter import filedialog
root = tk.Tk()
root.withdraw()
root.attributes('-topmost', True)
if sys.argv[1] == 'open':
    path = filedialog.askopenfilename(parent=root, title='Open workspace', filetypes=[('Workspace', 'universe.json')])
else:
    path = filedialog.askdirectory(parent=root, title='Select an empty folder', mustexist=True)
sys.stdout.buffer.write(path.encode('utf8'))
"""
    try:
        choice = subprocess.check_output([sys.executable, "-c", program, "open" if existing else "new"],
                                         timeout=300).decode("utf8")
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(503, "picker_unavailable") from None
    if not choice:
        return ""
    selected = Path(choice)
    if existing and selected.name != META:
        raise HTTPException(422)
    return str(selected.parent if existing else selected)


def new_restore_location(parent,name):
    # The OS dialog chooses an existing parent, never the final restore
    # directory. No file/folder is created until actual restore confirmation.
    if not isinstance(name,str) or not 1<=len(name)<=100 or name.strip()!=name or name.endswith(('.', ' ')) or name in ('.','..') or PureWindowsPath(name).is_reserved() or any(ord(c)<32 or c in '<>:"/\\|?*' for c in name):
        raise ValueError('Invalid new workspace name')
    return destination_path(str(Path(parent)/name))


def inspect_workspace(root):
    if (not root.is_absolute() or root.drive.startswith("\\") or root.resolve()!=root or not (root / DB).is_file() or (root/DB).resolve()!=root/DB or (root/META).resolve()!=root/META):
        raise ValueError
    manifest = json.loads((root / META).read_bytes())
    if manifest["version"] != 1:
        raise ValueError
    db = sqlite3.connect((root / DB).as_uri() + "?mode=ro", uri=True)
    try:
        rows = db.execute("SELECT id,name FROM workspaces").fetchall()
        if len(rows) != 1 or rows[0][0] != manifest["id"]:
            raise ValueError
        return {"name":rows[0][1], "path":str(root)}
    finally:
        db.close()


def routes(current, authorize,recover_pending=None):
    router = APIRouter(prefix="/api/workspace", dependencies=[Depends(authorize)])

    @router.post("/location")
    def location():
        return {"path": str(volume / str(uuid4())) if volume else ""}

    @router.post("/restore-location")
    def restore_location(name:str):
        try:
            if volume:return {'path':str(new_restore_location(volume.resolve(),name))}
            # Validate before the OS picker, so no confusing folder selection
            # for a malformed final name. The actual chosen parent is checked
            # again by destination_path before any restore staging.
            if not 1<=len(name)<=100 or name.strip()!=name or name.endswith(('.', ' ')) or name in ('.','..') or PureWindowsPath(name).is_reserved() or any(ord(c)<32 or c in '<>:"/\\|?*' for c in name):raise ValueError('Invalid new workspace name')
            parent=browse(False)
            return {'path':str(new_restore_location(parent,name)) if parent else ''}
        except (ValueError,TypeError,OSError):raise HTTPException(422,'请选择可用父目录和尚不存在的新工作区名称') from None

    @router.post("/browse")
    def choices(existing: bool):
        if not volume:
            return {"path":browse(existing)}
        if not existing:
            return location()
        items = []
        for marker in volume.rglob(META):
            if not marker.resolve().is_relative_to(volume):
                continue
            try:
                items.append(inspect_workspace(marker.parent))
            except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
                continue
        return {"items":items}

    @router.post("/open")
    def activate(path: str):
        root = Path(path)
        try:
            if volume and not root.resolve().is_relative_to(volume):
                raise ValueError
            workspace = inspect_workspace(root)
            current.parent.mkdir(parents=True, exist_ok=True)
            pending = current.with_name(str(uuid4()) + ".tmp")
            try:
                pending.write_text(json.dumps({"path":str(root)}), "utf8")
                with notes.lock:
                    if recover_pending:recover_pending(root)
                    pending.replace(current)
            finally:pending.unlink(missing_ok=True)
            return workspace
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
            raise HTTPException(422, "invalid_workspace") from None

    return router
