"""Render PDF pages to bounded images for transcription.

PyMuPDF is not thread-safe, so callers must render on the same thread that
parses uploads (the event loop's) and never in a worker thread.
"""

from dataclasses import dataclass

import pymupdf

RENDER_DPI = 150
MAX_EDGE_PX = 2048
JPEG_QUALITY = 85

# Decoding one embedded image allocates width * height * channels bytes. The
# limit admits an A4 page scanned at 600 dpi in CMYK and keeps a crafted image
# from exhausting a 512 MB host.
MAX_DECODED_IMAGE_BYTES = 160_000_000


@dataclass(frozen=True)
class PageImage:
    page_number: int
    data: bytes
    media_type: str


def _is_safe_to_decode(page: pymupdf.Page) -> bool:
    return all(
        image["width"] * image["height"] * max(image["colorspace"], 1)
        <= MAX_DECODED_IMAGE_BYTES
        for image in page.get_image_info()
    )


def _render(page: pymupdf.Page, page_number: int) -> PageImage | None:
    if not _is_safe_to_decode(page):
        return None
    longest_edge = max(page.rect.width, page.rect.height)
    zoom = min(RENDER_DPI / 72, MAX_EDGE_PX / longest_edge)
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return PageImage(
        page_number=page_number,
        data=pixmap.tobytes("jpeg", jpg_quality=JPEG_QUALITY),
        media_type="image/jpeg",
    )


def render_page_images(
    data: bytes, page_numbers: list[int]
) -> dict[int, PageImage | None]:
    """Render the given 1-based pages. `None` marks a page that cannot be
    rendered (missing, broken, or unsafe to decode)."""
    images: dict[int, PageImage | None] = {}
    document = pymupdf.open(stream=data, filetype="pdf")
    try:
        for page_number in page_numbers:
            try:
                page = document.load_page(page_number - 1)
                images[page_number] = _render(page, page_number)
            except Exception:  # noqa: BLE001 - MuPDF raises many untyped errors
                images[page_number] = None
            finally:
                # Decoded images otherwise stay in MuPDF's 256 MB cache.
                pymupdf.TOOLS.store_shrink(100)
    finally:
        document.close()
    return images
