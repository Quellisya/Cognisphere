"""Workspace choices on a desktop host or inside a persistent Docker volume."""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from portable import DB, META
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


def inspect_workspace(root):
    if not root.is_absolute() or root.drive.startswith("\\") or not (root / DB).is_file():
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
            pending.write_text(json.dumps({"path":str(root)}), "utf8")
            with notes.lock:
                if recover_pending:recover_pending(root)
                pending.replace(current)
            return workspace
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
            raise HTTPException(422, "invalid_workspace") from None

    return router
