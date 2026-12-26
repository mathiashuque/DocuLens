"""track page transcription, keep pending PDFs temporarily, meter OCR pages

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def _replace_check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def upgrade() -> None:
    op.add_column(
        "document_pages",
        sa.Column(
            "text_status",
            sa.String(20),
            nullable=False,
            server_default="embedded",
        ),
    )
    op.add_column(
        "document_pages",
        sa.Column(
            "transcription_attempts",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "document_pages",
        sa.Column(
            "transcription_claimed_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    # Earlier uploads did not keep the PDF, so an empty page cannot be told
    # apart from an unread scan. Report it as a page without readable text.
    op.execute(
        r"UPDATE document_pages SET text_status = 'unread' WHERE text !~ '\S'"
    )
    op.create_check_constraint(
        "ck_document_pages_text_status_valid",
        "document_pages",
        "text_status IN ('embedded', 'blank', 'pending', 'transcribed', 'unread')",
    )
    op.create_check_constraint(
        "ck_document_pages_transcription_attempts_nonnegative",
        "document_pages",
        "transcription_attempts >= 0",
    )
    _replace_check(
        "documents",
        "ck_documents_status_valid",
        "status IN ('parsed', 'ocr_required', 'ocr_pending')",
    )

    op.create_table(
        "document_sources",
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("pdf", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_document_sources_created_at", "document_sources", ["created_at"])

    _replace_check(
        "anonymous_usage_buckets",
        "ck_anonymous_usage_category_valid",
        "category IN ('analysis', 'index', 'question', 'ocr_page')",
    )
    _replace_check(
        "anonymous_usage_buckets",
        "ck_anonymous_usage_scope_window",
        "(category = 'question' AND scope_id IS NOT NULL AND window_end IS NULL) OR "
        "(category IN ('analysis', 'index', 'ocr_page') AND scope_id IS NULL "
        "AND window_end IS NOT NULL)",
    )


def downgrade() -> None:
    op.execute("DELETE FROM anonymous_usage_buckets WHERE category = 'ocr_page'")
    _replace_check(
        "anonymous_usage_buckets",
        "ck_anonymous_usage_scope_window",
        "(category = 'question' AND scope_id IS NOT NULL AND window_end IS NULL) OR "
        "(category IN ('analysis', 'index') AND scope_id IS NULL AND window_end IS NOT NULL)",
    )
    _replace_check(
        "anonymous_usage_buckets",
        "ck_anonymous_usage_category_valid",
        "category IN ('analysis', 'index', 'question')",
    )
    op.drop_table("document_sources")
    op.execute(
        "UPDATE documents SET status = CASE WHEN EXISTS ("
        "SELECT 1 FROM document_pages WHERE document_pages.document_id = documents.id "
        "AND document_pages.text_status = 'embedded') "
        "THEN 'parsed' ELSE 'ocr_required' END WHERE status = 'ocr_pending'"
    )
    _replace_check(
        "documents", "ck_documents_status_valid", "status IN ('parsed', 'ocr_required')"
    )
    op.drop_constraint(
        "ck_document_pages_transcription_attempts_nonnegative",
        "document_pages",
        type_="check",
    )
    op.drop_constraint(
        "ck_document_pages_text_status_valid", "document_pages", type_="check"
    )
    op.drop_column("document_pages", "transcription_claimed_at")
    op.drop_column("document_pages", "transcription_attempts")
    op.drop_column("document_pages", "text_status")
