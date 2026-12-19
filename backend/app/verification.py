import re
from collections.abc import Iterable
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from itertools import combinations
from operator import eq, ge, gt, le, lt, ne
from typing import Literal, TypeVar

from .extraction import Condition, Extraction, Fact, Policy, Predicate, normalized, typed_value
from .schemas import CaseRequest, DecisionResponse


EvidenceSet = frozenset[str]
Alternatives = tuple[EvidenceSet, ...]
Outcome = Literal["pass", "fail", "unknown"]
COMPARISONS = {"eq": eq, "ne": ne, "lt": lt, "lte": le, "gt": gt, "gte": ge}
MAX_EVIDENCE = 5
MAX_PROOF_ALTERNATIVES = 512
Record = TypeVar("Record", Fact, Policy)
REPLACEMENT = re.compile(r"\b(?:correct(?:ion|ed|s)|replac(?:e|es|ing|ed|ement)|supersed(?:e|es|ing|ed)|amend(?:s|ed|ment)|erratum)\b", re.I)


class CannotVerify(ValueError):
    """The extraction or bounded proof search cannot support a safe verdict."""


@dataclass(frozen=True)
class ConditionProof:
    field: str
    outcome: Outcome
    alternatives: Alternatives
    predicate: Predicate | None = None
    premises: tuple["ConditionProof", ...] = ()


@dataclass(frozen=True)
class VerifiedDecision:
    response: DecisionResponse
    conditions: tuple[ConditionProof, ...]
    proof: ConditionProof


def evidence_key(ids: EvidenceSet) -> tuple[int, tuple[str, ...]]:
    return len(ids), tuple(sorted(ids))


def alternatives(options: Iterable[EvidenceSet]) -> Alternatives:
    # A strict superset cannot improve any later union. Over-limit alternatives
    # cannot shrink during a union, but their outcome is still known.
    smallest = []
    for ids in sorted({ids for ids in options if len(ids) <= MAX_EVIDENCE}, key=evidence_key):
        if not any(existing <= ids for existing in smallest):
            smallest.append(ids)
            if len(smallest) > MAX_PROOF_ALTERNATIVES:
                raise CannotVerify("proof search limit")
    return tuple(smallest)


def merge(groups: Iterable[Alternatives]) -> Alternatives:
    result = (frozenset(),)
    for group in groups:
        result = alternatives(left | right for left in result for right in group)
        if not result:
            break
    return result


def current_records(records: list[Record]) -> list[Record]:
    # Callers group records by field or policy family before resolving links.
    superseded = set()
    graph = TopologicalSorter()
    for index, record in enumerate(records):
        graph.add(index)
        for citation in record.supersedes:
            targets = [i for i, old in enumerate(records) if old.source == citation]
            if len(targets) != 1 or targets[0] == index:
                raise CannotVerify("unresolved supersession link")
            target = targets[0]
            if citation.document_id == record.source.document_id:
                raise CannotVerify("same-document supersession")
            if isinstance(record, Policy) and record.stage != "final":
                raise CannotVerify("draft cannot supersede a policy")
            if normalized(record.opportunity) != normalized(records[target].opportunity):
                raise CannotVerify("correction crosses fact scope")
            old_id = r"(?<!\w)" + re.escape(citation.document_id) + r"(?!\w)"
            if not REPLACEMENT.search(record.source.quote) or not re.search(old_id, record.source.quote):
                raise CannotVerify("replacement does not explicitly identify the prior document")
            graph.add(index, target)
            superseded.add(target)
    try:
        tuple(graph.static_order())
    except CycleError:
        raise CannotVerify("cyclic supersession") from None
    return [record for index, record in enumerate(records) if index not in superseded]


def match(predicate: Predicate, value) -> bool:
    expected = [typed_value(predicate.kind, item) for item in predicate.values]
    if predicate.op == "in":
        return value in expected
    if predicate.op == "not_in":
        return value not in expected
    return COMPARISONS[predicate.op](value, expected[0])


def predicate_proof(predicate: Predicate, facts: list[Fact]) -> ConditionProof:
    field = normalized(predicate.field)
    records = [fact for fact in facts if normalized(fact.field) == field]
    if any(fact.kind != predicate.kind for fact in records):
        raise CannotVerify("inconsistent fact types")
    source = frozenset({predicate.source.document_id})
    records = current_records(records)
    if not records:
        return ConditionProof(field, "unknown", (source,), predicate)
    readings = [(typed_value(fact.kind, fact.value), fact.source.document_id) for fact in records]
    if len({value for value, _ in readings}) > 1:
        conflicts = (source | {left, right} for (a, left), (b, right) in combinations(readings, 2) if a != b)
        return ConditionProof(field, "unknown", alternatives(conflicts), predicate)
    outcome = "pass" if match(predicate, readings[0][0]) else "fail"
    # A verified correction's own excerpt must state the corrected value and
    # identify the old record. The superseded reading is irrelevant to this proof.
    return ConditionProof(field, outcome, alternatives(source | {doc} for _, doc in readings), predicate)


