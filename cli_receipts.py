"""Local operation claims and receipt references. Never a source of approval."""
import json
import os
from pathlib import Path
from time import time_ns, sleep
from threading import RLock
import errno
from uuid import uuid4

from c3_changes import canonical, digest, local_state_path


# A Windows scanner or another reader may temporarily deny a sharing handle.
# Serialize our own publication/read snapshots, and retry only specific
# same-path sharing/access failures. Never bypass a persistent permission denial.
LOCK=RLock()
WINDOWS=os.name=="nt"

def _io(action):
    for delay in (.02,.05,.10,.20,None):
        try:return action()
        except OSError as exc:
            if not WINDOWS or (getattr(exc,"winerror",None) not in (5,32,33) and exc.errno!=errno.EACCES) or delay is None:
                raise
            sleep(delay)

def _read(path):
    with LOCK:return json.loads(_io(path.read_bytes))


def operation_id(task, name, args):
    data = args.model_dump(mode="json")
    if name == "proposal.preview" and data.get("selected"):
        data["selected"].sort()
    return digest([task.instance, task.taskId, task.requestId, name, data])


def publish(path, value):
    """Install a fully written immutable record once, even across processes."""
    with LOCK:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        staging = path.with_name(uuid4().hex + ".tmp")
        with staging.open("xb") as out:
            out.write(canonical(value).encode())
            out.flush()
            os.fsync(out.fileno())
        try:
            if os.name == "nt":
                _io(lambda: os.rename(staging, path))  # Windows rename never overwrites an existing path.
            else:
                os.link(staging, path)
            if os.name == "posix":
                fd = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
        finally:
            _io(lambda: staging.unlink(missing_ok=True))

def lineage(task):
    return digest([task.workspaceId, task.instance, task.taskId, task.requestId, task.scopeId,
                   task.parentScopeId, task.parentScopeRevision, task.grantId, task.grantRevision])


class ReceiptJournal:
    def __init__(self, home):
        self.root = local_state_path(Path(home) / "cli-receipts-v1")

    def folder(self, task, task_id=None):
        return self.root / digest([task.workspaceId, task.instance, task_id or task.taskId])

    def begin(self, task, version):
        folder = self.folder(task)
        binding = digest(task.model_dump(mode="json"))
        request = folder.parent / ("request-" + digest([task.workspaceId, task.instance, task.requestId]))
        record = folder / "task.json"
        try:
            publish(record, dict(binding=binding, lineage=lineage(task), version=version,
                                 provider=task.provider, grantRevision=task.grantRevision, started=time_ns()))
        except FileExistsError:
            # Repair the gap before the exclusive request claim. Only its winner may launch.
            if _read(record)["binding"] != binding:
                raise
        publish(request, dict(binding=binding))

    def reserve(self, task, key, name):
        publish(self.folder(task) / (key + ".claim"), dict(tool=name, at=time_ns()))

    def finish(self, task, key, name, public):
        fields = ("proposalId", "version", "graphId", "nodeCount", "edgeCount", "blocked",
                  "plotId", "knowledgeId", "total", "selectedCount", "remainingCount")
        summary = {k: public[k] for k in fields if k in public}
        publish(self.folder(task) / (key + ".tool"), dict(operationId=key, tool=name, at=time_ns(),
                resultDigest=digest(public), reference=summary))

    def terminal(self, task, status, usage, attempt):
        publish(self.folder(task) / (str(attempt) + ".end"),
                dict(status=status, usage=usage, attempt=attempt, at=time_ns()))

    def committed(self, task, result):
        value = {k: result[k] for k in ("proposalId", "version", "changeId", "focusId")}
        dest = self.folder(task) / (digest([value["proposalId"], value["version"]]) + ".commit")
        try:
            publish(dest, value)
        except FileExistsError:
            if _read(dest) != value:
                raise ValueError("commit_conflict")

    def history(self, task, task_id):
        with LOCK:
            folder = self.folder(task, task_id)
            info = _read(folder / "task.json")

            if info["lineage"] != lineage(task):
                raise PermissionError("scope_changed")

            def records(suffix):
                return [_read(path) for path in folder.glob("*." + suffix)]

            tools = sorted(records("tool"), key=lambda row: row["at"])
            ends = sorted(records("end"), key=lambda row: row["attempt"])
            pending = {path.stem for path in folder.glob("*.claim")} - {r["operationId"] for r in tools}
            return dict(info, tools=tools, attempts=ends, commits=records("commit"),
                        unresolved=sorted(pending), historical=True)
