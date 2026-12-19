import asyncio
import os
from dataclasses import dataclass
from typing import Protocol

import httpx
from dotenv import load_dotenv
from pydantic import ValidationError

from .prompts import BASELINE_PROMPT
from .schemas import CaseRequest, DecisionResponse

GEMINI_URL = "https://generativelanguage.googleapis.com/v1/interactions"


class ProviderError(Exception):
    """Sanitized upstream failure. Never includes keys or raw upstream content."""


class ProviderUnavailable(ProviderError):
    pass


class ProviderInvalidResponse(ProviderError):
    pass


class DecisionProvider(Protocol):
    async def decide(self, case: CaseRequest) -> DecisionResponse: ...


@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str
    timeout: float

    @classmethod
    def from_env(cls):
        load_dotenv()
        return cls(
            api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            timeout=float(os.getenv("MODEL_TIMEOUT_SECONDS", "25")),
        )


class GeminiProvider:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def decide(self, case: CaseRequest) -> DecisionResponse:
        if not self.settings.api_key:
            raise ProviderUnavailable("Gemini is not configured.")
        payload = {
            "model": self.settings.model,
            "input": case.model_dump_json(),
            "system_instruction": BASELINE_PROMPT,
            "store": False,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": {
                    "type": "object",
                    "properties": {
                        "decision": {"type": "string", "enum": ["eligible", "ineligible", "insufficient_info"]},
                        "evidence": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 5},
                    },
                    "required": ["decision", "evidence"],
                },
            },
        }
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
        except (httpx.HTTPError, TimeoutError):
            raise ProviderUnavailable("Model unavailable; check credentials, quota and service status.") from None

        try:
            interaction = response.json()
            if interaction["status"] != "completed":
                raise ValueError("incomplete model interaction")
            # Use only final model output, never private thought or tool content.
            outputs = [step for step in interaction["steps"] if step["type"] == "model_output"]
            text = "".join(part["text"] for part in outputs[-1]["content"] if part["type"] == "text")
            output = DecisionResponse.model_validate_json(text)
            output.validate_against(case)
            return output
        except (KeyError, IndexError, TypeError, ValueError, ValidationError):
            raise ProviderInvalidResponse("Model returned an invalid decision or evidence.") from None
