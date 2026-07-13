"""Add total_personal_fouls to season_stats for accurate PER calculation."""

from alembic import op
import sqlalchemy as sa


revision = "20260711_000000"
down_revision = "o7p8q9r0s1t2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "season_stats",
        sa.Column("total_personal_fouls", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("season_stats", "total_personal_fouls")
