"""Authenticated, strict host-owned CLI routes. No executable or secret payloads."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field

import c3_changes as c3
import cli_host
from cli_runner import Fault
from guide_api import RedactedRoute


class Discover(c3.PathRequest):
    refresh: bool = False


class Select(c3.PathRequest):
    provider: Literal["codex", "claude"]
    installationId: c3.KEY


class Graph(c3.PathRequest):
    graphId: c3.KEY
    version: int = Field(ge=1)


class Preview(Graph):
    selected: list[c3.KEY] = Field(min_length=1, max_length=100)
    planetId: c3.KEY


class Activate(c3.PathRequest):
    proposalId: c3.KEY
    version: int = Field(ge=1)


def router(host, authorize):
    api = APIRouter(prefix="/api/v2/agent/cli", dependencies=[Depends(authorize)], route_class=RedactedRoute)

    def call(fn, *args):
        try:
            return fn(*args)
        except Fault:
            # Internal fault messages may include runtime data; return a uniform
            # boundary error, never a subprocess or exception traceback.
            raise HTTPException(409, "CLI task or authorization changed") from None

    @api.post("/ready")
    def ready(data: c3.PathRequest):
        return call(host.ready, data.path)

    @api.post("/discover")
    def discover(data: Discover):
        return call(host.discover, data.path, data.refresh)

    @api.post("/select")
    def select(data: Select):
        return call(host.select_installation, data.path, data.provider, data.installationId)

    @api.post("/authorize")
    def authorize_task(data: cli_host.Authorize):
        return call(host.authorize, data)

    @api.post("/start")
    def start(data: cli_host.Start):
        return call(host.start, data)

    @api.post("/external/authorize")
    def authorize_external(data: cli_host.ExternalAuthorize):
        return call(host.authorize_external, data)

    @api.post("/external/start")
    def start_external(data: cli_host.ExternalStart, response:Response):
        response.headers["Cache-Control"]="no-store"
        response.headers["Pragma"]="no-cache"
        return call(host.start_external, data)

    @api.post("/{taskId}/status")
    def status(taskId: c3.KEY, data: c3.PathRequest):
        return call(host.status, data.path, taskId)

    @api.post("/{taskId}/cancel")
    def cancel(taskId: c3.KEY, data: c3.PathRequest):
        return call(host.cancel, data.path, taskId)

    @api.post("/{taskId}/publish")
    def publish(taskId: c3.KEY, data: Graph):
        return call(host.publish, data.path, taskId, data.graphId, data.version)

    @api.post("/{taskId}/preview")
    def preview(taskId: c3.KEY, data: Preview):
        return call(host.preview, data.path, taskId, data.graphId, data.version, data.selected, data.planetId)

    @api.post("/{taskId}/activate")
    def activate(taskId: c3.KEY, data: Activate):
        return call(host.activate, data.path, taskId, data.proposalId, data.version)

    return api
