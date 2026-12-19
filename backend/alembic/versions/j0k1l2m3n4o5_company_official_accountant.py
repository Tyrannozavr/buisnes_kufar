"""Allow one accountant per company alongside the director."""

import sqlalchemy as sa
from alembic import op

revision = "j0k1l2m3n4o5"
down_revision = "i9j0k1l2m3n4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_company_officials_role", "company_officials", type_="check")
    op.create_check_constraint(
        "ck_company_officials_role", "company_officials",
        "role IS NULL OR role IN ('director', 'accountant')",
    )
    op.create_index(
        "uq_company_officials_accountant", "company_officials", ["company_id"],
        unique=True, postgresql_where=sa.text("role = 'accountant'"),
    )


def downgrade() -> None:
    op.drop_index("uq_company_officials_accountant", table_name="company_officials")
    op.execute("UPDATE company_officials SET role = NULL WHERE role = 'accountant'")
    op.drop_constraint("ck_company_officials_role", "company_officials", type_="check")
    op.create_check_constraint(
        "ck_company_officials_role", "company_officials", "role IS NULL OR role = 'director'"
    )
