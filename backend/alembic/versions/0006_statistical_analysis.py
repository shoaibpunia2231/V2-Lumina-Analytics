"""Phase 6: statistical analysis completed_at column on analysis_results

Revision ID: 0006_statistical_analysis
Revises: 0005_etl_pipelines_and_runs
Create Date: 2026-10-23 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0006_statistical_analysis"
down_revision: Union[str, None] = "0005_etl_pipelines_and_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "analysis_results",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("analysis_results", "completed_at")
