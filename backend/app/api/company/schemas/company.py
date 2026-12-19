import enum
from datetime import datetime
from typing import Optional, List, Union, TYPE_CHECKING

from pydantic import BaseModel, EmailStr, HttpUrl, constr, Field, ConfigDict, computed_field, \
    model_validator

from app.api.company.models.company import TradeActivity, BusinessType
from app.api.company.registration import registration_kpp
from app.api.company.schemas.company_officials import CompanyOfficialUpdate, CompanyOfficial
from app.core.config import settings

if TYPE_CHECKING:
    from app.api.authentication.models.user import User


class CompanyBase(BaseModel):
    # Allow payloads to use either field names (snake_case) or aliases (camelCase).
    # This is important for update/create flows where frontend may send snake_case keys.
    model_config = ConfigDict(populate_by_name=True)

    name: str
    type: str
    trade_activity: TradeActivity
    business_type: BusinessType
    activity_type: str
    description: Optional[str] = None

    # Location
    country: str
    federal_district: str
    region: str
    city: str

    # Legal information
    full_name: str
    inn: constr(min_length=10, max_length=12)
    ogrn: constr(min_length=13, max_length=15)
    kpp: str = ""
    registration_date: datetime
    legal_address: str
    production_address: Optional[str] = None
    index: Optional[str] = None

    # Contact information
    phone: constr(min_length=10, max_length=20)
    email: EmailStr
    website: Optional[HttpUrl] = None
    
    # Bank details / Payment information
    current_account_number: Optional[constr(min_length=20, max_length=20)] = Field(None, alias='currentAccountNumber')
    bic: Optional[constr(min_length=9, max_length=9)] = None
    vat_rate: Optional[int] = Field(None, ge=0, le=25, alias='vatRate')  # НДС от 0 до 25%
    correspondent_bank_account: Optional[constr(min_length=20, max_length=20)] = Field(None, alias='correspondentBankAccount')
    bank_name: Optional[str] = Field(None, alias='bankName')


class CompanyCreate(CompanyBase):
    @model_validator(mode="after")
    def validate_registration(self):
        self.kpp = registration_kpp(self.type, self.inn, self.ogrn, self.kpp)
        return self


class CompanyCreateInactive(BaseModel):
    """Схема для создания неактивной компании при регистрации пользователя"""
    name: str = "Новая компания"
    type: str = "ООО"
    trade_activity: TradeActivity = TradeActivity.SELLER
    business_type: BusinessType = BusinessType.BOTH
    activity_type: str = "Деятельность не указана"
    description: Optional[str] = None

    # Location - используем значения по умолчанию
    country: str = "Россия"
    federal_district: str = "Центральный федеральный округ"
    region: str = "Москва"
    city: str = "Москва"

    # Legal information - заполняем из данных пользователя
    full_name: str
    inn: str = "0000000000"  # Временное значение
    ogrn: Optional[str] = ""  # Временное значение
    kpp: str = "000000000"  # Временное значение
    registration_date: datetime
    legal_address: str = "Адрес не указан"
    production_address: Optional[str] = None

    # Contact information - заполняем из данных пользователя
    phone: str
    email: str
    website: Optional[str] = None


class CompanyLogoUrlMixin(BaseModel):
    logo: Optional[str] = Field(default=None, exclude=True)

    @computed_field
    @property
    def logo_url(self) -> Optional[str]:
        if self.logo:
            return f"{settings.BASE_IMAGE_URL}{self.logo}"
        return None


