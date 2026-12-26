"""Deterministic transcription provider for tests and the offline evaluation."""

from collections.abc import Mapping

from ingestion.page_images import PageImage
from ingestion.transcription import PageTranscription, ProviderMetadata


class FakeTranscriptionProvider:
    """Returns scripted text per page number, or raises a scripted error."""

    def __init__(self, pages: Mapping[int, str | Exception] | None = None) -> None:
        self._pages = dict(pages or {})
        self.requested_pages: list[int] = []

    async def transcribe_page(
        self, image: PageImage
    ) -> tuple[PageTranscription, ProviderMetadata]:
        self.requested_pages.append(image.page_number)
        scripted = self._pages.get(
            image.page_number, f"Transcribed page {image.page_number}."
        )
        if isinstance(scripted, Exception):
            raise scripted
        return PageTranscription(text=scripted), ProviderMetadata(
            provider="fake", model="fake-transcription-v1"
        )
