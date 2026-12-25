"""account balances and scheduled payments"""

import sqlalchemy as sa
from alembic import op

revision = "e4a90c6d2b71"
down_revision = "d85e3b7f1a24"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("account", sa.Column("balance_cents", sa.BigInteger(), nullable=True))
    op.add_column("account", sa.Column("balance_updated_on", sa.Date(), nullable=True))
    op.add_column(
        "account",
        sa.Column("is_spendable", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("UPDATE account SET is_spendable = true WHERE kind = 'chequing'")
    op.alter_column("account", "is_spendable", server_default=None)
    op.create_table(
        "scheduled_payment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("frequency", sa.String(length=16), nullable=False),
        sa.Column("first_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_scheduled_payment_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scheduled_payment")),
    )
    op.create_index(op.f("ix_scheduled_payment_user_id"), "scheduled_payment", ["user_id"])


def downgrade() -> None:
    op.drop_table("scheduled_payment")
    op.drop_column("account", "is_spendable")
    op.drop_column("account", "balance_updated_on")
    op.drop_column("account", "balance_cents")
