"""Shared AWS Strands Agents runtime helper with Bedrock integration and safe fallback."""

from __future__ import annotations

import time
from typing import Any, Callable, TypeVar

from pydantic import BaseModel
from strands import Agent
from strands.models.bedrock import BedrockModel

from config import CONFIG

TModel = TypeVar("TModel", bound=BaseModel)


def build_bedrock_model() -> BedrockModel | None:
    """Create a Strands BedrockModel only when AWS credentials are configured."""
    if not CONFIG.has_aws_credentials:
        return None
    return BedrockModel(
        model_id=CONFIG.bedrock_model_id,
        region_name=CONFIG.aws_region,
        temperature=0.1,
    )


def run_strands_agent_with_fallback(
    *,
    agent_name: str,
    system_prompt: str,
    prompt: str,
    tools: list[Any],
    output_schema: type[TModel],
    deterministic_fallback: Callable[[], TModel],
    prefer_bedrock: bool = True,
) -> tuple[TModel, dict[str, Any]]:
    """
    Execute a real AWS Strands Agent using BedrockModel when configured,
    or fall back safely to the deterministic tool-grounded execution path.
    """
    started = time.perf_counter()
    if prefer_bedrock:
        try:
            bedrock_model = build_bedrock_model()
            if bedrock_model is not None:
                agent = Agent(
                    name=agent_name,
                    model=bedrock_model,
                    tools=tools,
                    system_prompt=system_prompt,
                    structured_output_model=output_schema,
                    callback_handler=None,
                )
                result = agent(prompt)
                elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
                structured = getattr(result, "structured_output", None)
                if isinstance(structured, output_schema):
                    return structured, {
                        "agent_name": agent_name,
                        "execution_mode": "AWS_BEDROCK_STRANDS_AGENT",
                        "model_id": CONFIG.bedrock_model_id,
                        "tools_registered": [getattr(t, "__name__", str(t)) for t in tools],
                        "latency_ms": elapsed_ms,
                        "fallback_reason": None,
                    }
                raise RuntimeError("Strands agent returned empty structured output.")
        except Exception as exc:
            fallback_output = deterministic_fallback()
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            return fallback_output, {
                "agent_name": agent_name,
                "execution_mode": "STRANDS_TOOL_GROUNDED_FALLBACK",
                "model_id": "deterministic-tools",
                "tools_registered": [getattr(t, "__name__", str(t)) for t in tools],
                "latency_ms": elapsed_ms,
                "fallback_reason": f"Bedrock invocation unavailable ({exc}); executed Strands @tool directly.",
            }

    fallback_output = deterministic_fallback()
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return fallback_output, {
        "agent_name": agent_name,
        "execution_mode": "STRANDS_TOOL_GROUNDED_FALLBACK",
        "model_id": "deterministic-tools",
        "tools_registered": [getattr(t, "__name__", str(t)) for t in tools],
        "latency_ms": elapsed_ms,
        "fallback_reason": "AWS Bedrock credentials not configured; executed Strands @tool directly.",
    }
