"""when work changed, and whose pay the person said no to"""

import sqlalchemy as sa
from alembic import op

revision = "4e8a1c5d7b20"
down_revision = "9d2f6b1c7e40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profile", sa.Column("work_status_on", sa.Date(), nullable=True))
    op.add_column("profile", sa.Column("declined_pay_from", sa.String(60), nullable=True))


def downgrade() -> None:
    op.drop_column("profile", "declined_pay_from")
    op.drop_column("profile", "work_status_on")
