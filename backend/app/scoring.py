"""Pure competition scoring function; expected evidence sets come from test fixtures."""
from .schemas import CaseRequest, DecisionResponse


def score(case: CaseRequest, submitted: DecisionResponse, expected_decision: str,
          accepted_evidence: list[set[str]]) -> float:
    try:
        submitted = DecisionResponse.model_validate(submitted.model_dump())
        submitted.validate_against(case)
    except ValueError:
        return 0.0
    if not accepted_evidence or any(not 1 <= len(s) <= 5 for s in accepted_evidence):
        raise ValueError("expected one or more nonempty, <=5-ID evidence sets")
    if any(not s.issubset({d.id for d in case.documents}) for s in accepted_evidence):
        raise ValueError("invalid expected evidence")
    actual = set(submitted.evidence)
    evidence_points = max(120 * len(actual & expected) / (len(actual) + len(expected))
                          for expected in accepted_evidence)
    return (40 if submitted.decision == expected_decision else 0) + evidence_points
