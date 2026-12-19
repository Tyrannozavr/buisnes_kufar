"""Separate the number and date of the authority document from its title."""

import sqlalchemy as sa
from alembic import op

revision = "k1l2m3n4o5p6"
down_revision = "j0k1l2m3n4o5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("company_officials", sa.Column("base_document_number", sa.String(100)))
    op.add_column("company_officials", sa.Column("base_document_date", sa.Date()))


def downgrade() -> None:
    op.drop_column("company_officials", "base_document_date")
    op.drop_column("company_officials", "base_document_number")
