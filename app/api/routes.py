"""HTTP entry points for fixed and question-driven wallet analysis."""

from fastapi import APIRouter, HTTPException, Request

from app.models.agent_schemas import AgentAnalyzeWalletRequest, AgentAnalyzeWalletResponse
from app.models.schemas import AnalyzeWalletRequest, AnalyzeWalletResponse, WalletInput
from app.services.agent_runner import ModelError, explain, run_wallet_agent
from app.services.ethereum import SourceError
from app.services.report import build_report
from utils.config import get_settings

router = APIRouter()


@router.get("/health", tags=["System"])
async def health() -> dict:
    """Local readiness only. Presence of a key does not confirm provider access."""
    return {"status": "ok", "agent_configured": bool(get_settings().api_key)}


async def _report(request: Request, body: WalletInput) -> AnalyzeWalletResponse:
    try:
        return await build_report(body, getattr(request.app.state, "ethereum", None), get_settings())
    except SourceError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.post("/analyze-wallet", tags=["Pipeline"])
async def analyze_wallet(body: AnalyzeWalletRequest, request: Request) -> AnalyzeWalletResponse:
    """Compute a traceable report. Optional model commentary cannot change the rules."""
    report = await _report(request, body)
    if not body.explain:
        return report
    settings = get_settings()
    if not settings.api_key:
        report.explanation_status = "unconfigured"
        return report
    try:
        report.explanation, _, _ = await explain(
            request.app.state.http,
            settings,
            report,
            "Summarize review priorities and the most relevant supporting evidence.",
            use_tools=False,
        )
        report.explanation_status = "completed"
    except ModelError:
        report.explanation_status = "fallback"
    return report


@router.post("/agent/analyze-wallet", tags=["Agent"])
async def agent_analyze_wallet(
    body: AgentAnalyzeWalletRequest, request: Request
) -> AgentAnalyzeWalletResponse:
    """Answer one question using read-only tools over the same wallet report."""
    cfg = get_settings()
    if not cfg.api_key:
        raise HTTPException(503, "Configure OPENAI_API_KEY or use /analyze-wallet for local analysis.")
    report = await _report(request, body)
    if body.expected_snapshot_id and body.expected_snapshot_id != report.provenance.snapshot_id:
        raise HTTPException(409, "The underlying sample changed. Refresh the report before asking again.")
    try:
        return await run_wallet_agent(request.app.state.http, cfg, report, body.question)
    except ModelError as exc:
        raise HTTPException(502, str(exc)) from exc
