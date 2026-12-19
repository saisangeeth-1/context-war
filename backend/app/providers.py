import asyncio
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from time import perf_counter
from typing import Protocol

import httpx
from dotenv import load_dotenv
from pydantic import ValidationError

from .extraction import Extraction
from .prompts import BASELINE_PROMPT, EXTRACTION_PROMPT
from .schemas import CaseRequest, DecisionResponse

GEMINI_URL = "https://generativelanguage.googleapis.com/v1/interactions"


class ProviderError(Exception):
    """Sanitized upstream failure. Never includes keys or raw upstream content."""


class ProviderUnavailable(ProviderError):
    pass


class ProviderInvalidResponse(ProviderError):
    pass


class ProviderInvalidInteraction(ProviderInvalidResponse):
    pass


class DecisionProvider(Protocol):
    async def decide(self, case: CaseRequest) -> DecisionResponse: ...


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    model: str
    timeout: float
    mode: str = "baseline"

    @classmethod
    def from_env(cls):
        load_dotenv()
        return cls(
            api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            timeout=float(os.getenv("MODEL_TIMEOUT_SECONDS", "25")),
            mode=os.getenv("CONTEXT_WAR_MODE", "baseline"),
        )


@dataclass(frozen=True)
class CallMetrics:
    purpose: str
    duration_ms: float
    http_status: int | None
    tokens: dict[str, int]


TOKEN_FIELDS = ("total_input_tokens", "total_output_tokens", "total_thought_tokens",
                "total_cached_tokens", "total_tool_use_tokens", "total_tokens")


BASELINE_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["eligible", "ineligible", "insufficient_info"]},
        "evidence": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 5},
    },
    "required": ["decision", "evidence"],
}


class GeminiClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None,
                 observe: Callable[[CallMetrics], None] | None = None):
        self.settings = settings
        self.transport = transport
        self.observe = observe

    async def request(self, case: CaseRequest, prompt: str, schema: dict, purpose: str) -> str:
        if not self.settings.api_key:
            raise ProviderUnavailable("Gemini is not configured.")
        payload = {
            "model": self.settings.model,
            "input": case.model_dump_json(),
            "system_instruction": prompt,
            "store": False,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": schema,
            },
        }
        start = perf_counter()
        response = None
        tokens = {}
        try:
            async with asyncio.timeout(self.settings.timeout):
                async with httpx.AsyncClient(
                    timeout=self.settings.timeout, transport=self.transport, follow_redirects=False,
                ) as client:
                    response = await client.post(
                        GEMINI_URL, json=payload,
                        headers={"x-goog-api-key": self.settings.api_key},
                    )
                    response.raise_for_status()
            interaction = response.json()
            usage = interaction.get("usage") if isinstance(interaction, dict) else None
            if isinstance(usage, dict):
                tokens = {name: usage[name] for name in TOKEN_FIELDS if type(usage.get(name)) is int}
            if interaction["status"] != "completed":
                raise ValueError("incomplete model interaction")
            # Use only final model output, never private thought or tool content.
            outputs = [step for step in interaction["steps"] if step["type"] == "model_output"]
            return "".join(part["text"] for part in outputs[-1]["content"] if part["type"] == "text")
        except (httpx.HTTPError, TimeoutError):
            raise ProviderUnavailable("Model unavailable; check credentials, quota and service status.") from None
        except (KeyError, IndexError, TypeError, ValueError):
            raise ProviderInvalidInteraction("Model returned an invalid interaction.") from None
        finally:
            if self.observe is not None:
                self.observe(CallMetrics(purpose, (perf_counter() - start) * 1000,
                                         response.status_code if response is not None else None, tokens))


class GeminiProvider(GeminiClient):
    async def decide(self, case: CaseRequest) -> DecisionResponse:
        text = await self.request(case, BASELINE_PROMPT, BASELINE_SCHEMA, "baseline")
        try:
            output = DecisionResponse.model_validate_json(text)
            output.validate_against(case)
            return output
        except ValueError:
            raise ProviderInvalidResponse("Model returned an invalid decision or evidence.") from None


def extraction_wire_schema() -> dict:
    schema = Extraction.model_json_schema()

    def remove_array_maxima(node: dict) -> None:
        # Gemini expands bounded arrays when compiling the response grammar.
        # Pydantic still enforces all array bounds on returned claims.
        if node.get("type") == "array":
            node.pop("maxItems", None)
        for child in node.values():
            if isinstance(child, dict):
                remove_array_maxima(child)

    remove_array_maxima(schema)
    return schema


EXTRACTION_SCHEMA = extraction_wire_schema()


class GeminiExtractor(GeminiClient):
    async def extract(self, case: CaseRequest) -> Extraction:
        text = await self.request(case, EXTRACTION_PROMPT, EXTRACTION_SCHEMA, "extraction")
        try:
            return Extraction.model_validate_json(text)
        except ValidationError:
            raise ProviderInvalidResponse("Model returned an invalid extraction.") from None
