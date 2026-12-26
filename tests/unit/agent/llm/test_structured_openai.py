"""Shared OpenAI call against the real SDK with a stubbed HTTP transport."""

import json
from collections.abc import Callable

import httpx
import pytest
from openai import OpenAI
from pydantic import BaseModel

from agent.classification.provider import ProviderRequestError
from agent.llm.structured_openai import complete_structured


class _Out(BaseModel):
    text: str


def _body(text: str, *, status: str = "completed") -> dict[str, object]:
    return {
        "id": "resp_1",
        "object": "response",
        "created_at": 0,
        "model": "m",
        "status": status,
        "incomplete_details": {"reason": "max_output_tokens"}
        if status == "incomplete"
        else None,
        "output": [
            {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "status": status,
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ],
        "parallel_tool_calls": False,
        "tool_choice": "auto",
        "tools": [],
    }


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> OpenAI:
    return OpenAI(
        api_key="not-real",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


async def _call(client: OpenAI, **kwargs: object) -> _Out:
    result, _ = await complete_structured(
        client,
        model="m",
        system_instruction="system",
        user_content=kwargs.pop("user_content", "user"),  # type: ignore[arg-type]
        output_type=_Out,
        max_output_tokens=10,
        **kwargs,  # type: ignore[arg-type]
    )
    return result


@pytest.mark.asyncio
async def test_content_parts_and_request_options_reach_the_request() -> None:
    seen: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_body('{"text": "ok"}'))

    part = {
        "type": "input_image",
        "image_url": "data:image/jpeg;base64,AA==",
        "detail": "high",
    }
    result = await _call(
        _client(handler), user_content=[part], request_options={"store": False}
    )

    assert result.text == "ok"
    assert seen[0]["input"][1] == {"role": "user", "content": [part]}  # type: ignore[index]
    assert seen[0]["store"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ['{"text": "cut of', '{"text": "looks whole"}'])
async def test_incomplete_output_is_a_retryable_failure(text: str) -> None:
    client = _client(
        lambda _request: httpx.Response(200, json=_body(text, status="incomplete"))
    )

    with pytest.raises(ProviderRequestError) as excinfo:
        await _call(client)

    assert excinfo.value.retryable


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("model", "expected"),
    [("gpt-6-luna", {"effort": "none"}), ("gpt-4o-mini", None)],
)
async def test_luna_models_are_called_with_reasoning_off(
    model: str, expected: dict[str, str] | None
) -> None:
    """Luna reasons at `medium` by default, which spends the output limit.
    Models without reasoning reject the field."""
    seen: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_body('{"text": "ok"}'))

    await complete_structured(
        _client(handler),
        model=model,
        system_instruction="system",
        user_content="user",
        output_type=_Out,
        max_output_tokens=10,
    )

    assert seen[0].get("reasoning") == expected