def conjunction(proofs: list[ConditionProof], field: str) -> ConditionProof:
    for outcome in ("fail", "unknown"):
        selected = [proof for proof in proofs if proof.outcome == outcome]
        if selected:
            return ConditionProof(field, outcome, alternatives(ids for p in selected for ids in p.alternatives),
                                  premises=tuple(proofs))
    return ConditionProof(field, "pass", merge(proof.alternatives for proof in proofs), premises=tuple(proofs))


def condition_proof(condition: Condition, facts: list[Fact]) -> ConditionProof:
    base = predicate_proof(condition.requirement, facts)
    exception_proofs = [conjunction([predicate_proof(p, facts) for p in exception.predicates], base.field)
                        for exception in condition.exceptions]
    base_source = frozenset({condition.requirement.source.document_id})
    passing = [ids | base_source for proof in exception_proofs if proof.outcome == "pass"
               for ids in proof.alternatives]
    if base.outcome == "pass" or any(proof.outcome == "pass" for proof in exception_proofs):
        if base.outcome == "pass":
            passing.extend(base.alternatives)
        return ConditionProof(base.field, "pass", alternatives(passing), base.predicate, (base, *exception_proofs))
    unknown_exceptions = [proof for proof in exception_proofs if proof.outcome == "unknown"]
    if base.outcome == "unknown" or unknown_exceptions:
        # Unknown exceptions are material when the base condition cannot pass.
        # Cite a concrete gap and the facts that show why its path matters.
        if base.outcome == "unknown":
            return base
        gaps = alternatives(ids for proof in unknown_exceptions for ids in proof.alternatives)
        return ConditionProof(base.field, "unknown", merge((base.alternatives, gaps)), base.predicate,
                              (base, *exception_proofs))
    return ConditionProof(base.field, "fail", merge([base.alternatives, *(p.alternatives for p in exception_proofs)]),
                          base.predicate, (base, *exception_proofs))


def policy_signature(policy: Policy) -> frozenset:
    def signature(predicate: Predicate):
        return (normalized(predicate.field), predicate.kind, predicate.op,
                frozenset(typed_value(predicate.kind, value) for value in predicate.values))

    return frozenset((signature(condition.requirement),
                      frozenset(frozenset(signature(p) for p in rule.predicates) for rule in condition.exceptions))
                     for condition in policy.conditions)


def verify(case: CaseRequest, extraction: Extraction) -> VerifiedDecision:
    extraction.validate_against(case)
    if any(issue.kind == "unsupported" for issue in extraction.issues):
        raise CannotVerify("unsupported extraction")
    student = normalized(extraction.student)
    opportunity = normalized(extraction.opportunity)
    facts = [fact for fact in extraction.facts if normalized(fact.student) == student
             and normalized(fact.opportunity) in ("", opportunity) and fact.authority == "official"]
    families: dict[str, list[Policy]] = {}
    for policy in extraction.policies:
        if normalized(policy.opportunity) == opportunity:
            families.setdefault(normalized(policy.family), []).append(policy)
    if not families:
        raise CannotVerify("no cited policy")

    conditions = []
    family_proofs = []
    for family, policies in sorted(families.items()):
        final = [policy for policy in current_records(policies) if policy.stage == "final"]
        if not final:
            family_proofs.append(ConditionProof(family, "unknown", alternatives(
                frozenset({policy.source.document_id}) for policy in policies)))
            continue
        if any(not policy.conditions for policy in final):
            raise CannotVerify("empty final policy")
        signatures = [policy_signature(policy) for policy in final]
        if len(set(signatures)) > 1:
            conflicts = (frozenset({final[i].source.document_id, final[j].source.document_id})
                         for i, j in combinations(range(len(final)), 2) if signatures[i] != signatures[j])
            family_proofs.append(ConditionProof(family, "unknown", alternatives(conflicts)))
            continue
        candidate_proofs = []
        for policy in final:
            proofs = [condition_proof(condition, facts) for condition in policy.conditions]
            conditions.extend(proofs)
            candidate_proofs.append(conjunction(proofs, family))
        if len({proof.outcome for proof in candidate_proofs}) != 1:
            raise CannotVerify("inconsistent equivalent policy evaluations")
        family_proofs.append(ConditionProof(family, candidate_proofs[0].outcome, alternatives(
            ids for proof in candidate_proofs for ids in proof.alternatives), premises=tuple(candidate_proofs)))

    combined = conjunction(family_proofs, opportunity)
    if combined.outcome == "pass" and any(issue.kind != "unsupported" for issue in extraction.issues):
        raise CannotVerify("extraction reports unresolved issues for a passing case")
    if not combined.alternatives or not combined.alternatives[0]:
        raise CannotVerify("no complete proof within five evidence IDs")
    decision = {"pass": "eligible", "fail": "ineligible", "unknown": "insufficient_info"}[combined.outcome]
    response = DecisionResponse(decision=decision, evidence=sorted(combined.alternatives[0]))
    response.validate_against(case)
    return VerifiedDecision(response, tuple(conditions or family_proofs), combined)
