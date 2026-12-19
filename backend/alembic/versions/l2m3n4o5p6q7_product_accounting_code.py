"""Код товара в системе учёта поставщика."""
from alembic import op
import sqlalchemy as sa

revision = "l2m3n4o5p6q7"
down_revision = "k1l2m3n4o5p6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Первичная миграция создаёт products по текущей ORM-модели.
    op.add_column("products", sa.Column("accounting_code", sa.String(100), nullable=True), if_not_exists=True)


def downgrade() -> None:
    op.drop_column("products", "accounting_code")
