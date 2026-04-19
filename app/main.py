"""FastAPI entrypoint."""

from __future__ import annotations

import logging
from typing import Dict
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from utils.config import get_settings
from utils.logging import configure_logging

configure_logging(get_settings().log_level)
logger = logging.getLogger(__name__)

APP_DESCRIPTION = """
Structured backend MVP for blockchain-style wallet risk analysis.

This service provides two complementary paths:

- `POST /analyze-wallet`: deterministic feature extraction + rules / optional OpenAI analysis
- `POST /agent/analyze-wallet`: LangChain tool-calling agent for question-driven analysis

The current project does not bundle a custom frontend. The primary interactive UI is the generated API documentation at `/docs`.
""".strip()

OPENAPI_TAGS = [
    {
        "name": "Pipeline",
        "description": "Deterministic baseline analysis endpoints with stable JSON output.",
    },
    {
        "name": "Agent",
        "description": "Tool-calling agent endpoints for natural-language wallet analysis.",
    },
    {
        "name": "System",
        "description": "Operational endpoints such as health checks.",
    },
]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 预留：启动时初始化链上客户端、连接池、向量索引等
    logger.info("application startup")
    yield
    # 预留：关闭资源
    logger.info("application shutdown")


app = FastAPI(
    title="Blockchain Wallet Security Analysis Agent (MVP)",
    summary="FastAPI backend for deterministic wallet analysis plus an optional tool-calling agent.",
    description=APP_DESCRIPTION,
    version="0.1.0",
    lifespan=lifespan,
    contact={
        "name": "Project Demo",
    },
    openapi_tags=OPENAPI_TAGS,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(router)


@app.get(
    "/",
    tags=["System"],
    summary="Root index",
    description="Minimal root endpoint that points users to the fixed pipeline, agent endpoint, and generated docs.",
)
async def root() -> Dict[str, str]:
    return {
        "message": "POST /analyze-wallet (pipeline) or POST /agent/analyze-wallet (LangChain agent)",
        "docs": "/docs",
    }
