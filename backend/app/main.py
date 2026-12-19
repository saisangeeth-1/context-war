from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from .providers import DecisionProvider, GeminiProvider, ProviderInvalidResponse, ProviderUnavailable, Settings
from .schemas import CaseRequest, DecisionResponse


def create_app(provider: DecisionProvider | None = None) -> FastAPI:
    app = FastAPI(title="Context War | Proof-First Decision Engine", version="0.1.0")
    app.state.provider = provider if provider is not None else GeminiProvider(Settings.from_env())

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}  # Liveness only; not proof of live model availability.

    @app.post("/api/context-war", response_model=DecisionResponse)
    async def decide(case: CaseRequest):
        try:
            raw = await app.state.provider.decide(case)
            result = DecisionResponse.model_validate(raw)
            result.validate_against(case)
            return result
        except ProviderUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        except (ProviderInvalidResponse, ValidationError, ValueError):
            raise HTTPException(status_code=502, detail="Provider returned invalid decision evidence.") from None
    return app


app = create_app()
