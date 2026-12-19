import enum
from datetime import datetime
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import String, Enum, ForeignKey, Text, DateTime, Boolean, Float, JSON, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base


class OrderStatus(str, enum.Enum):
    ACTIVE = "Активная"
    COMPLETED = "Завершенная"


class OrderType(str, enum.Enum):
    GOODS = "Товары"
    SERVICES = "Услуги"


class UnitOfMeasurement(Base):
    """Единицы измерения с кодами ОКЕИ"""
    __tablename__ = "units_of_measurement"

    name: Mapped[str] = mapped_column(String(100), nullable=False)  # Наименование
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # Условное обозначение
    code: Mapped[str] = mapped_column(String(10), nullable=False)  # Код ОКЕИ

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __str__(self):
        return f"{self.name} ({self.symbol})"


if TYPE_CHECKING:
    from app.api.company.models.company import Company
    from app.api.products.models.product import Product


class CompanyPriceList(Base):
    __tablename__ = "company_price_lists"

    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    items: Mapped[list[dict]] = mapped_column(JSON)


class Order(Base):
	"""Заказ - основная сущность для документооборота"""
	__tablename__ = "orders"

	# Technical row PK + stable business id
	row_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, nullable=False)
	id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
	version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

	# Основная информация
	buyer_order_number: Mapped[str] = mapped_column(String(20), nullable=False)  # Номер заказа покупателя (00000)
	seller_order_number: Mapped[str] = mapped_column(String(20), nullable=False)  # Номер заказа продавца (00000)
	deal_type: Mapped[OrderType] = mapped_column(Enum(OrderType), nullable=False)  # Тип заказа (товары/услуги)
	status: Mapped[OrderStatus] = mapped_column(Enum(OrderStatus), default=OrderStatus.ACTIVE)
	
	# Стороны сделки
	buyer_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
	seller_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
	seller_vat_rate: Mapped[Optional[int]] = mapped_column(Integer)  # Ставка НДС продавца, зафиксированная на уровне сделки

	# Связанные документы (номера)
	contract_number: Mapped[Optional[str]] = mapped_column(String(20))  # Номер договора
	contract_date: Mapped[Optional[datetime]] = mapped_column(DateTime)  # Дата договора
	bill_number: Mapped[Optional[str]] = mapped_column(String(20))  # Номер счета на оплату
	bill_date: Mapped[Optional[datetime]] = mapped_column(DateTime)  # Дата счета
	bill_officials: Mapped[Optional[list]] = mapped_column(JSON)  # Должностные лица в счёте (только при обновлении с клиента)
	bill_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")  # Основание в счёте (обновляется только с клиента)
	bill_document_type: Mapped[str] = mapped_column(
		String(32), nullable=False, default="bill"
	)  # bill | bill-contract | bill-offer
	bill_supplier_details_check: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
	bill_buyer_details_check: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
	payment_terms: Mapped[Optional[str]] = mapped_column(Text)  # Срок оплаты «Счет на оплату» (дней, только с клиента)
	payment_terms_contract: Mapped[Optional[str]] = mapped_column(Text)  # Условия оплаты (обновляется только с клиента)
	delivery_terms_contract: Mapped[Optional[str]] = mapped_column(Text)  # Условия / срок поставки (обновляется только с клиента)
	additional_info: Mapped[Optional[str]] = mapped_column(Text)  # Дополнительная информация в счёте (обновляется только с клиента)
	contract_terms_contract: Mapped[str] = mapped_column(
			String(64), nullable=False, default="standard-delivery-supplier"
	)  # Вариант условий договора в счёте (BillResponse.contract_terms_contract)
	contract_terms_text_contract: Mapped[str] = mapped_column(Text, nullable=False, default="")  # Текст условий договора
	payment_terms_offer: Mapped[Optional[str]] = mapped_column(Text)  # Условия оплаты (оферта)
	contract_terms_offer: Mapped[str] = mapped_column(
			String(64), nullable=False, default="standard-delivery-supplier"
	)  # Вариант условий оферты (BillResponse.contract_terms_offer)
	contract_terms_text_offer: Mapped[str] = mapped_column(Text, nullable=False, default="")  # Текст условий оферты
	additional_info_offer: Mapped[Optional[str]] = mapped_column(Text)  # Доп. информация (оферта)

	# Договор поставки
	supply_contract: Mapped[Optional["SupplyContract"]] = relationship("SupplyContract")
	supply_contract_id: Mapped[Optional[int]] = mapped_column(ForeignKey("supply_contract.id", ondelete="SET NULL"), index=True, nullable=True)
	supply_spec: Mapped[Optional["SupplyContractSpecification"]] = relationship("SupplyContractSpecification")
	supply_spec_id: Mapped[Optional[int]] = mapped_column(
		ForeignKey("supply_contract_specification.id", ondelete="SET NULL"),
		index=True,
		nullable=True,
	)
	supply_contracts_number: Mapped[Optional[str]] = mapped_column(String(20))
	supply_contracts_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
	supply_contract_template_id: Mapped[Optional[int]] = mapped_column(
		ForeignKey("supply_contract_template.id", ondelete="SET NULL"),
		index=True,
		nullable=True,
	)
	supply_specification_template_id: Mapped[Optional[int]] = mapped_column(
		ForeignKey("supply_contract_template.id", ondelete="SET NULL"),
		index=True,
		nullable=True,
	)

	# Закрывающие и прочие документы (пока пустые)
	closing_documents: Mapped[Optional[list]] = mapped_column(JSON)  # Закрывающие документы
	others_documents: Mapped[Optional[list]] = mapped_column(JSON)  # Прочие документы
	transport_contract: Mapped[Optional[dict]] = mapped_column(JSON)  # Договор перевозки (MVP §8.5)
	
	# Дополнительная информация
	price_list_snapshot: Mapped[Optional[dict]] = mapped_column(JSON(none_as_null=True))
	net_mass: Mapped[Optional[float]] = mapped_column(Float)
	gross_mass: Mapped[Optional[float]] = mapped_column(Float)
	comments: Mapped[Optional[str]] = mapped_column(Text)
	total_amount: Mapped[float] = mapped_column(Float, default=0.0)  # Общая сумма заказа
	total_amount_word: Mapped[str] = mapped_column(Text, nullable=False, default="")  # Сумма прописью (RUB), синхронно с total_amount
	# Сумма позиций (qty×price) без НДС; при amount_with_vat_rate: total_amount ≈ total_amount_excl_vat + amount_vat_rate
	total_amount_excl_vat: Mapped[float] = mapped_column(Float, default=0.0)
	amount_vat_rate: Mapped[float] = mapped_column(Float, default=0.0)  # Сумма НДС по сделке
	amount_with_vat_rate: Mapped[bool] = mapped_column(Boolean, default=True)  # Сумма с учётом НДС

	# Согласование новой версии заказа контрагентом
	proposed_by_company_id: Mapped[Optional[int]] = mapped_column(
		ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
	)
	buyer_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
	seller_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
	rejected_by_company_id: Mapped[Optional[int]] = mapped_column(
		ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
	)

	# Timestamps
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

	# Relationships
	buyer_company: Mapped["Company"] = relationship("Company", foreign_keys=[buyer_company_id], backref="buyer_orders")
	seller_company: Mapped["Company"] = relationship("Company", foreign_keys=[seller_company_id], backref="seller_orders")
	order_items: Mapped[List["OrderItem"]] = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
	order_history: Mapped[List["OrderHistory"]] = relationship("OrderHistory", back_populates="order", cascade="all, delete-orphan")

	def __str__(self):
		return f"Заказ {self.buyer_order_number}"


