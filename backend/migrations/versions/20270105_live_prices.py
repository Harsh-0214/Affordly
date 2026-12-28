"""which listing a holding follows, and when we last looked"""

import sqlalchemy as sa
from alembic import op

revision = "c5d20e9a4b18"
down_revision = "a93f5e1b7c04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("holding", sa.Column("priced_on", sa.Date(), nullable=True))
    op.add_column("holding", sa.Column("listing", sa.String(length=24), nullable=True))
    op.add_column("holding", sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True))
    # Until now a holding was worth what the person said on the day its account was updated.
    op.execute(
        "UPDATE holding SET priced_on = account.balance_updated_on"
        " FROM account WHERE account.id = holding.account_id"
    )


def downgrade() -> None:
    op.drop_column("holding", "checked_at")
    op.drop_column("holding", "listing")
    op.drop_column("holding", "priced_on")
