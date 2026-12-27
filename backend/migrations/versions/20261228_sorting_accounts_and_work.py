"""text rules, undo, balance history and work status"""

import sqlalchemy as sa
from alembic import op

revision = "9d2f6b1c7e40"
down_revision = "c3a9d4e18b60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "text_rule",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("text", sa.String(length=60), nullable=False),
        sa.Column("except_text", sa.String(length=60), nullable=True),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_text_rule_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_text_rule")),
        sa.UniqueConstraint("user_id", "text", name=op.f("uq_text_rule_user_id_text")),
    )
    op.create_table(
        "balance_record",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("cents", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["account.id"],
            name=op.f("fk_balance_record_account_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_balance_record_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("account_id", "as_of", name=op.f("pk_balance_record")),
    )
    op.create_index(op.f("ix_balance_record_user_id"), "balance_record", ["user_id"])
    op.execute(
        """
        insert into balance_record (account_id, as_of, user_id, cents)
        select id, balance_updated_on, user_id, balance_cents from account
        where balance_cents is not null and balance_updated_on is not null
        """
    )
    op.add_column("transaction", sa.Column("change_id", sa.Uuid(), nullable=True))
    op.add_column("transaction", sa.Column("before_category", sa.String(24), nullable=True))
    op.add_column("transaction", sa.Column("before_source", sa.String(8), nullable=True))
    op.create_index(op.f("ix_transaction_change_id"), "transaction", ["change_id"])
    op.add_column("merchant_rule", sa.Column("change_id", sa.Uuid(), nullable=True))
    op.add_column("profile", sa.Column("work_status", sa.String(16), nullable=True))
    op.add_column("profile", sa.Column("declined_pay_cents", sa.BigInteger(), nullable=True))
    op.add_column(
        "user", sa.Column("sorted_version", sa.Integer(), server_default="0", nullable=False)
    )
    # Rows are sorted from scratch from now on. A choice that no remembered shop explains was made
    # for that one row, so mark it as set by hand to keep it.
    op.execute(
        """
        update transaction t set category_source = 'hand'
        where t.category_source = 'user' and (
            t.is_manual or not exists (
                select 1 from merchant_rule r
                where r.user_id = t.user_id and r.category = t.category and (
                    starts_with(t.merchant_key || ' ', r.merchant_key || ' ')
                    or starts_with(r.merchant_key || ' ', t.merchant_key || ' ')
                )
            )
        )
        """
    )


def downgrade() -> None:
    op.execute("update transaction set category_source = 'user' where category_source = 'hand'")
    op.execute(
        "update transaction set category_source = 'rule' where category_source in ('text', 'move')"
    )
    op.execute("update transaction set category = 'income' where category = 'pay'")
    op.drop_column("user", "sorted_version")
    op.drop_column("profile", "declined_pay_cents")
    op.drop_column("profile", "work_status")
    op.drop_column("merchant_rule", "change_id")
    op.drop_index(op.f("ix_transaction_change_id"), table_name="transaction")
    op.drop_column("transaction", "before_source")
    op.drop_column("transaction", "before_category")
    op.drop_column("transaction", "change_id")
    op.drop_table("balance_record")
    op.drop_table("text_rule")
