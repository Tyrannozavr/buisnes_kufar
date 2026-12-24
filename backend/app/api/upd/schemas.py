from datetime import date as Date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator


CURRENCIES = {
    "643": ("RUB", "Российский рубль"),
    "840": ("USD", "Доллар США"),
    "978": ("EUR", "Евро"),
    "156": ("CNY", "Китайский юань"),
    "933": ("BYN", "Белорусский рубль"),
}

Number = Annotated[
    Decimal, Field(ge=0, lt=10**13), PlainSerializer(float, return_type=float, when_used="json")
]


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Party(BaseModel):
    name: str
    address: str
    inn_kpp: str


class Amounts(BaseModel):
    model_config = ConfigDict(str_max_length=20000, extra="forbid")
    subtotal: Number = Decimal(0)
    vat: Number = Decimal(0)
    total: Number = Decimal(0)

    def set_amounts(self, subtotal: Decimal, vat: Decimal, total: Decimal):
        if total >= 10**13:
            raise ValueError("Слишком большая сумма документа")
        self.subtotal, self.vat, self.total = subtotal, vat, total


class Item(Amounts):
    article: str
    name: str
    unit_code: str
    unit: str
    quantity: Number
    price: Number
    excise: Number
    vat_rate: Number = Field(le=100)

    @model_validator(mode="after")
    def calculate(self):
        self.quantity = self.quantity.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        self.price = money(self.price)
        self.excise = money(self.excise)
        subtotal = money(self.quantity * self.price)
        vat = money(subtotal * self.vat_rate / 100)
        self.set_amounts(subtotal, vat, subtotal + self.excise + vat)
        return self


class Doc(Amounts):
    number: str
    date: Date
    status: Literal[1, 2]
    seller: Party
    buyer: Party
    shipper: str = ""
    consignee: str = ""
    currency: str = "643"
    director: str = ""
    accountant: str = ""
    is_ip: bool = False
    ogrnip: str = ""
    contract: str = ""
    transport: str = ""
    transferred_by: str = ""
    responsible: str = ""
    items: list[Item] = Field(max_length=5000)
    overrides: dict[str, str] = Field(default_factory=dict, max_length=2000)

    @model_validator(mode="after")
    def calculate(self):
        if self.currency not in CURRENCIES:
            raise ValueError("Неизвестный код валюты")
        self.set_amounts(
            sum((i.subtotal for i in self.items), Decimal(0)),
            sum((i.vat for i in self.items), Decimal(0)),
            sum((i.total for i in self.items), Decimal(0)),
        )
        return self


class Scan(BaseModel):
    name: str
    url: str


class UpdResponse(BaseModel):
    document: Doc | None = None
    defaults: Doc | None = None
    loading_addresses: list[str]
    receiving_addresses: list[str]
    officials: list[str]
    can_edit: bool
    scans: list[Scan]
    sent_at: datetime | None
    warning: str | None = None
