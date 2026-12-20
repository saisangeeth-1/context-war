from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .engine import ProofFirstProvider
from .dashboard import DashboardFactory, dashboard_provider, router as dashboard_router
from .providers import (DecisionProvider, GeminiExtractor, GeminiProvider, ProviderInvalidResponse,
                        ProviderUnavailable, Settings)
from .schemas import CaseRequest, DecisionResponse


class JudgingResponse(DecisionResponse):
    case_id: str


def configured_provider(settings: Settings) -> DecisionProvider:
    baseline = GeminiProvider(settings)
    if settings.mode == "baseline":
        return baseline
    if settings.mode == "proof_first":
        return ProofFirstProvider(GeminiExtractor(settings), baseline)
    raise ValueError("CONTEXT_WAR_MODE must be proof_first or baseline")


def create_app(provider: DecisionProvider | None = None, *,
               dashboard_factory: DashboardFactory = dashboard_provider) -> FastAPI:
    app = FastAPI(title="Context War | Proof-First Decision Engine", version="0.1.0")
    app.state.provider = provider if provider is not None else configured_provider(Settings.from_env())
    app.state.dashboard_factory = dashboard_factory

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        if request.url.path.startswith("/api/dashboard/"):
            return JSONResponse(status_code=422, content={"detail": {"code": "invalid_packet"}})
        return await request_validation_exception_handler(request, exc)

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}  # Liveness only; not proof of live model availability.

    @app.post("/api/context-war", response_model=JudgingResponse)
    async def decide(case: CaseRequest):
        try:
            raw = await app.state.provider.decide(case)
            result = DecisionResponse.model_validate(raw)
            result.validate_against(case)
            return JudgingResponse(case_id=case.case_id, decision=result.decision, evidence=result.evidence)
        except ProviderUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        except (ProviderInvalidResponse, ValidationError, ValueError):
            raise HTTPException(status_code=502, detail="Provider returned invalid decision evidence.") from None

    app.include_router(dashboard_router)
    frontend = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()
