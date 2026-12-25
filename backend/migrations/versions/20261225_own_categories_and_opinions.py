"""own categories and opinions about shops"""

import sqlalchemy as sa
from alembic import op

revision = "a7c41e90d3f8"
down_revision = "e4a90c6d2b71"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "custom_category",
        sa.Column("key", sa.String(length=24), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("is_need", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_custom_category_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_custom_category")),
        sa.UniqueConstraint("user_id", "name", name=op.f("uq_custom_category_user_id_name")),
    )
    op.create_table(
        "merchant_opinion",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("merchant_key", sa.String(length=80), nullable=False),
        sa.Column("opinion", sa.String(length=8), nullable=False),
        sa.Column("decided_on", sa.Date(), nullable=False),
        sa.Column("before_cents", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_merchant_opinion_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "merchant_key", name=op.f("pk_merchant_opinion")),
    )


def downgrade() -> None:
    op.drop_table("merchant_opinion")
    # Built-in categories only from here on, so nothing may point at one that is gone.
    op.execute("DELETE FROM merchant_rule WHERE category LIKE 'own\\_%'")
    op.execute("DELETE FROM budget_target WHERE category LIKE 'own\\_%'")
    op.execute(
        "UPDATE transaction SET category = 'uncategorized', category_source = 'none'"
        " WHERE category LIKE 'own\\_%'"
    )
    op.drop_table("custom_category")
