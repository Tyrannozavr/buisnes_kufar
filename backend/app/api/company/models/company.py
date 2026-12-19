import enum
from datetime import datetime
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import String, Enum, ForeignKey, Text, DateTime, Boolean, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base


class TradeActivity(str, enum.Enum):
    """Торговая деятельность компании (каталоги / меню ЛК). Не путать с ролью в сделке."""

    PRODUCER = "Производитель"
    SELLER = "Продавец"
    CARRIER = "Перевозчик"
    FORWARDER = "Экспедитор"

    @classmethod
    def logistics_only(cls) -> frozenset["TradeActivity"]:
        return frozenset({cls.CARRIER, cls.FORWARDER})

    @property
    def is_logistics_only(self) -> bool:
        return self in TradeActivity.logistics_only()


class BusinessType(str, enum.Enum):
    GOODS = "Производство товаров"
    SERVICES = "Оказание услуг"
    BOTH = "Производство товаров и оказание услуг"


if TYPE_CHECKING:
    from app.api.company.models.official import CompanyOfficial
    from app.api.authentication.models.user import User
    from app.api.products.models import Product
    from app.api.company.models.announcement import Announcement
    from app.api.chats.models.chat_participant import ChatParticipant
    from app.api.messages.models import Message
    from app.api.common.models.country import Country
    from app.api.common.models.federal_district import FederalDistrict
    from app.api.common.models.region import Region
    from app.api.common.models.city import City


class Company(Base):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    logo: Mapped[Optional[str]] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    trade_activity: Mapped[TradeActivity] = mapped_column(Enum(TradeActivity), nullable=False)
    business_type: Mapped[BusinessType] = mapped_column(Enum(BusinessType), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    # Location (старые поля - оставляем для совместимости)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    federal_district: Mapped[str] = mapped_column(String(100), nullable=False)
    region: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)

    # Location (новые FK поля)
    country_id: Mapped[Optional[int]] = mapped_column(ForeignKey("countries.id"), nullable=True)
    federal_district_id: Mapped[Optional[int]] = mapped_column(ForeignKey("federal_districts.id"), nullable=True)
    region_id: Mapped[Optional[int]] = mapped_column(ForeignKey("regions.id"), nullable=True)
    city_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cities.id"), nullable=True)

    # Legal information
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    inn: Mapped[str] = mapped_column(String(12), unique=True, nullable=True)
    ogrn: Mapped[Optional[str]] = mapped_column(String(15), unique=True, nullable=True)
    kpp: Mapped[Optional[str]] = mapped_column(String(9), nullable=False)
    registration_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    legal_address: Mapped[str] = mapped_column(String(255), nullable=False)
    production_address: Mapped[Optional[str]] = mapped_column(String(255))
    index: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # почтовый индекс

    # Contact information
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[Optional[str]] = mapped_column(String(255))

    # Bank details / Payment information
    current_account_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    bic: Mapped[Optional[str]] = mapped_column(String(9), nullable=True)
    vat_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Ставка НДС в процентах (0, 5, 7, 10, 18, 20, 25)
    correspondent_bank_account: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    bank_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Statistics
    total_views: Mapped[int] = mapped_column(default=0)
    monthly_views: Mapped[int] = mapped_column(default=0)
    total_purchases: Mapped[int] = mapped_column(default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    users: Mapped[List["User"]] = relationship("User", back_populates="company")
    officials: Mapped[List["CompanyOfficial"]] = relationship("CompanyOfficial", back_populates="company",
                                                              order_by="CompanyOfficial.id",
                                                              cascade="all, delete-orphan")
    products: Mapped[List["Product"]] = relationship("Product", back_populates="company", cascade="all, delete-orphan")
    announcements: Mapped[List["Announcement"]] = relationship("Announcement", back_populates="company",
                                                               cascade="all, delete-orphan")
    # Chat relationships
    chat_participants: Mapped[List["ChatParticipant"]] = relationship("ChatParticipant", back_populates="company")
    sent_messages: Mapped[List["Message"]] = relationship("Message", foreign_keys="Message.sender_company_id",
                                                          back_populates="sender_company")
    
    # Location relationships (временно отключены)
    # country_rel: Mapped[Optional["Country"]] = relationship("Country", back_populates="companies")
    # federal_district_rel: Mapped[Optional["FederalDistrict"]] = relationship("FederalDistrict", back_populates="companies")
    # region_rel: Mapped[Optional["Region"]] = relationship("Region", back_populates="companies")
    # city_rel: Mapped[Optional["City"]] = relationship("City", back_populates="companies")

    def __str__(self):
        return self.name


class CompanyRelationType(str, enum.Enum):
    SUPPLIER = "supplier"
    BUYER = "buyer"
    PARTNER = "partner"
    CARRIER = "carrier"


class CompanyRelation(Base):
    __tablename__ = "company_relations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)  # Владелец
    related_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)  # Другая компания
    relation_type: Mapped[CompanyRelationType] = mapped_column(Enum(CompanyRelationType), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Опционально: связи для удобства
    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id], backref="relations_from")
    related_company: Mapped["Company"] = relationship("Company", foreign_keys=[related_company_id],
                                                      backref="relations_to")
