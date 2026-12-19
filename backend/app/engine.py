import logging
from dataclasses import dataclass
from typing import Literal

from .extraction import Extractor
from .providers import DecisionProvider, ProviderInvalidInteraction, ProviderInvalidResponse
from .schemas import CaseRequest, DecisionResponse
from .verification import CannotVerify, VerifiedDecision, verify


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Evaluation:
    response: DecisionResponse
    proof: VerifiedDecision | None
    fallback_reason: str | None = None


class ProofFirstProvider:
    def __init__(self, extractor: Extractor, fallback: DecisionProvider | None = None):
        self.extractor = extractor
        self.fallback = fallback

    async def evaluate(self, case: CaseRequest) -> Evaluation:
        reason: Literal["invalid_extraction", "invalid_references", "unsupported_proof"]
        try:
            extraction = await self.extractor.extract(case)
        except ProviderInvalidInteraction:
            raise
        except ProviderInvalidResponse:
            reason = "invalid_extraction"
        else:
            try:
                proof = verify(case, extraction)
            except CannotVerify:
                reason = "unsupported_proof"
            except ValueError:
                reason = "invalid_references"
            else:
                return Evaluation(proof.response, proof)

        if self.fallback is None:
            raise ProviderInvalidResponse(f"Proof-first decision unavailable ({reason}).") from None
        logger.warning("Using baseline fallback (%s)", reason)
        try:
            response = DecisionResponse.model_validate(await self.fallback.decide(case))
            response.validate_against(case)
        except ValueError:
            raise ProviderInvalidResponse("Baseline fallback returned invalid evidence.") from None
        return Evaluation(response, None, reason)

    async def decide(self, case: CaseRequest) -> DecisionResponse:
        return (await self.evaluate(case)).response
