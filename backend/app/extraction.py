import re
from collections.abc import Callable
from decimal import Decimal
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .schemas import CaseRequest


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Quote = Annotated[str, Field(min_length=1, max_length=1200)]
Kind = Literal["number", "boolean", "category"]
Operator = Literal["eq", "ne", "lt", "lte", "gt", "gte", "in", "not_in"]
NUMBER = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
QUOTED_NUMBER = re.compile(r"(?<![\w+.-])(?<![0-9],)[+-]?[0-9]+(?:\.[0-9]+)?(?![\w]|[.,][0-9])")
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Citation(Record):
    document_id: Text
    quote: Quote


class Predicate(Record):
    field: Text
    kind: Kind
    op: Operator
    values: Annotated[list[Text], Field(min_length=1, max_length=16)]
    source: Citation


class ExceptionRule(Record):
    # All predicates in a single exception must hold.
    predicates: Annotated[list[Predicate], Field(min_length=1, max_length=8)]


class Condition(Record):
    requirement: Predicate
    exceptions: Annotated[list[ExceptionRule], Field(max_length=8)]


class Policy(Record):
    family: Text
    opportunity: Text
    stage: Literal["final", "draft"]
    source: Citation
    supersedes: Annotated[list[Citation], Field(max_length=8)]
    conditions: Annotated[list[Condition], Field(max_length=16)]


class Fact(Record):
    student: Text
    opportunity: Annotated[str, Field(max_length=240)]
    field: Text
    kind: Kind
    value: Text
    authority: Literal["official", "informal"]
    source: Citation
    supersedes: Annotated[list[Citation], Field(max_length=8)]


class Issue(Record):
    kind: Literal["missing", "conflict", "unsupported"]
    detail: Text
    sources: Annotated[list[Citation], Field(max_length=8)]


class Extraction(Record):
    student: Text
    opportunity: Text
    policies: Annotated[list[Policy], Field(max_length=20)]
    facts: Annotated[list[Fact], Field(max_length=80)]
    issues: Annotated[list[Issue], Field(max_length=20)]

    def validate_against(self, case: CaseRequest) -> None:
        documents = {document.id: document.text for document in case.documents}
        if any(target.casefold() not in case.question.casefold() for target in (self.student, self.opportunity)):
            raise ValueError("Target names must appear in the question")

        def check(source: Citation) -> None:
            if not source.quote.strip() or source.quote not in documents.get(source.document_id, ""):
                raise ValueError("Unknown document or unmatched quotation")

        for policy in self.policies:
            for source in [policy.source, *policy.supersedes]:
                check(source)
            for condition in policy.conditions:
                if condition.requirement.source.document_id != policy.source.document_id:
                    raise ValueError("A requirement must cite its policy document")
                check_predicate(condition.requirement, check)
                for exception in condition.exceptions:
                    for predicate in exception.predicates:
                        check_predicate(predicate, check)

        for fact in self.facts:
            check(fact.source)
            check_literal(fact.kind, fact.value, fact.source.quote)
            for source in fact.supersedes:
                check(source)
        for issue in self.issues:
            for source in issue.sources:
                check(source)


def normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def typed_value(kind: Kind, value: str) -> Decimal | bool | str:
    if kind == "number":
        if not NUMBER.fullmatch(value) or len(value) > 40:
            raise ValueError("Unsupported numeric literal")
        return Decimal(value)
    if kind == "boolean":
        if value not in ("true", "false"):
            raise ValueError("Invalid boolean literal")
        return value == "true"
    return normalized(value)


def check_literal(kind: Kind, value: str, quote: str) -> None:
    parsed = typed_value(kind, value)
    if kind == "number":
        digits = (Decimal(token) for token in QUOTED_NUMBER.findall(quote) if len(token) <= 40)
        words = set(re.findall(r"\b\w+\b", quote.casefold()))
        if parsed not in digits and not any(word in words and parsed == index for index, word in enumerate(NUMBER_WORDS)):
            raise ValueError("Numeric value missing from its quotation")
    if kind == "category":
        pattern = r"(?<!\w)" + re.escape(str(parsed)) + r"(?!\w)"
        if not re.search(pattern, normalized(quote)):
            raise ValueError("Categorical value missing from its quotation")


def check_predicate(predicate: Predicate, check: Callable[[Citation], None]) -> None:
    check(predicate.source)
    membership = predicate.op in {"in", "not_in"}
    if (membership and predicate.kind != "category") or (not membership and len(predicate.values) != 1):
        raise ValueError("Unsupported predicate operands")
    if predicate.op in {"lt", "lte", "gt", "gte"} and predicate.kind != "number":
        raise ValueError("Ordering requires numeric operands")
    for value in predicate.values:
        check_literal(predicate.kind, value, predicate.source.quote)


class Extractor(Protocol):
    async def extract(self, case: CaseRequest) -> Extraction: ...