class OrderItem(Base):
    """Позиция в заказе"""
    __tablename__ = "order_items"

    # Связь с заказом
    order_row_id: Mapped[int] = mapped_column(ForeignKey("orders.row_id", ondelete="CASCADE"), nullable=False)
    
    # Информация о продукте
    product_id: Mapped[Optional[int]] = mapped_column(ForeignKey("products.id"), nullable=True)  # Может быть null для ручного ввода
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)  # Наименование товара/услуги
    product_slug: Mapped[Optional[str]] = mapped_column(String(255))  # Slug продукта
    product_description: Mapped[Optional[str]] = mapped_column(Text)  # Описание
    product_article: Mapped[Optional[str]] = mapped_column(String(100))  # Артикул
    product_type: Mapped[Optional[str]] = mapped_column(String(50))  # Тип продукта
    logo_url: Mapped[Optional[str]] = mapped_column(String(255))  # URL логотипа
    
    # Количественные характеристики
    quantity: Mapped[float] = mapped_column(Float, nullable=False)  # Количество
    unit_of_measurement: Mapped[str] = mapped_column(String(50), nullable=False)  # Единица измерения
    price: Mapped[Optional[float]] = mapped_column(Float)
    amount: Mapped[Optional[float]] = mapped_column(Float)
    
    # Позиция в заказе
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # Позиция в списке
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    order: Mapped["Order"] = relationship("Order", back_populates="order_items", foreign_keys=[order_row_id])
    product: Mapped[Optional["Product"]] = relationship("Product")

    def __str__(self):
        return f"{self.product_name} - {self.quantity} {self.unit_of_measurement}"


