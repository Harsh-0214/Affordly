"""entries typed by hand, investments and the overview layout"""

import sqlalchemy as sa
from alembic import op

revision = "f7c1d2a93e54"
down_revision = "a7c41e90d3f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "transaction",
        sa.Column("is_manual", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("transaction", "is_manual", server_default=None)
    op.add_column("user", sa.Column("overview_layout", sa.JSON(), nullable=True))
    op.create_table(
        "holding",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=20, scale=8), nullable=True),
        sa.Column("value_cents", sa.BigInteger(), nullable=False),
        sa.Column("cost_cents", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_holding_account_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_holding_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_holding")),
        sa.UniqueConstraint("account_id", "symbol", name=op.f("uq_holding_account_id_symbol")),
    )
    op.create_index(op.f("ix_holding_user_id"), "holding", ["user_id"])


def downgrade() -> None:
    op.drop_table("holding")
    op.drop_column("user", "overview_layout")
    op.drop_column("transaction", "is_manual")
