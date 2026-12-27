"""one answer per shop for deposits and one for everything else"""

import sqlalchemy as sa
from alembic import op

revision = "7c3f9e2a1b60"
down_revision = "9d2f6b1c7e40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "merchant_rule",
        sa.Column("is_money_in", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.execute("update merchant_rule set is_money_in = true where category in ('income', 'pay')")
    op.drop_constraint(op.f("pk_merchant_rule"), "merchant_rule", type_="primary")
    op.create_primary_key(
        op.f("pk_merchant_rule"), "merchant_rule", ["user_id", "merchant_key", "is_money_in"]
    )


def downgrade() -> None:
    # Only one answer fits now. The one for purchases covers more, so that one stays.
    op.execute(
        """
        delete from merchant_rule d using merchant_rule p
        where d.is_money_in and not p.is_money_in
            and p.user_id = d.user_id and p.merchant_key = d.merchant_key
        """
    )
    op.drop_constraint(op.f("pk_merchant_rule"), "merchant_rule", type_="primary")
    op.create_primary_key(op.f("pk_merchant_rule"), "merchant_rule", ["user_id", "merchant_key"])
    op.drop_column("merchant_rule", "is_money_in")