class CompanyUpdate(BaseModel):
    # Accept both `vat_rate` and `vatRate` (and the same for other aliased fields).
    model_config = ConfigDict(populate_by_name=True)

    name: Optional[str] = None
    logo: Optional[str] = None
    type: Optional[str] = None
    trade_activity: Optional[TradeActivity] = None
    business_type: Optional[BusinessType] = None
    activity_type: Optional[str] = None
    description: Optional[str] = None

    # Location
    country: Optional[str] = None
    federal_district: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None

    # Legal information
    full_name: Optional[str] = None
    inn: Optional[constr(min_length=10, max_length=12)] = None
    ogrn: Optional[Union[
        str, int
        # constr(min_length=13, max_length=15),
        # conint(ge=10**12, lt=10**15)
    ]] = None
    kpp: Optional[Union[
        str,
        int,
        # constr(min_length=9, max_length=9),
        # conint(ge=10**8, lt=10**9)
    ]] = None
    registration_date: Optional[datetime] = None
    legal_address: Optional[str] = None
    production_address: Optional[str] = None
    index: Optional[str] = None

    # Contact information
    phone: Optional[constr(min_length=10, max_length=20)] = None
    email: Optional[EmailStr] = None
    website: Optional[Union[HttpUrl, str]] = None
    
    # Bank details / Payment information
    current_account_number: Optional[constr(min_length=20, max_length=20)] = Field(None, alias='currentAccountNumber')
    bic: Optional[constr(min_length=9, max_length=9)] = None
    vat_rate: Optional[int] = Field(None, ge=0, le=25, alias='vatRate')
    correspondent_bank_account: Optional[constr(min_length=20, max_length=20)] = Field(None, alias='correspondentBankAccount')
    bank_name: Optional[str] = Field(None, alias='bankName')

    @model_validator(mode='before')
    @classmethod
    def validate_website(cls, values):
        if 'website' in values and isinstance(values['website'], HttpUrl):
            values['website'] = str(values['website'])
        return values

    # Officials
    officials: Optional[List[CompanyOfficialUpdate]] = None


class Company(CompanyBase):
    id: int
    slug: str
    logo: Optional[str] = None
    total_views: int
    monthly_views: int
    total_purchases: int
    created_at: datetime
    updated_at: datetime
    user_id: int
    officials: List[CompanyOfficial]

    class Config:
        from_attributes = True


class CompanyStatisticsResponse(BaseModel):
    total_products: int
    total_views: int | None
    monthly_views: int | None
    registration_date: datetime
    total_purchases: int | None


class CompanyResponse(CompanyLogoUrlMixin):
    id: int
    name: str
    slug: str
    type: str
    trade_activity: TradeActivity
    business_type: BusinessType
    activity_type: str
    description: Optional[str] = None
    country: str
    federal_district: str
    region: str
    city: str
    full_name: str
    inn: str | None
    ogrn: str | int | None
    kpp: str | int | None
    registration_date: datetime
    legal_address: str
    production_address: Optional[str] = None
    index: Optional[str] = None
    phone: str
    email: str
    website: Optional[str] = None
    
    # Bank details / Payment information
    current_account_number: Optional[str] 
    bic: Optional[str] = None
    vat_rate: Optional[int]
    correspondent_bank_account: Optional[str]
    bank_name: Optional[str]
    
    officials: List[CompanyOfficial]
    total_views: int
    monthly_views: int
    total_purchases: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ShortCompanyResponse(CompanyLogoUrlMixin):
    slug: str
    name: str

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CompanyProfileResponse(BaseModel):
    """Response model that combines user and company data for profile display"""
    id: Optional[int] = None
    name: Optional[str] = None
    logo: Optional[str] = None
    slug: Optional[str] = None
    email: str
    inn: Optional[str] = None
    position: Optional[str] = None
    is_company_created: bool = False

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": None,
                "name": None,
                "logo": None,
                "email": "user@example.com",
                "inn": "1234567890",
                "position": "Manager",
                "is_company_created": False
            }
        }

    @classmethod
    def create_default(cls, user: "User") -> "CompanyProfileResponse":
        """Create a default response with user data when company doesn't exist"""
        return cls(
            id=None,
            name=None,
            logo=None,
            email=user.email,
            inn=None,  # ИНН не относится к пользователю
            position=user.position,
            is_company_created=False
        )

    @classmethod
    def create_with_company(cls, company: "Company", user: "User") -> "CompanyProfileResponse":
        """Create a response with both user and company data"""
        return cls(
            id=company.id,
            name=company.name,
            logo=company.logo,
            email=user.email,
            inn=company.inn,  # ИНН берется из компании
            position=user.position,
            is_company_created=True
        )


class CompanyRelationType(str, enum.Enum):
    SUPPLIER = "supplier"
    BUYER = "buyer"
    PARTNER = "partner"
    CARRIER = "carrier"


class CompanyRelationCreate(BaseModel):
    related_company_id: int
    relation_type: CompanyRelationType


class CompanyRelationResponse(BaseModel):
    id: int
    company_id: int
    related_company_id: int
    relation_type: CompanyRelationType
    created_at: datetime

    class Config:
        from_attributes = True
