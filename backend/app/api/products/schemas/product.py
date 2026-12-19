from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, Field, computed_field, ConfigDict, field_validator, model_validator

from app.api.products.models.product import ProductType
from app.core.config import settings


class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    article: str = Field(..., min_length=1, max_length=100)
    type: ProductType = ProductType.GOOD
    price: float = Field(..., gt=0)
    unit_of_measurement: Optional[str] = Field(None, max_length=100)
    is_hidden: bool = False
    net_weight: Optional[float] = Field(None, ge=0)
    gross_weight: Optional[float] = Field(None, ge=0)


class AccountingCode(BaseModel):
    accounting_code: str | None = Field(None, max_length=100)

    @field_validator("accounting_code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


class MissingProductWeight(ValueError):
    def __init__(self):
        super().__init__("Для товара укажите вес нетто и брутто")


def require_weights(kind: ProductType, net: float | None, gross: float | None) -> None:
    if kind == ProductType.GOOD and (net is None or gross is None):
        raise MissingProductWeight()


class ProductCreate(ProductBase, AccountingCode):
    characteristics: List[dict] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_weights(self):
        require_weights(self.type, self.net_weight, self.gross_weight)
        return self


class ProductCreateWithFiles(ProductCreate):
    """Схема для создания продукта с файлами"""


class ProductUpdate(AccountingCode):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    article: Optional[str] = Field(None, min_length=1, max_length=100)
    type: Optional[ProductType] = None
    price: Optional[float] = Field(None, gt=0)
    unit_of_measurement: Optional[str] = Field(None, max_length=100)
    is_hidden: Optional[bool] = None
    characteristics: Optional[List[dict]] = None
    net_weight: Optional[float] = Field(None, ge=0)
    gross_weight: Optional[float] = Field(None, ge=0)


class CatalogProductResponse(ProductBase):
    id: int
    slug: str
    raw_images: List[str] = Field(alias="images")
    characteristics: List[dict]
    is_deleted: bool
    company_id: int
    created_at: datetime
    updated_at: datetime

    @computed_field
    def images(self) -> List[str]:
        return [f"{settings.BASE_IMAGE_URL}{image}" for image in self.raw_images]

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True
    )


class ProductResponse(CatalogProductResponse, AccountingCode):
    """Карточка владельца с внутренним кодом."""


class ProductPublicItemResponse(ProductBase):
    is_deleted: bool | None = Field(exclude=True)
    is_hidden: bool | None = Field(exclude=True)
    slug: str
    raw_images: List[str] = Field(alias="images", exclude=True)

    @computed_field
    @property
    def logo_url(self) -> Optional[str]:
        if hasattr(self, 'raw_images') and self.raw_images:
            return f"{settings.BASE_IMAGE_URL}{self.raw_images[0]}"
        else:
            return None

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True
    )


class CatalogProductListResponse(BaseModel):
    products: List[CatalogProductResponse]
    total: int
    page: int
    per_page: int


class ProductListResponse(CatalogProductListResponse):
    products: List[ProductResponse]


class ProductWithCompanyResponse(ProductBase):
    id: int
    slug: str
    raw_images: List[str] = Field(alias="images")
    characteristics: List[dict]
    is_deleted: bool
    company_id: int
    company_name: str
    created_at: datetime
    updated_at: datetime

    @computed_field
    def images(self) -> List[str]:
        return [f"{settings.BASE_IMAGE_URL}{image}" for image in self.raw_images]

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True
    )


class ProductListPublicResponse(BaseModel):
    products: List[ProductPublicItemResponse]
    total: int
    page: int
    per_page: int


class ServiceWithCompanyResponse(ProductBase):
    id: int
    slug: str
    raw_images: List[str] = Field(alias="images")
    characteristics: List[dict]
    is_deleted: bool
    company_id: int
    company_name: str
    created_at: datetime
    updated_at: datetime

    @computed_field
    def images(self) -> List[str]:
        return [f"{settings.BASE_IMAGE_URL}{image}" for image in self.raw_images]

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True
    )


class ProductListWithCompanyResponse(BaseModel):
    products: List[ProductWithCompanyResponse]
    total: int
    page: int
    per_page: int


class ServiceListWithCompanyResponse(BaseModel):
    products: List[ServiceWithCompanyResponse]
    total: int
    page: int
    per_page: int
