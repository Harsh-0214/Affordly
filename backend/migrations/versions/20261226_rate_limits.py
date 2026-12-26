"""rate limit counts, shared by every copy of the API"""

import sqlalchemy as sa
from alembic import op

revision = "5b8e07f2c6d9"
down_revision = "a7c41e90d3f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_count",
        sa.Column("key_digest", sa.String(length=64), nullable=False),
        sa.Column("hits", sa.Integer(), nullable=False),
        sa.Column("resets_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key_digest", name=op.f("pk_rate_limit_count")),
    )


def downgrade() -> None:
    op.drop_table("rate_limit_count")
