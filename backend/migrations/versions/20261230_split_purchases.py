"""split purchases"""

import sqlalchemy as sa
from alembic import op

revision = "e41a7c09d5b2"
down_revision = "b2d8f41c6e93"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transaction_part",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(), nullable=False),
        sa.Column("place", sa.Integer(), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("owed_by", sa.String(length=60), nullable=True),
        sa.Column("paid_back_on", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transaction.id"],
            name=op.f("fk_transaction_part_transaction_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_transaction_part_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transaction_part")),
    )
    op.create_index(op.f("ix_transaction_part_user_id"), "transaction_part", ["user_id"])
    op.create_index(
        op.f("ix_transaction_part_transaction_id"), "transaction_part", ["transaction_id"]
    )


def downgrade() -> None:
    op.drop_table("transaction_part")