class OrderHistory(Base):
    """История изменений заказа для отслеживания изменений обеими сторонами"""
    __tablename__ = "order_history"

    # Связь с заказом
    order_row_id: Mapped[int] = mapped_column(ForeignKey("orders.row_id", ondelete="CASCADE"), nullable=False)
    
    # Информация об изменении
    changed_by_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)  # Кто изменил
    change_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Тип изменения (created, updated, etc.)
    change_description: Mapped[str] = mapped_column(Text, nullable=False)  # Описание изменения
    
    # Данные до и после изменения (JSON)
    old_data: Mapped[Optional[dict]] = mapped_column(JSON)  # Данные до изменения
    new_data: Mapped[Optional[dict]] = mapped_column(JSON)  # Данные после изменения
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    order: Mapped["Order"] = relationship("Order", back_populates="order_history", foreign_keys=[order_row_id])
    changed_by_company: Mapped["Company"] = relationship("Company")

    def __str__(self):
        return f"Изменение в заказе row_id={self.order_row_id} от {self.changed_by_company_id}"


class OrderDocument(Base):
    """Документы, связанные с заказом (счета, договоры, акты и т.д.)"""
    __tablename__ = "order_documents"

    # Связь с заказом
    order_row_id: Mapped[int] = mapped_column(ForeignKey("orders.row_id", ondelete="CASCADE"), nullable=False)
    
    # Информация о документе
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Тип документа (invoice, contract, act, etc.)
    document_number: Mapped[str] = mapped_column(String(50), nullable=False)  # Номер документа
    document_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # Дата документа
    
    # Содержимое документа
    document_content: Mapped[Optional[dict]] = mapped_column(JSON)  # Содержимое документа в JSON
    document_file_path: Mapped[Optional[str]] = mapped_column(String(500))  # Путь к файлу документа
    
    # Статус документа
    is_sent: Mapped[bool] = mapped_column(Boolean, default=False)  # Отправлен ли контрагенту
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # Дата отправки
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    order: Mapped["Order"] = relationship("Order", foreign_keys=[order_row_id])

    def __str__(self):
        return f"{self.document_type} {self.document_number} от {self.document_date.strftime('%d.%m.%Y')}"


class SupplyContract(Base):
	"""Договор поставки"""
	__tablename__ = "supply_contract"
	__table_args__ = (
		UniqueConstraint(
			"seller_company_id",
			"buyer_company_id",
			"number",
			name="uq_supply_contract_seller_buyer_number",
		),
	)

	number: Mapped[str] = mapped_column(String(10), nullable=False)
	date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
	officials_json: Mapped[Optional[list]] = mapped_column(JSON)
	terms_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

	specifications: Mapped[list["SupplyContractSpecification"]] = relationship("SupplyContractSpecification", back_populates="supply_contract", cascade="all, delete-orphan")

	supplier_details_check: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
	buyer_details_check: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
	cover_letter_check: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

	buyer_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
	seller_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)


class SupplyContractSpecification(Base):
	"""Спецификация договора поставки"""
	__tablename__ = "supply_contract_specification"
	__table_args__ = (
		UniqueConstraint("supply_contract_id", "spec_number", name="uq_supply_contract_spec_number"),
	)

	supply_contract_id: Mapped[int] = mapped_column(ForeignKey("supply_contract.id", ondelete="CASCADE"), nullable=False, index=True)

	spec_number: Mapped[str] = mapped_column(String(10), nullable=False)
	spec_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
	spec_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
	spec_items: Mapped[list["SpecificationItem"]] = relationship("SpecificationItem", back_populates="specification", cascade="all, delete-orphan")

	supply_contract: Mapped["SupplyContract"] = relationship("SupplyContract", back_populates="specifications")


class SpecificationItem(Base):
	"""Позиция спецификации"""
	__tablename__ = "specification_item"

	specification_id: Mapped[int] = mapped_column(ForeignKey("supply_contract_specification.id", ondelete="CASCADE"), nullable=False, index=True)
	specification: Mapped["SupplyContractSpecification"] = relationship("SupplyContractSpecification", back_populates="spec_items")

	name: Mapped[str] = mapped_column(String(255), nullable=False)
	article: Mapped[Optional[str]] = mapped_column(String(16))
	quantity: Mapped[int] = mapped_column(Integer, nullable=False)
	units: Mapped[str] = mapped_column(String(32), nullable=False)
	price: Mapped[float] = mapped_column(Float, nullable=False)
	amount: Mapped[float] = mapped_column(Float, nullable=False)
	position: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class CompanyContract(Base):
	"""Договор между компаниями (ЛК «Договоры») — основание для счёта на оплату."""
	__tablename__ = "company_contract"
	__table_args__ = (
		UniqueConstraint(
			"seller_company_id",
			"buyer_company_id",
			"number",
			name="uq_company_contract_seller_buyer_number",
		),
	)

	seller_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
	buyer_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
	number: Mapped[str] = mapped_column(String(20), nullable=False)
	date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SupplyContractTemplateType(str, enum.Enum):
	SUPPLY_CONTRACT = "supply_contract"
	SPECIFICATION = "specification"


