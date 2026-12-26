"""Synthetic PDFs with scanned (image-only) pages, built in memory."""

from typing import Literal

import pymupdf

PageKind = Literal["text", "scan", "stamped_scan", "blank"]

_LONG_ENOUGH = "This embedded paragraph is long enough to count as usable page text."


def _raster(text: str, *, dpi: int = 100) -> pymupdf.Pixmap:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_textbox((60, 60, 535, 780), text, fontsize=14)
    pixmap = page.get_pixmap(dpi=dpi)
    document.close()
    return pixmap


def build_pdf(pages: list[tuple[PageKind, str]], *, rotation: int = 0) -> bytes:
    """`scan` pages hold only an image of `text`; `stamped_scan` adds a short
    embedded footer; `text` pages hold real embedded text."""
    document = pymupdf.open()
    for kind, text in pages:
        page = document.new_page()
        if kind == "text":
            page.insert_textbox((60, 60, 535, 780), f"{text}\n{_LONG_ENOUGH}")
        elif kind in ("scan", "stamped_scan"):
            page.insert_image(page.rect, pixmap=_raster(text))
            if kind == "stamped_scan":
                page.insert_text((250, 830), "Page 2 of 9")
        if rotation:
            page.set_rotation(rotation)
    data: bytes = document.tobytes(deflate=True)
    document.close()
    return data
