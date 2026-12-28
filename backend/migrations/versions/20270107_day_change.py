"""how much a holding moved on its last trading day"""

import sqlalchemy as sa
from alembic import op

revision = "e47a90c1d6b3"
down_revision = "d81b6f3c2e57"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("holding", sa.Column("day_change_cents", sa.BigInteger(), nullable=True))
    op.add_column("holding", sa.Column("day_change_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("holding", "day_change_on")
    op.drop_column("holding", "day_change_cents")
