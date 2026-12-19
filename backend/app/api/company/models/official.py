from datetime import date
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base_class import Base

if TYPE_CHECKING:
    from app.api.company.models.company import Company


DIRECTOR_INDEX = "uq_company_officials_director"
ACCOUNTANT_INDEX = "uq_company_officials_accountant"


class CompanyOfficial(Base):
	__tablename__ = "company_officials"
	__table_args__ = (
		CheckConstraint("role IS NULL OR role IN ('director', 'accountant')", name="ck_company_officials_role"),
		Index(
			DIRECTOR_INDEX, "company_id", unique=True,
			postgresql_where=text("role = 'director'"),
			sqlite_where=text("role = 'director'"),
		),
		Index(
			ACCOUNTANT_INDEX, "company_id", unique=True,
			postgresql_where=text("role = 'accountant'"),
			sqlite_where=text("role = 'accountant'"),
		),
	)

	role: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
	position: Mapped[str] = mapped_column(String(100), nullable=False)
	full_name: Mapped[str] = mapped_column(String(255), nullable=False)
	is_base: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
	base_document: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
	base_document_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
	base_document_number: Mapped[str | None] = mapped_column(String(100))
	base_document_date: Mapped[date | None] = mapped_column()

	# Foreign keys
	company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)

	# Relationships
	company: Mapped["Company"] = relationship("Company", back_populates="officials")

	@validates("position", "full_name")
	def validate_identity(self, key: str, value: str) -> str:
		# SQLAdmin и автоматическая регистрация не проходят через схемы API.
		value = (value or "").strip()
		limit = 100 if key == "position" else 255
		if not value or len(value) > limit:
			raise ValueError(f"{key}: требуется от 1 до {limit} символов")
		return value
