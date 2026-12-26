"""Transcription evaluator: metrics, dataset, and the paid-call guard."""

import pytest

from agent.classification.provider import ProviderRequestError
from evals.transcription_eval import (
    edit_distance,
    evaluate_transcription,
    load_transcription_dataset,
    main,
)
from ingestion.providers.fake_transcription import FakeTranscriptionProvider


def test_edit_distance_counts_insertions_deletions_and_substitutions() -> None:
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance(["a", "b"], []) == 2
    assert edit_distance("", "") == 0


@pytest.mark.asyncio
async def test_perfect_transcription_scores_zero_errors_and_all_quotes() -> None:
    cases = load_transcription_dataset()
    provider = FakeTranscriptionProvider(
        {number: case.text for number, case in enumerate(cases, 1)}
    )

    report = await evaluate_transcription(cases, provider)

    assert report.case_count == len(cases) == 6
    assert report.character_error_rate == 0
    assert report.word_error_rate == 0
    assert report.quote_match_rate == 1
    assert provider.requested_pages == [1, 2, 3, 4, 5, 6]


@pytest.mark.asyncio
async def test_sample_outputs_show_one_wrong_accent_breaks_an_exact_quote() -> None:
    cases = load_transcription_dataset()
    provider = FakeTranscriptionProvider(
        {number: case.sample_output for number, case in enumerate(cases, 1)}
    )

    report = await evaluate_transcription(cases, provider)

    by_id = {result.id: result for result in report.cases}
    assert by_id["en_contract"].character_error_rate == 0
    assert 0 < by_id["es_accents"].character_error_rate < 0.01
    assert by_id["es_accents"].quotes_found == 0
    assert by_id["en_figures"].quotes_found == 1
    assert report.quote_match_rate == 0.75


@pytest.mark.asyncio
async def test_failed_page_counts_as_fully_wrong() -> None:
    cases = load_transcription_dataset()[:1]
    provider = FakeTranscriptionProvider({1: ProviderRequestError("synthetic")})

    report = await evaluate_transcription(cases, provider)

    assert report.failure_count == 1
    assert report.character_error_rate == 1
    assert report.quote_match_rate == 0


def test_live_run_refuses_without_explicit_confirmation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        main(["--live"])
    assert "6 paid calls" in capsys.readouterr().err
