"""Add an optional, unique per-company director without guessing legacy roles."""

import sqlalchemy as sa
from alembic import op

revision = "i9j0k1l2m3n4"
down_revision = "h8i9j0k1l2m3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("company_officials", sa.Column("role", sa.String(32), nullable=True))
    op.create_check_constraint(
        "ck_company_officials_role", "company_officials", "role IS NULL OR role = 'director'"
    )
    op.create_index(
        "uq_company_officials_director",
        "company_officials",
        ["company_id"],
        unique=True,
        postgresql_where=sa.text("role = 'director'"),
    )


def downgrade() -> None:
    op.drop_index("uq_company_officials_director", table_name="company_officials")
    op.drop_constraint("ck_company_officials_role", "company_officials", type_="check")
    op.drop_column("company_officials", "role")
