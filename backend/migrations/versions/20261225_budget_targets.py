"""budget targets"""

import sqlalchemy as sa
from alembic import op

revision = "b1d6e2a40c57"
down_revision = "f1983df51a5c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "budget_target",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("target_cents", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_budget_target_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "category", name=op.f("pk_budget_target")),
    )
    op.add_column("profile", sa.Column("cash_updated_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("profile", "cash_updated_on")
    op.drop_table("budget_target")
