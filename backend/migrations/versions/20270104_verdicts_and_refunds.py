"""verdicts on purchases, refunds to wait for, and a colour for each account"""

import sqlalchemy as sa
from alembic import op

revision = "a93f5e1b7c04"
down_revision = "e41a7c09d5b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transaction", sa.Column("verdict", sa.String(length=8), nullable=True))
    op.add_column("user", sa.Column("app_colour", sa.String(length=7), nullable=True))
    op.create_table(
        "awaited_refund",
        sa.Column("transaction_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("asked_on", sa.Date(), nullable=False),
        sa.Column("refunded_on", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transaction.id"],
            name=op.f("fk_awaited_refund_transaction_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_awaited_refund_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("transaction_id", name=op.f("pk_awaited_refund")),
    )
    op.create_index(op.f("ix_awaited_refund_user_id"), "awaited_refund", ["user_id"])


def downgrade() -> None:
    op.drop_table("awaited_refund")
    op.drop_column("user", "app_colour")
    op.drop_column("transaction", "verdict")
