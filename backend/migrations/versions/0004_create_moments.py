"""add analysis state to videos, create moments and transcript_segments tables"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the analysis columns to videos and create the moments and transcript_segments tables."""
    op.add_column("videos", sa.Column("analysis_status", sa.Text(), nullable=True))
    op.add_column("videos", sa.Column("analysis_error", sa.Text(), nullable=True))
    op.add_column("videos", sa.Column("transcript_language", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_videos_analysis_status", "videos", "analysis_status IN ('queued', 'done', 'failed')"
    )
    op.create_table(
        "moments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("video_id", sa.Uuid(), sa.ForeignKey("videos.id", name="fk_moments_video_id_videos"), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Double(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("signals", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("suggested_start_seconds", sa.Double(), nullable=False),
        sa.Column("suggested_end_seconds", sa.Double(), nullable=False),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="suggested"),
        sa.Column("clip_id", sa.Uuid(), sa.ForeignKey("clips.id", name="fk_moments_clip_id_clips"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('suggested', 'accepted', 'dismissed')", name="ck_moments_status"),
        sa.CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_moments_range"),
        sa.CheckConstraint(
            "suggested_start_seconds >= 0 AND suggested_end_seconds > suggested_start_seconds",
            name="ck_moments_suggested_range",
        ),
    )
    op.create_index("ix_moments_video_id_rank", "moments", ["video_id", "rank"])
    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "video_id",
            sa.Uuid(),
            sa.ForeignKey("videos.id", name="fk_transcript_segments_video_id_videos"),
            nullable=False,
        ),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('simple', content)", persisted=True),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_transcript_segments_video_id_start_seconds", "transcript_segments", ["video_id", "start_seconds"]
    )
    op.create_index(
        "ix_transcript_segments_search_vector", "transcript_segments", ["search_vector"], postgresql_using="gin"
    )


def downgrade() -> None:
    """Drop the two tables and their indexes, then the analysis columns of videos."""
    op.drop_index("ix_transcript_segments_search_vector", table_name="transcript_segments")
    op.drop_index("ix_transcript_segments_video_id_start_seconds", table_name="transcript_segments")
    op.drop_table("transcript_segments")
    op.drop_index("ix_moments_video_id_rank", table_name="moments")
    op.drop_table("moments")
    op.drop_constraint("ck_videos_analysis_status", "videos", type_="check")
    op.drop_column("videos", "transcript_language")
    op.drop_column("videos", "analysis_error")
    op.drop_column("videos", "analysis_status")
