"""OpenAI vision adapter for scanned-page transcription.

Constructed lazily, like the other OpenAI adapters. SDK retries are disabled:
the service owns the bounded retry policy and each attempt costs money.
"""

import base64

from agent.llm.structured_openai import complete_structured
from ingestion.page_images import PageImage
from ingestion.transcription import (
    SYSTEM_INSTRUCTION,
    USER_INSTRUCTION,
    PageTranscription,
    ProviderMetadata,
    ProviderUnavailableError,
)


class OpenAITranscriptionProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float,
        max_output_tokens: int,
        reasoning_effort: str | None,
    ) -> None:
        if not api_key:
            raise ProviderUnavailableError("Transcription provider is not configured.")
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_output_tokens = max_output_tokens
        # Page images are user documents: ask the API not to retain them.
        self._request_options: dict[str, object] = {"store": False}
        if reasoning_effort:
            self._request_options["reasoning"] = {"effort": reasoning_effort}
        self._client = None  # constructed lazily on first call

    def _get_client(self):  # type: ignore[no-untyped-def]
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:  # pragma: no cover - dependency always installed
                raise ProviderUnavailableError(
                    "Transcription provider dependency is unavailable."
                ) from exc
            self._client = OpenAI(
                api_key=self._api_key, timeout=self._timeout_seconds, max_retries=0
            )
        return self._client

    async def transcribe_page(
        self, image: PageImage
    ) -> tuple[PageTranscription, ProviderMetadata]:
        encoded = base64.b64encode(image.data).decode("ascii")
        return await complete_structured(
            self._get_client(),
            model=self._model,
            system_instruction=SYSTEM_INSTRUCTION,
            user_content=[
                {"type": "input_text", "text": USER_INSTRUCTION},
                {
                    "type": "input_image",
                    "image_url": f"data:{image.media_type};base64,{encoded}",
                    "detail": "high",
                },
            ],
            output_type=PageTranscription,
            max_output_tokens=self._max_output_tokens,
            request_options=self._request_options,
        )
