"""house plan"""

import sqlalchemy as sa
from alembic import op

revision = "d85e3b7f1a24"
down_revision = "c27f0a915b3e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "house_plan",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("price_cents", sa.BigInteger(), nullable=False),
        sa.Column("province", sa.String(length=2), nullable=False),
        sa.Column("saved_cents", sa.BigInteger(), nullable=False),
        sa.Column("monthly_cents", sa.BigInteger(), nullable=False),
        sa.Column("down_payment_cents", sa.BigInteger(), nullable=True),
        sa.Column("gross_income_cents", sa.BigInteger(), nullable=False),
        sa.Column("debt_cents", sa.BigInteger(), nullable=False),
        sa.Column("rate_bps", sa.Integer(), nullable=False),
        sa.Column("amortization_years", sa.Integer(), nullable=False),
        sa.Column("first_home_or_new", sa.Boolean(), nullable=False),
        sa.Column("property_tax_cents", sa.BigInteger(), nullable=True),
        sa.Column("heating_cents", sa.BigInteger(), nullable=True),
        sa.Column("condo_fee_cents", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_house_plan_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_house_plan")),
    )


def downgrade() -> None:
    op.drop_table("house_plan")
