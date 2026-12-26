"""The models the API calls when the environment names none."""

import pytest
from app.core.config import (
    load_analysis_settings,
    load_classification_settings,
    load_grounded_qa_settings,
    load_transcription_settings,
)


def test_text_tasks_default_to_gpt_6_luna(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CLASSIFICATION_MODEL", "ANALYSIS_MODEL", "GROUNDED_QA_MODEL"):
        monkeypatch.delenv(name, raising=False)

    assert load_classification_settings().model == "gpt-6-luna"
    assert load_analysis_settings().model == "gpt-6-luna"
    assert load_grounded_qa_settings().model == "gpt-6-luna"


def test_scanned_pages_default_to_gpt_6_luna(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OCR_MODEL", raising=False)

    assert load_transcription_settings().model == "gpt-6-luna"
