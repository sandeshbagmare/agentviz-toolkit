"""A single-operator local browser workbench for registered uploads."""

from __future__ import annotations

import re
from pathlib import Path
from threading import Lock
from typing import Any, BinaryIO
from urllib.parse import urlsplit
from uuid import uuid4

import plotly
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from agentviz.engine import Visualizer
from agentviz.models import ChartRequest, DatasetProfile

_ID = re.compile(r"[0-9a-f]{32}\Z")
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_MULTIPART_OVERHEAD = 64 * 1024
_UPLOAD_TYPES = {
    ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel", "text/plain"},
    ".tsv": {"text/tab-separated-values", "text/plain"},
    ".parquet": {"application/parquet", "application/x-parquet", "application/vnd.apache.parquet"},
    ".json": {"application/json", "text/json", "text/plain"},
    ".jsonl": {"application/json", "application/jsonl", "application/x-ndjson", "text/plain"},
    ".ndjson": {"application/json", "application/x-ndjson", "text/plain"},
    ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
}
_ERRORS = {
    400: "Invalid request or dataset.",
    403: "Only local, same-origin requests are allowed.",
    404: "Not found.",
    413: "Upload exceeds the configured size limit.",
    415: "Unsupported upload file type.",
    422: "Invalid request.",
    500: "Unable to complete the operation.",
}


class _ChartSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    request: ChartRequest = Field(default_factory=ChartRequest)


def _error(status: int) -> JSONResponse:
    return JSONResponse({"detail": _ERRORS.get(status, "Request failed.")}, status_code=status)


def _origin(value: str, *, referer: bool = False) -> tuple[str, str, int] | None:
    """Parse serialized origins strictly; only Referer is allowed a path."""
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or parsed.hostname not in _LOCAL_HOSTS
            or parsed.username is not None
            or parsed.password is not None
            or (not referer and (parsed.path or parsed.query or parsed.fragment))
            or any(character.isspace() for character in value)
        ):
            return None
        return (
            parsed.scheme,
            parsed.hostname,
            parsed.port or (443 if parsed.scheme == "https" else 80),
        )
    except ValueError:
        return None


class _LocalBrowserGuard:
    """Reject DNS rebinding/cross-origin writes before consuming request bodies."""

    def __init__(self, app: ASGIApp, upload_limit: int) -> None:
        self.app = app
        self.upload_limit = upload_limit + _MULTIPART_OVERHEAD

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        scheme = scope.get("scheme", "http")
        expected = _origin(f"{scheme}://{hosts[0]}") if len(hosts) == 1 else None
        if expected is None:
            await _error(403)(scope, receive, send)
            return
        if scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            origins = headers.getlist("origin")
            referers = headers.getlist("referer")
            if (
                len(origins) > 1
                or (origins and _origin(origins[0]) != expected)
                or (
                    not origins
                    and referers
                    and (len(referers) != 1 or _origin(referers[0], referer=True) != expected)
                )
                or headers.get("sec-fetch-site", "").lower() == "cross-site"
            ):
                await _error(403)(scope, receive, send)
                return

        limited = scope["method"] == "POST" and scope["path"].rstrip("/") == "/api/datasets"
        if limited:
            lengths = headers.getlist("content-length")
            if lengths and (len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,20}", lengths[0])):
                await _error(400)(scope, receive, send)
                return
            if lengths and int(lengths[0]) > self.upload_limit:
                await _error(413)(scope, receive, send)
                return
        received = 0

        async def bounded_receive() -> Message:
            nonlocal received
            message = await receive()
            if limited and message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.upload_limit:
                    raise HTTPException(413)
            return message

        async def secure_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"referrer-policy", b"no-referrer"),
                    ]
                )
            await send(message)

        await self.app(scope, bounded_receive, secure_send)


