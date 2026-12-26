"""Scanned-page transcription evaluator.

Renders known text to image-only PDF pages, sends them through the production
page renderer and a `TranscriptionProvider`, and compares the result with the
known text. Reports character and word error rates, and the share of expected
quotes found verbatim, which is what citation validation depends on.

The default run is offline: it scores hand-written sample outputs, so it checks
the evaluator and the rendering path, not a model. `--live` calls the configured
OpenAI model, costs money, and requires `--confirm-paid-calls`.
"""

import argparse
import asyncio
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf

from agent.classification.validation import normalize_whitespace
from ingestion.page_images import render_page_images
from ingestion.pdf_parser import parse_pdf
from ingestion.providers.fake_transcription import FakeTranscriptionProvider
from ingestion.transcription import (
    IllegiblePageError,
    ProviderRequestError,
    TranscriptionProvider,
    clean_transcription,
)

DATASET = Path(__file__).resolve().parent / "datasets" / "transcription_v1.json"
SCAN_DPI = 200
DEFAULT_FONT_SIZE = 12


@dataclass(frozen=True)
class TranscriptionCase:
    id: str
    language: str
    condition: str
    text: str
    quotes: tuple[str, ...]
    sample_output: str
    font_size: float = DEFAULT_FONT_SIZE
    image_rotation: int = 0


@dataclass(frozen=True)
class CaseResult:
    id: str
    condition: str
    failed: bool
    character_error_rate: float
    word_error_rate: float
    quotes_found: int
    quotes_expected: int
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int | None


@dataclass(frozen=True)
class TranscriptionReport:
    case_count: int
    failure_count: int
    character_error_rate: float
    word_error_rate: float
    quote_match_rate: float
    cases: tuple[CaseResult, ...]


def load_transcription_dataset(path: Path = DATASET) -> list[TranscriptionCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    cases = [
        TranscriptionCase(**{**case, "quotes": tuple(case["quotes"])})
        for case in raw["cases"]
    ]
    for case in cases:
        if not all(quote in case.text for quote in case.quotes):
            raise ValueError(f"case {case.id}: every quote must appear in its text")
    return cases


def edit_distance(expected: Sequence[str], actual: Sequence[str]) -> int:
    """Levenshtein distance over characters or words."""
    previous = list(range(len(actual) + 1))
    for i, left in enumerate(expected, 1):
        current = [i]
        for j, right in enumerate(actual, 1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (left != right),
                )
            )
        previous = current
    return previous[-1]


def build_scanned_pdf(cases: Sequence[TranscriptionCase]) -> bytes:
    """One image-only page per case."""
    document = pymupdf.open()
    for case in cases:
        source = pymupdf.open()
        page = source.new_page()
        if (
            page.insert_textbox((60, 60, 535, 780), case.text, fontsize=case.font_size)
            < 0
        ):
            raise ValueError(f"case {case.id}: text does not fit on one page")
        pixmap = page.get_pixmap(dpi=SCAN_DPI)
        scan = document.new_page()
        scan.insert_image(scan.rect, pixmap=pixmap, rotate=case.image_rotation)
        source.close()
    data: bytes = document.tobytes(deflate=True)
    document.close()
    return data


async def evaluate_transcription(
    cases: Sequence[TranscriptionCase], provider: TranscriptionProvider
) -> TranscriptionReport:
    data = build_scanned_pdf(cases)
    pages = parse_pdf(data, max_pages=len(cases)).pages
    if any(page.text_status != "pending" for page in pages):
        raise ValueError("every evaluation page must be detected as a scan")
    images = render_page_images(data, [page.page_number for page in pages])

    results: list[CaseResult] = []
    character_edits = word_edits = characters = words = 0
    for page_number, case in enumerate(cases, 1):
        text, metadata, failed = "", None, False
        image = images[page_number]
        if image is None:
            raise ValueError(f"case {case.id}: page could not be rendered")
        try:
            transcription, metadata = await provider.transcribe_page(image)
            text = clean_transcription(transcription.text)
        except (ProviderRequestError, IllegiblePageError):
            failed = True

        expected, actual = normalize_whitespace(case.text), normalize_whitespace(text)
        case_characters = edit_distance(expected, actual)
        case_words = edit_distance(expected.split(), actual.split())
        character_edits += case_characters
        word_edits += case_words
        characters += len(expected)
        words += len(expected.split())
        results.append(
            CaseResult(
                id=case.id,
                condition=case.condition,
                failed=failed,
                character_error_rate=round(case_characters / len(expected), 4),
                word_error_rate=round(case_words / len(expected.split()), 4),
                quotes_found=sum(
                    normalize_whitespace(quote) in actual for quote in case.quotes
                ),
                quotes_expected=len(case.quotes),
                input_tokens=metadata.input_tokens if metadata else None,
                output_tokens=metadata.output_tokens if metadata else None,
                latency_ms=metadata.latency_ms if metadata else None,
            )
        )

    return TranscriptionReport(
        case_count=len(results),
        failure_count=sum(result.failed for result in results),
        character_error_rate=round(character_edits / characters, 4),
        word_error_rate=round(word_edits / words, 4),
        quote_match_rate=round(
            sum(result.quotes_found for result in results)
            / sum(result.quotes_expected for result in results),
            4,
        ),
        cases=tuple(results),
    )


def _live_provider(model: str, reasoning_effort: str | None) -> TranscriptionProvider:
    import os

    from ingestion.providers.openai_transcription import OpenAITranscriptionProvider

    return OpenAITranscriptionProvider(
        api_key=os.environ.get("OPENAI_API_KEY", ""),
        model=model,
        timeout_seconds=40.0,
        max_output_tokens=4096,
        reasoning_effort=reasoning_effort,
    )


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="call a real model")
    parser.add_argument("--confirm-paid-calls", action="store_true")
    parser.add_argument("--model", default="gpt-5.6-luna")
    parser.add_argument("--reasoning-effort", default="none")
    parser.add_argument("--output", type=Path, help="also write the JSON report here")
    args = parser.parse_args(argv)

    cases = load_transcription_dataset()
    if args.live and not args.confirm_paid_calls:
        parser.error(
            f"--live makes {len(cases)} paid calls to {args.model}; "
            "add --confirm-paid-calls to run them"
        )
    provider: TranscriptionProvider = (
        _live_provider(args.model, args.reasoning_effort or None)
        if args.live
        else FakeTranscriptionProvider(
            {number: case.sample_output for number, case in enumerate(cases, 1)}
        )
    )
    report = {
        "dataset": "transcription_v1",
        "prediction_source": f"live:{args.model}"
        if args.live
        else "hand-written sample outputs (not a model)",
        **asdict(asyncio.run(evaluate_transcription(cases, provider))),
    }
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
