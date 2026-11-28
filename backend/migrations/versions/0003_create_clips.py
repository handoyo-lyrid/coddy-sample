"""create clips table"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the clips table: one row per clip a person cut from a video."""
    op.create_table(
        "clips",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("video_id", sa.Uuid(), sa.ForeignKey("videos.id", name="fk_clips_video_id_videos"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="processing"),
        sa.Column("export_key", sa.Text(), nullable=True),
        sa.Column("duration_seconds", sa.Double(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('processing', 'ready', 'failed')", name="ck_clips_status"),
        sa.CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_clips_range"),
    )
    op.create_index("ix_clips_video_id_created_at", "clips", ["video_id", "created_at"])


def downgrade() -> None:
    """Drop the clips table and its index."""
    op.drop_index("ix_clips_video_id_created_at", table_name="clips")
    op.drop_table("clips")
