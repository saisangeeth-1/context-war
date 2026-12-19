"""Dashboard adapters for the existing engines. No model or proof logic lives here."""

import asyncio
from collections.abc import Callable
from time import perf_counter
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from benchmark.cases import CASES
from benchmark.holdout import HOLDOUT

from .engine import Evaluation, ProofFirstProvider
from .providers import (CallMetrics, DecisionProvider, GeminiExtractor, GeminiProvider,
                        ProviderInvalidResponse, ProviderUnavailable, Settings)
from .schemas import CaseRequest, DecisionResponse
from .verification import ConditionProof, VerifiedDecision


EngineMode = Literal["baseline", "proof_first"]
DashboardFactory = Callable[[EngineMode, Callable[[CallMetrics], None]], DecisionProvider | ProofFirstProvider]
router = APIRouter(prefix="/api/dashboard")


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case: CaseRequest
    engine: EngineMode = "baseline"


class SourceExcerpt(BaseModel):
    document_id: str
    quote: str


class ConditionSummary(BaseModel):
    field: str
    outcome: Literal["pass", "fail", "unknown"]
    evidence: list[str]
    source: SourceExcerpt | None = None


class AnalysisResponse(BaseModel):
    result: DecisionResponse
    requested_engine: EngineMode
    engine_used: EngineMode
    latency_ms: float
    schema_validated: Literal[True] = True
    deterministic_verification: bool
    fallback_reason: Literal["invalid_extraction", "invalid_references", "unsupported_proof"] | None = None
    conditions: list[ConditionSummary]
    conflicts: list[ConditionSummary]


def dashboard_provider(mode: EngineMode, observe: Callable[[CallMetrics], None]):
    settings = Settings.from_env()
    baseline = GeminiProvider(settings, observe=observe)
    return baseline if mode == "baseline" else ProofFirstProvider(GeminiExtractor(settings, observe=observe), baseline)


def summarize_condition(condition: ConditionProof) -> ConditionSummary:
    source = condition.predicate.source if condition.predicate else None
    return ConditionSummary(
        field=condition.field, outcome=condition.outcome,
        evidence=sorted(condition.alternatives[0]) if condition.alternatives else [],
        source=SourceExcerpt(document_id=source.document_id, quote=source.quote) if source else None,
    )


def verified_conflicts(proof: VerifiedDecision) -> list[ConditionSummary]:
    # The verifier represents missing readings with only the rule's ID. Its
    # unresolved leaf proofs with multiple IDs cite competing records.
    pending = [proof.proof]
    conflicts = {}
    while pending:
        node = pending.pop()
        pending.extend(reversed(node.premises))
        if not node.premises and node.outcome == "unknown" and node.alternatives and len(node.alternatives[0]) > 1:
            summary = summarize_condition(node)
            conflicts[(summary.field, tuple(summary.evidence))] = summary
    return list(conflicts.values())


async def evaluate(provider, case: CaseRequest) -> Evaluation:
    if isinstance(provider, ProofFirstProvider):
        return await provider.evaluate(case)
    return Evaluation(await provider.decide(case), None)


async def await_disconnect(request: Request) -> None:
    while (await request.receive())["type"] != "http.disconnect":
        pass


@router.post("/analysis", response_model=AnalysisResponse)
async def analyze(body: AnalysisRequest, request: Request):
    calls: list[CallMetrics] = []
    factory: DashboardFactory = request.app.state.dashboard_factory
    provider = factory(body.engine, calls.append)
    start = perf_counter()
    decision = asyncio.create_task(evaluate(provider, body.case))
    disconnect = asyncio.create_task(await_disconnect(request))
    try:
        completed, _ = await asyncio.wait((decision, disconnect), return_when=asyncio.FIRST_COMPLETED)
        if decision not in completed:
            raise HTTPException(status_code=499, detail={"code": "cancelled"})
        run = decision.result()
        result = DecisionResponse.model_validate(run.response)
        result.validate_against(body.case)
    except ProviderUnavailable:
        if any(call.http_status == 429 for call in calls):
            raise HTTPException(status_code=429, detail={"code": "quota_exhausted"}) from None
        raise HTTPException(status_code=503, detail={"code": "provider_unavailable"}) from None
    except (ProviderInvalidResponse, ValueError):
        raise HTTPException(status_code=502, detail={"code": "invalid_provider_response"}) from None
    finally:
        for task in (decision, disconnect):
            if not task.done():
                task.cancel()
        await asyncio.gather(decision, disconnect, return_exceptions=True)

    proof = run.proof
    return AnalysisResponse(
        result=result, requested_engine=body.engine,
        engine_used="baseline" if run.fallback_reason else body.engine,
        latency_ms=round((perf_counter() - start) * 1000, 1),
        deterministic_verification=proof is not None, fallback_reason=run.fallback_reason,
        conditions=[summarize_condition(condition) for condition in proof.conditions] if proof else [],
        conflicts=verified_conflicts(proof) if proof else [],
    )


@router.get("/samples")
def samples():
    featured = {
        "at-inclusive-boundary": "Inclusive threshold",
        "below-inclusive-boundary": "Below the threshold",
        "missing-cgpa": "Missing required record",
        "conflicting-cgpa": "Conflicting official records",
        "holdout-external-two-part-exception": "Two-part policy exception",
    }
    return [
        {"title": featured[item.packet.case_id], "packet": item.packet, "expected": item.decision,
         "accepted_evidence": [sorted(ids) for ids in item.evidence]}
        for item in (*CASES, *HOLDOUT) if item.packet.case_id in featured
    ]
