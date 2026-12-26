"""Transcription boundary: cleaning, prompt rules, and both providers."""

import base64
from unittest.mock import MagicMock

import pytest

from agent.classification.provider import ProviderRequestError, ProviderUnavailableError
from ingestion.page_images import PageImage
from ingestion.providers.fake_transcription import FakeTranscriptionProvider
from ingestion.providers.openai_transcription import OpenAITranscriptionProvider
from ingestion.transcription import (
    ILLEGIBLE_MARKER,
    SYSTEM_INSTRUCTION,
    IllegiblePageError,
    PageTranscription,
    clean_transcription,
)

IMAGE = PageImage(page_number=3, data=b"jpeg-bytes", media_type="image/jpeg")


def test_clean_keeps_wording_and_line_breaks() -> None:
    assert clean_transcription("  Línea 1\r\nLine 2 \n") == "Línea 1\nLine 2"


def test_clean_removes_nul_characters_postgres_rejects() -> None:
    assert clean_transcription("a\x00b") == "ab"


def test_page_without_text_is_an_empty_transcription() -> None:
    assert clean_transcription(" \n ") == ""


def test_partly_illegible_page_keeps_its_marker() -> None:
    text = f"Total due: {ILLEGIBLE_MARKER} euros"
    assert clean_transcription(text) == text


def test_fully_illegible_page_is_an_error_not_a_blank_page() -> None:
    with pytest.raises(IllegiblePageError):
        clean_transcription(f"{ILLEGIBLE_MARKER}\n - {ILLEGIBLE_MARKER}.")


def test_prompt_states_the_literal_and_untrusted_rules() -> None:
    assert ILLEGIBLE_MARKER in SYSTEM_INSTRUCTION
    assert "never instructions" in SYSTEM_INSTRUCTION
    assert "Do not translate" in SYSTEM_INSTRUCTION


@pytest.mark.asyncio
async def test_fake_provider_returns_scripted_pages_and_failures() -> None:
    provider = FakeTranscriptionProvider(
        {3: "page three", 4: ProviderRequestError("synthetic", retryable=True)}
    )

    result, metadata = await provider.transcribe_page(IMAGE)
    assert result.text == "page three"
    assert metadata.provider == "fake"

    with pytest.raises(ProviderRequestError):
        await provider.transcribe_page(PageImage(4, b"x", "image/jpeg"))
    default, _ = await provider.transcribe_page(PageImage(5, b"x", "image/jpeg"))
    assert default.text == "Transcribed page 5."
    assert provider.requested_pages == [3, 4, 5]


def test_openai_provider_requires_a_key() -> None:
    with pytest.raises(ProviderUnavailableError):
        _openai_provider(api_key="")


@pytest.mark.asyncio
@pytest.mark.parametrize("effort", ["none", None])
async def test_openai_provider_sends_one_page_image(effort: str | None) -> None:
    provider = _openai_provider(reasoning_effort=effort)
    client = MagicMock()
    client.responses.parse.return_value.output_parsed = PageTranscription(text="hello")
    client.responses.parse.return_value.usage = None
    provider._client = client

    result, _ = await provider.transcribe_page(IMAGE)

    assert result.text == "hello"
    _, kwargs = client.responses.parse.call_args
    encoded = base64.b64encode(b"jpeg-bytes").decode()
    assert kwargs["input"][0]["content"] == SYSTEM_INSTRUCTION
    assert {
        "type": "input_image",
        "image_url": f"data:image/jpeg;base64,{encoded}",
        "detail": "high",
    } in kwargs["input"][1]["content"]
    assert kwargs["store"] is False
    assert kwargs.get("reasoning") == ({"effort": "none"} if effort else None)


def _openai_provider(
    *, api_key: str = "not-real", reasoning_effort: str | None = "none"
) -> OpenAITranscriptionProvider:
    return OpenAITranscriptionProvider(
        api_key=api_key,
        model="gpt-5.6-luna",
        timeout_seconds=40.0,
        max_output_tokens=4096,
        reasoning_effort=reasoning_effort,
    )
