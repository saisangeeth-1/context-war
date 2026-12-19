"""Run a small reproducible paired benchmark after confirming free-tier quota."""

import argparse
import asyncio
import json
from dataclasses import asdict
from statistics import mean
from time import perf_counter

from dotenv import dotenv_values

from backend.app.engine import ProofFirstProvider
from backend.app.providers import (CallMetrics, GeminiExtractor, GeminiProvider, ProviderError,
                                   ProviderUnavailable, Settings)
from backend.app.scoring import score

from .cases import CASES, REPRESENTATIVE, LabelledCase


async def measure(item: LabelledCase, settings: Settings, mode: str, allow_fallback: bool) -> dict:
    calls: list[CallMetrics] = []
    baseline = GeminiProvider(settings, observe=calls.append)
    started = perf_counter()
    response = error = fallback_reason = None
    verified = False
    try:
        if mode == "baseline":
            response = await baseline.decide(item.packet)
        else:
            engine = ProofFirstProvider(GeminiExtractor(settings, observe=calls.append),
                                        baseline if allow_fallback else None)
            result = await engine.evaluate(item.packet)
            response, fallback_reason = result.response, result.fallback_reason
            verified = result.proof is not None
    except ProviderError as exc:
        error = type(exc).__name__
    latency_ms = round((perf_counter() - started) * 1000, 1)

    correct = response is not None and response.decision == item.decision
    points = score(item.packet, response, item.decision, [set(ids) for ids in item.evidence]) if response else 0.0
    return {
        "case": item.packet.case_id,
        "mode": mode,
        "expected_decision": item.decision,
        "accepted_evidence": [sorted(ids) for ids in item.evidence],
        "response": response.model_dump() if response else None,
        "error": error,
        "decision_correct": correct,
        "score": points,
        "evidence_score": points - 40 * correct,
        "latency_ms": latency_ms,
        "verified": verified,
        "fallback": mode == "proof_first" and any(call.purpose == "baseline" for call in calls),
        "fallback_reason": fallback_reason,
        "calls": [asdict(call) for call in calls],
    }


def summarize(rows: list[dict]) -> dict:
    tokens = [call["tokens"]["total_tokens"] for row in rows for call in row["calls"]
              if "total_tokens" in call["tokens"]]
    return {
        "attempted": len(rows),
        "decision_accuracy": mean(row["decision_correct"] for row in rows),
        "mean_score": mean(row["score"] for row in rows),
        "mean_evidence_score": mean(row["evidence_score"] for row in rows),
        "invalid_response_rate": mean(row["response"] is None for row in rows),
        "mean_latency_ms": round(mean(row["latency_ms"] for row in rows), 1),
        "provider_calls": sum(len(row["calls"]) for row in rows),
        "calls_reporting_tokens": len(tokens),
        "total_reported_tokens": sum(tokens) if tokens else None,
        "fallback_frequency": mean(row["fallback"] for row in rows),
    }


async def run(settings: Settings, selected: list[LabelledCase], fallback_limit: int) -> dict:
    rows = []
    halted = False
    for item in selected:
        for mode in ("baseline", "proof_first"):
            row = await measure(item, settings, mode, fallback_limit > 0)
            rows.append(row)
            fallback_limit -= row["fallback"]
            if row["error"] == ProviderUnavailable.__name__:
                halted = True
                break
        if halted:
            break
    return {"model": settings.model, "halted_on_provider_error": halted, "cases": rows,
            "summary": {mode: summarize(mode_rows) for mode in ("baseline", "proof_first")
                        if (mode_rows := [row for row in rows if row["mode"] == mode])}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirmed-free-tier", action="store_true", help="Confirm unbilled quota for this run")
    parser.add_argument("--case", action="append", choices=[case.packet.case_id for case in CASES],
                        help="Select a case (repeat to select multiple)")
    parser.add_argument("--fallback-limit", type=int, choices=range(3), default=2)
    args = parser.parse_args()
    if not args.confirmed_free_tier:
        parser.error("confirm remaining free-tier quota and disabled paid billing before running")
    ids = set(args.case or REPRESENTATIVE)
    selected = [case for case in CASES if case.packet.case_id in ids]
    if len(selected) > 3:
        parser.error("select at most three cases per run")
    settings = Settings.from_env()
    local_key = (dotenv_values(".env", interpolate=False).get("GEMINI_API_KEY") or "").strip()
    if not local_key or settings.api_key != local_key:
        parser.error("the active key must match the ignored local .env")
    result = asyncio.run(run(settings, selected, args.fallback_limit))
    print(json.dumps(result, indent=2))
    if result["halted_on_provider_error"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
