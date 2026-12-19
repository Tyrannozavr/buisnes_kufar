"""Прайсы поставщика, снимок заказа и незаполненные цены."""
from alembic import op
import sqlalchemy as sa

revision = "m3n4o5p6q7r8"
down_revision = "l2m3n4o5p6q7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "company_price_lists",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("items", sa.JSON, nullable=False),
        if_not_exists=True,
    )
    op.create_index("ix_company_price_lists_company_id", "company_price_lists", ["company_id"], if_not_exists=True)
    for key, kind in (("price_list_snapshot", sa.JSON), ("net_mass", sa.Float), ("gross_mass", sa.Float)):
        op.add_column("orders", sa.Column(key, kind, nullable=True), if_not_exists=True)
    for key in ("price", "amount"):
        op.alter_column("order_items", key, nullable=True)


def downgrade() -> None:
    op.execute("UPDATE order_items SET price = COALESCE(price, 0), amount = COALESCE(amount, 0) "
               "WHERE price IS NULL OR amount IS NULL")
    for key in ("price", "amount"):
        op.alter_column("order_items", key, nullable=False)
    for key in ("gross_mass", "net_mass", "price_list_snapshot"):
        op.drop_column("orders", key)
    op.drop_table("company_price_lists")