class SupplyContractTemplate(Base):
	"""Библиотека HTML-шаблонов договора поставки / спецификации для компании-продавца."""
	__tablename__ = "supply_contract_template"
	__table_args__ = (
		UniqueConstraint(
			"company_id",
			"type",
			"name",
			name="uq_supply_contract_template_company_type_name",
		),
	)

	id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
	company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
	type: Mapped[SupplyContractTemplateType] = mapped_column(
		Enum(
			SupplyContractTemplateType,
			name="supplycontracttemplatetype",
			values_callable=lambda enum_cls: [member.value for member in enum_cls],
		),
		nullable=False,
		index=True,
	)
	name: Mapped[str] = mapped_column(String(128), nullable=False)
	content_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
	is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TransportDocumentType(str, enum.Enum):
	"""Семь типов документов ТЗ «Договор на перевозку грузов» (§1.2)."""

	CARRIAGE_CONTRACT = "carriage_contract"
	CARRIAGE_APPLICATION = "carriage_application"
	CARRIAGE_ORDER = "carriage_order"
	EXPEDITION_CONTRACT = "expedition_contract"
	FORWARDER_ASSIGNMENT = "forwarder_assignment"
	FORWARDER_RECEIPT = "forwarder_receipt"
	WAREHOUSE_RECEIPT = "warehouse_receipt"


# Рамочные типы — список в пикере организаций/договоров
TRANSPORT_FRAMEWORK_TYPES = frozenset(
	{
		TransportDocumentType.CARRIAGE_CONTRACT,
		TransportDocumentType.EXPEDITION_CONTRACT,
	}
)

# Дочерние типы → обязательный родитель
TRANSPORT_CHILD_PARENT: dict[TransportDocumentType, TransportDocumentType] = {
	TransportDocumentType.CARRIAGE_APPLICATION: TransportDocumentType.CARRIAGE_CONTRACT,
	TransportDocumentType.FORWARDER_ASSIGNMENT: TransportDocumentType.EXPEDITION_CONTRACT,
	TransportDocumentType.FORWARDER_RECEIPT: TransportDocumentType.EXPEDITION_CONTRACT,
	TransportDocumentType.WAREHOUSE_RECEIPT: TransportDocumentType.EXPEDITION_CONTRACT,
}


class TransportDocument(Base):
	"""Реестр документов перевозки / экспедиции (не JSON на заказе).

	Уникальность номеров — partial indexes в миграции:
	- без родителя: (owner, carrier, type, number);
	- с родителем: (parent_id, type, number).
	"""

	__tablename__ = "transport_document"

	owner_company_id: Mapped[int] = mapped_column(
		ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
	)
	carrier_company_id: Mapped[int] = mapped_column(
		ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
	)
	doc_type: Mapped[TransportDocumentType] = mapped_column(
		Enum(
			TransportDocumentType,
			name="transportdocumenttype",
			values_callable=lambda enum_cls: [member.value for member in enum_cls],
		),
		nullable=False,
		index=True,
	)
	number: Mapped[str] = mapped_column(String(32), nullable=False)
	date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
	parent_id: Mapped[Optional[int]] = mapped_column(
		ForeignKey("transport_document.id", ondelete="CASCADE"),
		nullable=True,
		index=True,
	)
	# Сделка (Order.id), к которой привязан документ; у рамочных обычно NULL (переиспользуются)
	deal_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
	payload_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(
		DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
	)


class ContractConditionTemplateType(str, enum.Enum):
	BILL_CONTRACT = "bill_contract"
	BILL_OFFER = "bill_offer"


class ContractConditionTemplate(Base):
	"""Шаблоны условий для счёт-договора / счёт-оферты (ЛК, company-scoped)."""
	__tablename__ = "contract_condition_template"
	__table_args__ = (
		UniqueConstraint(
			"company_id",
			"type",
			"name",
			name="uq_contract_condition_template_company_type_name",
		),
	)

	id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
	company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
	type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
	name: Mapped[str] = mapped_column(String(128), nullable=False)
	content_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
	is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
	created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
	updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)