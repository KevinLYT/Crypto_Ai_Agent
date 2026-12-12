"""FastAPI app and same-origin dashboard."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.services.ethereum import EthereumSource
from utils.config import get_settings
from utils.logging import configure_logging

configure_logging(get_settings().log_level)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)
STATIC = Path(__file__).with_name("static")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=5)) as client:
        app.state.http = client
        app.state.ethereum = EthereumSource(client)
        yield


app = FastAPI(
    title="Tracewell · Wallet analysis",
    description="Review demo, custom or Ethereum activity. Ask a tool-calling agent to explain the evidence.",
    version="0.2.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def trace_request(request: Request, call_next):
    request_id = uuid4().hex
    start = perf_counter()
    response = await call_next(request)
    elapsed = (perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["Server-Timing"] = f"app;dur={elapsed:.1f}"
    if request.method == "POST":
        response.headers["Cache-Control"] = "no-store"
        logger.info(
            "request=%s path=%s status=%s duration_ms=%.1f",
            request_id,
            request.url.path,
            response.status_code,
            elapsed,
        )
    return response


app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
async def dashboard() -> FileResponse:
    return FileResponse(
        STATIC / "index.html",
        headers={
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            "Referrer-Policy": "no-referrer",
        },
    )
