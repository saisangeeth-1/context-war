from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
DocumentID = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Decision = Literal["eligible", "ineligible", "insufficient_info"]


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: DocumentID
    text: Annotated[NonEmpty, Field(max_length=20000)]

    @field_validator("id")
    @classmethod
    def check_id(cls, value: str) -> str:
        if value != value.strip() or not value.strip():
            raise ValueError("document ID cannot be blank or padded")
        return value


class CaseRequest(BaseModel):
    """Provisional wire format pending official starter packet verification."""
    model_config = ConfigDict(extra="forbid")
    case_id: Annotated[NonEmpty, Field(max_length=256)]
    question: Annotated[NonEmpty, Field(max_length=4000)]
    documents: Annotated[list[Document], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [document.id for document in self.documents]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate input document IDs")
        if sum(len(document.text) for document in self.documents) > 120000:
            raise ValueError("document packet too large")
        return self


class DecisionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Decision
    evidence: Annotated[list[DocumentID], Field(min_length=1, max_length=5)]

    @field_validator("evidence")
    @classmethod
    def distinct_evidence(cls, ids: list[str]) -> list[str]:
        if len(ids) != len(set(ids)):
            raise ValueError("evidence IDs must be unique")
        return ids

    def validate_against(self, case: CaseRequest) -> None:
        supplied = {item.id for item in case.documents}
        if not set(self.evidence).issubset(supplied):
            raise ValueError("unknown evidence ID")
