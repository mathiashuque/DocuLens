"""Rendering scanned pages to bounded images."""

import pymupdf
import pytest

from ingestion import page_images
from ingestion.page_images import MAX_EDGE_PX, render_page_images
from tests.support.scanned_pdf import build_pdf


def _size(data: bytes) -> tuple[int, int]:
    pixmap = pymupdf.Pixmap(data)
    return pixmap.width, pixmap.height


def test_renders_only_requested_pages_as_jpeg_with_their_numbers() -> None:
    data = build_pdf([("scan", "one"), ("text", "two"), ("scan", "three")])

    images = render_page_images(data, [3, 1])

    assert set(images) == {1, 3}
    image = images[3]
    assert image is not None
    assert image.page_number == 3
    assert image.media_type == "image/jpeg"
    assert image.data.startswith(b"\xff\xd8")
    assert _size(image.data) == (1240, 1755)


def test_oversized_page_is_scaled_to_the_edge_limit() -> None:
    document = pymupdf.open()
    page = document.new_page(width=4960, height=7016)
    page.draw_line((0, 0), (100, 100))
    data = document.tobytes()
    document.close()

    image = render_page_images(data, [1])[1]

    assert image is not None
    assert max(_size(image.data)) <= MAX_EDGE_PX + 1


def test_page_with_an_image_too_large_to_decode_is_not_rendered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(page_images, "MAX_DECODED_IMAGE_BYTES", 1000)
    data = build_pdf([("scan", "one"), ("text", "two")])

    images = render_page_images(data, [1, 2])

    assert images[1] is None
    assert images[2] is not None


def test_page_number_outside_the_document_is_not_rendered() -> None:
    data = build_pdf([("scan", "one")])

    assert render_page_images(data, [9]) == {9: None}