def _upload_extension(file: UploadFile) -> str:
    filename = file.filename or ""
    suffix = Path(filename).suffix.lower()
    if not filename or len(filename) > 255 or suffix not in _UPLOAD_TYPES:
        raise HTTPException(415)
    content_type = (
        (file.content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    )
    if content_type != "application/octet-stream" and content_type not in _UPLOAD_TYPES[suffix]:
        raise HTTPException(415)
    return suffix


def _save_upload(source: BinaryIO, destination: Path, limit: int) -> None:
    created = False
    try:
        with destination.open("xb") as output:
            created = True
            size = 0
            while chunk := source.read(64 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413)
                output.write(chunk)
            if not size:
                raise HTTPException(400)
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise


def create_app(data_dir: str | Path = ".agentviz-data", max_upload_mb: int = 1024) -> FastAPI:
    """Create the offline workbench; registries last for this process only.

    The CLI binds loopback by default. This app is for one local operator, with
    neither accounts nor a production multi-tenant security boundary.
    """
    if isinstance(max_upload_mb, bool) or not isinstance(max_upload_mb, int) or max_upload_mb <= 0:
        raise ValueError("max_upload_mb must be a positive integer")
    root = Path(data_dir).expanduser().resolve()
    uploads = root / "uploads"
    artifacts = root / "artifacts"
    uploads.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    upload_limit = max_upload_mb * 1024 * 1024
    visualizer = Visualizer(output_dir=artifacts, allowed_roots=[uploads])
    registry: dict[str, dict[str, Path]] = {}
    registry_lock = Lock()
    static = Path(__file__).with_name("static")
    plotly_js = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"

    app = FastAPI(title="AgentViz local workbench", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(_LocalBrowserGuard, upload_limit=upload_limit)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _error(exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _error(422)

    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        return _error(500)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        index_path = static / "index.html"
        if not index_path.is_file():
            raise HTTPException(404)
        return FileResponse(index_path, media_type="text/html")

    @app.get("/static/plotly.min.js", include_in_schema=False)
    def plotly_bundle() -> FileResponse:
        if not plotly_js.is_file():
            raise HTTPException(404)
        return FileResponse(plotly_js, media_type="application/javascript")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/datasets")
    def datasets() -> list[DatasetProfile]:
        return visualizer.datasets()

    @app.post("/api/datasets", status_code=201)
    async def register_upload(request: Request) -> DatasetProfile:
        if not request.headers.get("content-type", "").lower().startswith("multipart/form-data;"):
            raise HTTPException(400)
        async with request.form(
            max_files=1, max_fields=0, max_part_size=_MULTIPART_OVERHEAD
        ) as form:
            items = form.multi_items()
            if len(items) != 1 or items[0][0] != "file" or not isinstance(items[0][1], UploadFile):
                raise HTTPException(400)
            file = items[0][1]
            suffix = _upload_extension(file)
            dataset_id = uuid4().hex
            destination = uploads / f"{dataset_id}{suffix}"
            try:
                await run_in_threadpool(_save_upload, file.file, destination, upload_limit)
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(400) from None
            try:
                return await run_in_threadpool(
                    visualizer.register, destination, dataset_id=dataset_id
                )
            except Exception:
                destination.unlink(missing_ok=True)
                raise HTTPException(400) from None

    @app.get("/api/datasets/{dataset_id}")
    def dataset_profile(dataset_id: str) -> DatasetProfile:
        if not _ID.fullmatch(dataset_id):
            raise HTTPException(404)
        try:
            return visualizer.profile(dataset_id)
        except KeyError:
            raise HTTPException(404) from None

    @app.post("/api/charts", status_code=201)
    def chart(submission: _ChartSubmission) -> dict[str, Any]:
        try:
            result = visualizer.chart(submission.dataset_id, submission.request)
        except KeyError:
            raise HTTPException(404) from None
        except ValueError:
            raise HTTPException(400) from None
        except Exception:
            raise HTTPException(500) from None
        paths = {"html": Path(result.html_path).resolve(), "json": Path(result.json_path).resolve()}
        if not _ID.fullmatch(result.chart_id) or any(
            path.parent != artifacts
            or path.name != f"{result.chart_id}.{kind}"
            or not path.is_file()
            for kind, path in paths.items()
        ):
            raise HTTPException(500)
        with registry_lock:
            registry[result.chart_id] = paths
        payload = result.model_dump(mode="json", exclude={"html_path", "json_path"})
        payload["html_url"] = f"/api/artifacts/{result.chart_id}/html"
        payload["json_url"] = f"/api/artifacts/{result.chart_id}/json"
        return payload

    @app.get("/api/artifacts/{chart_id}/{kind}")
    def artifact(chart_id: str, kind: str) -> FileResponse:
        if not _ID.fullmatch(chart_id) or kind not in {"html", "json"}:
            raise HTTPException(404)
        with registry_lock:
            path = registry.get(chart_id, {}).get(kind)
        if path is None or path.resolve().parent != artifacts or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="text/html" if kind == "html" else "application/json")

    app.mount("/static", StaticFiles(directory=static), name="static")
    return app
