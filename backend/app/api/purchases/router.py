from typing import Annotated, List, Literal, Optional
import asyncio
from fastapi import APIRouter, BackgroundTasks, HTTPException, Depends, File, UploadFile, Form, Query, status, Path, Body
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field

from app.db.dependencies import async_db_dep
from app.core.config import settings
from app.api.authentication.dependencies import get_current_user
from app_logging.logger import logger
from app.api.authentication.models.user import User
from app.api.company.trade_activity_guards import require_not_logistics_company
from app.api.purchases.dependencies import (
	deal_service_dep_annotated,
	supply_contract_service_dep_annotated,
	supply_contract_template_service_dep_annotated,
	company_contract_service_dep_annotated,
	contract_condition_template_service_dep_annotated,
	transport_document_service_dep_annotated,
)
from app.api.purchases.services import DealService, OnlySellerCanModifyDealError, DealChangeReviewForbiddenError, BuyerOrderUpdateForbiddenError
from app.api.purchases.services.supply_contract import SupplyContractAlreadyExistsError
from app.api.purchases.models import SupplyContractTemplateType
from app.api.purchases.schemas import (
    DealCreate, DealUpdate, DealResponse, DealListResponse,
    DealIdsBody,
    BuyerDealResponse, SellerDealResponse, DocumentUpload, DocumentResponse,
    CheckoutRequest, CheckoutItem, CheckoutResponse,
    DocumentNumberDateRequest, BillResponse, ContractResponse, SupplyContractNumberResponse,
    TransportContractAssignRequest, TransportContractResponse,
    TransportDocumentCreate, TransportDocumentBindRequest, TransportDocumentUpdate,
    TransportDocumentResponse, TransportDocumentListResponse,
    TransportDocumentNextNumberResponse,
    ClosingDocumentAssignRequest, ClosingDocumentResponse,
    SupplyContractCreate, SupplyContractUpdate, SupplyContractResponse, SupplyContractExistsResponse,
    CompanyContractCreate,
    CompanyContractListResponse,
    CompanyContractNextNumberResponse,
    CompanyContractResponse,
    CompanyContractUpdate,
    BindSupplyContractToDealRequest, BindSupplySpecificationToDealRequest,
    SpecificationCreate, SpecificationUpdate, SpecificationResponse,
    SupplyContractTemplateCreate, SupplyContractTemplateUpdate, SupplyContractTemplateResponse,
    ContractConditionTemplateCreate, ContractConditionTemplateUpdate, ContractConditionTemplateResponse,
    DealChangeReviewResponse,
)
from app.api.purchases.schemas import DealStatus
from app.api.purchases.schemas.document_context import DocumentContextResponse
from app.api.purchases.services.document_context import DocumentContextService
from app.api.purchases.deal_docx_context import build_deal_docx_context
from app.api.purchases.services.docx_template_service import (
	BILL_CONTRACT_DOCX_FILENAME,
	BILL_DOCX_FILENAME,
	BILL_OFFER_DOCX_FILENAME,
	ORDER_DOCX_FILENAME,
	SUPPLY_CONTRACT_DOCX_FILENAME,
	DocxTemplateRenderError,
	render_docx_bytes,
	resolve_docx_template_path,
)
from app.api.purchases.services.gotenberg_pdf_service import (
	PdfConversionFailedError,
	PdfConversionNotConfiguredError,
	convert_docx_bytes_to_pdf,
)
from app.api.purchases.services.transport_document_docx import (
	build_transport_document_docx_bytes,
)

router = APIRouter(
	tags=["purchases", "orders", "deals", "documents", "business"],
	dependencies=[Depends(require_not_logistics_company)],
)

# --- OpenAPI / Swagger: бинарные ответы и параметр deal_id для сгенерированных документов ---
DealGeneratedDownloadId = Annotated[
	int,
	Path(
		description="ID сделки (как в GET /purchases/deals/{deal_id})",
		gt=0,
		example=123,
	),
]

_OPENAPI_DOCX_BINARY = {
	"description": "Файл Word (.docx), OOXML. Заголовок Content-Disposition: attachment.",
	"content": {
		"application/vnd.openxmlformats-officedocument.wordprocessingml.document": {
			"schema": {"type": "string", "format": "binary"},
		},
	},
}

_OPENAPI_PDF_BINARY = {
	"description": "Файл PDF: шаблон docxtpl → Gotenberg (LibreOffice). Content-Disposition: attachment.",
	"content": {
		"application/pdf": {
			"schema": {"type": "string", "format": "binary"},
		},
	},
}

_OPENAPI_GEN_DOCX_ERRORS = {
	404: {"description": "Компания не найдена, сделка не найдена или нет доступа"},
	500: {"description": "Файл шаблона .docx на сервере отсутствует"},
}

_OPENAPI_GEN_PDF_ERRORS = {
	**_OPENAPI_GEN_DOCX_ERRORS,
	413: {"description": "DOCX превышает GOTENBERG_MAX_DOCX_BYTES"},
	502: {"description": "Gotenberg недоступен или ошибка конвертации"},
	503: {"description": "Не задан GOTENBERG_URL — выдача PDF отключена"},
}

# Пример полного DealResponse для OpenAPI / Swagger (bill с contract_terms_contract / contract_terms_text_contract)
_DEAL_RESPONSE_EXAMPLE = {
    "id": 321,
    "version": 1,
    "buyer_company_id": 10,
    "seller_company_id": 20,
    "buyer_order_number": "00042",
    "seller_order_number": "00058",
    "status": "Активная",
    "total_amount": 246.9,
    "total_amount_word": "двести сорок шесть рублей, девяносто копеек",
    "total_amount_excl_vat": 246.9,
    "amount_vat_rate": 0.0,
    "amount_with_vat_rate": False,
    "comments": "Комментарий к сделке",
    "contract_date": "2026-02-19T10:00:00",
    "bill_date": "2026-02-19T10:00:00",
    "supply_contract_date": "2026-02-19T10:00:00",
    "closing_documents": [],
    "others_documents": [],
    "created_at": "2026-02-19T10:00:00",
    "updated_at": "2026-02-19T11:00:00",
    "role": "buyer",
    "contract": [{"number": "Д-001", "date": "2026-02-19T10:00:00"}],
    "bill": {
        "number": "СЧ-001",
        "reason": "Оплата по счёту № СЧ-001",
        "payment_terms": "3",
        "payment_terms_contract": "Оплата в течение 5 рабочих дней",
        "delivery_terms_contract": "",
        "additional_info": "Счет действителен 3 банковских дня",
        "contract_terms_contract": "standard-delivery-supplier",
        "contract_terms_text_contract": "",
        "payment_terms_offer": "",
        "contract_terms_offer": "standard-delivery-supplier",
        "contract_terms_text_offer": "",
        "additional_info_offer": "",
        "officials": [
            {"id": 1, "full_name": "Иванов И.И.", "position": "Генеральный директор"},
            {"id": 2, "full_name": "Петрова П.П.", "position": "Главный бухгалтер"},
        ],
    },
    "supply_contract": {
			"number": "ДП-001",
			"officials": [
				{"id": 1, "full_name": "Иванов И.И.", "position": "Генеральный директор", "is_base": True, "base_document": "приказа", "base_document_name": "123456789фывафыв"},
				{"id": 2, "full_name": "Петрова П.П.", "position": "Главный бухгалтер", "is_base": False, "base_document": "устава", "base_document_name": "1234567890фывафы"}
			]
		},
    "items": [
        {
            "id": 1,
            "order_id": 321,
            "product_name": "Товар",
            "product_slug": "tovar",
            "product_description": None,
            "product_article": "ART-001",
            "logo_url": None,
            "quantity": 2,
            "unit_of_measurement": "шт",
            "price": 123.45,
            "amount": 246.9,
            "position": 1,
            "created_at": "2026-02-19T10:00:00",
            "updated_at": "2026-02-19T11:00:00",
        }
    ],
    "buyer_company": {
        "company_id": 10,
        "company_name": "ООО Покупатель",
        "owner_name": "Сидоров С.С.",
        "slug": "ooo-pokupatel",
        "inn": "1234567890",
        "phone": "+375291234567",
        "email": "buyer@example.com",
        "legal_address": "г. Минск, ул. Примерная, 1",
        "production_address": "",
        "index": "220000",
        "kpp": "123456789",
        "account_number": "BY12345678901234567890",
        "correspondent_bank_account": "30101810100000000593",
        "bank_name": "Банк",
        "bic": "123456789",
        "vat_rate": 20,
    },
    "seller_company": {
        "company_id": 20,
        "company_name": "ООО Продавец",
        "owner_name": "Иванов И.И.",
        "slug": "ooo-prodavets",
        "inn": "0987654321",
        "phone": "+375299876543",
        "email": "seller@example.com",
        "legal_address": "г. Минск, ул. Другая, 2",
        "production_address": "",
        "index": "220001",
        "kpp": "987654321",
        "account_number": "BY98765432109876543210",
        "correspondent_bank_account": "30101810100000000594",
        "bank_name": "Банк",
        "bic": "987654321",
        "vat_rate": 20,
    },
}


@router.post(
    "/deals",
    response_model=DealResponse,
    tags=["deals", "orders", "create"],
    responses={
        200: {
            "description": "Сделка создана (формат DealResponse, в т.ч. bill.contract_terms_contract / contract_terms_text_contract)",
            "content": {"application/json": {"example": _DEAL_RESPONSE_EXAMPLE}},
        },
    },
)
async def create_deal(
    deal_data: DealCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated
):
    """
    Создание нового заказа
    
    Создает новую сделку между покупателем (текущий пользователь) и продавцом.
    Автоматически генерируются номера заказов для обеих сторон.
    """
    # Получаем компанию пользователя
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    
    try:
        deal = await deal_service.create_deal(deal_data, company.id)
        if not deal:
            raise HTTPException(status_code=400, detail="Failed to create deal")
        return deal
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to create deal for company %s", company.id)
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get("/buyer/deals", response_model=List[BuyerDealResponse], tags=["buyer", "orders", "list"])
async def get_buyer_deals(
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
):
    """
    Получение заказов покупателя
    
    Возвращает список всех заказов, где текущий пользователь является покупателем.
    Включает информацию о поставщиках и статусах заказов.
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    
    deals, total = await deal_service.get_buyer_deals(company.id, skip, limit)
    
    # Преобразуем в формат для покупателя
    buyer_deals = []
    for deal in deals:
        buyer_deals.append(BuyerDealResponse(
            id=deal.id,
            version=deal.version,
            buyer_company_id=deal.buyer_company_id,
            seller_company_id=deal.seller_company_id,
            buyer_order_number=deal.buyer_order_number,
            seller_order_number=deal.seller_order_number,
            status=deal.status,
            total_amount=deal.total_amount,
            total_amount_excl_vat=getattr(deal, "total_amount_excl_vat", 0.0),
            created_at=deal.created_at,
            updated_at=deal.updated_at,
            supplier_name=deal.seller_company.name if deal.seller_company else "Unknown",
            supplier_inn=deal.seller_company.inn if deal.seller_company else None,
            supplier_phone=deal.seller_company.phone if deal.seller_company else None
        ))
    
    return buyer_deals


@router.get("/seller/deals", response_model=List[SellerDealResponse], tags=["seller", "orders", "list"])
async def get_seller_deals(
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
):
    """
    Получение заказов продавца
    
    Возвращает список всех заказов, где текущий пользователь является продавцом.
    Включает информацию о покупателях и статусах заказов.
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    
    deals, total = await deal_service.get_seller_deals(company.id, skip, limit)
    
    # Преобразуем в формат для продавца
    seller_deals = []
    for deal in deals:
        seller_deals.append(SellerDealResponse(
            id=deal.id,
            version=deal.version,
            buyer_company_id=deal.buyer_company_id,
            seller_company_id=deal.seller_company_id,
            buyer_order_number=deal.buyer_order_number,
            seller_order_number=deal.seller_order_number,
            status=deal.status,
            total_amount=deal.total_amount,
            total_amount_excl_vat=getattr(deal, "total_amount_excl_vat", 0.0),
            created_at=deal.created_at,
            updated_at=deal.updated_at,
            buyer_name=deal.buyer_company.name if deal.buyer_company else "Unknown",
            buyer_inn=deal.buyer_company.inn if deal.buyer_company else None,
            buyer_phone=deal.buyer_company.phone if deal.buyer_company else None
        ))
    
    return seller_deals


@router.post(
    "/deals/by-ids",
    response_model=List[DealResponse],
    tags=["deals", "orders", "batch"],
    summary="Получение сделок по списку ID",
    description="Принимает массив id в теле запроса. Возвращает массив сделок в том же формате, что и GET /deals/{deal_id}. Сделки без доступа пропускаются.",
    responses={
        200: {
            "description": "Массив сделок (в том же формате, что и GET /deals/{deal_id})",
            "content": {
                "application/json": {
                    "example": [_DEAL_RESPONSE_EXAMPLE]
                }
            }
        },
        404: {"description": "Компания пользователя не найдена"},
    },
)
async def get_deals_by_ids(
    body: DealIdsBody = Body(example={"ids": [1, 2, 3]}),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    """Получение сделок по массиву ID (последние версии)."""
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    deals = await deal_service.get_deals_by_ids(body.ids, company.id)
    return deals


@router.get(
    "/deals/{deal_id}",
    response_model=DealResponse,
    tags=["deals", "orders", "detail"],
    summary="Получение последней версии заказа по ID сделки",
    responses={
        200: {
            "description": "Возвращена последняя версия сделки",
            "content": {
                "application/json": {
                    "example": {**_DEAL_RESPONSE_EXAMPLE, "version": 3, "comments": "latest version"}
                }
            }
        },
        404: {"description": "Заказ не найден или компания пользователя не участвует в сделке"},
    },
)
async def get_deal(
    deal_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated
):
    """
    Получение конкретного заказа по ID сделки.

    По умолчанию возвращает последнюю версию (`max(version)`).
    Возвращает детальную информацию о заказе включая все позиции и документы.
    Доступ только для участников сделки (покупателя или продавца).
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    
    deal = await deal_service.get_deal_by_id(deal_id, company.id)
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    
    return deal


@router.get(
	"/deals/{deal_id}/document-context",
	response_model=DocumentContextResponse,
	tags=["deals", "documents"],
	summary="Общие данные бланков заказа (стороны, адреса, документы перевозки)",
)
async def get_deal_document_context(
	deal_id: int,
	db: async_db_dep,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	"""
	Один пакет на заказ: реквизиты продавца и покупателя, их должностные лица
	и адреса заполнения, перевозчики документов перевозки и сами эти документы.
	Редактор забирает его один раз и дальше переключает бланки без новых запросов.
	"""
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	context = await DocumentContextService(db).get_for_deal(deal_id, company.id)
	if not context:
		raise HTTPException(status_code=404, detail="Deal not found")
	return context


@router.put(
    "/deals/{deal_id}",
    response_model=DealResponse,
    tags=["deals", "orders", "update"],
    summary="Обновление последней версии заказа",
    responses={
        200: {
            "description": "Последняя версия заказа успешно обновлена",
            "content": {
                "application/json": {
                    "example": {
                        **_DEAL_RESPONSE_EXAMPLE,
                        "version": 3,
                        "comments": "updated latest version",
                        "updated_at": "2026-02-19T11:30:00",
                    }
                }
            }
        },
        403: {"description": "Доступ запрещён: компания пользователя не является покупателем или продавцом по этой сделке"},
        404: {"description": "Заказ не найден по указанному ID"},
        422: {"description": "Ошибка валидации тела запроса (DealUpdate)"},
    },
)
async def update_deal(
    deal_id: int,
    deal_data: DealUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated
):
    """
    Обновление заказа по ID сделки.

    Обновляет только последнюю версию сделки (in-place), новую версию не создает.
    Позволяет изменить статус, комментарии или позиции заказа (поле **items** в формате **OrderItemUpdate**:
    допускаются `quantity >= 0`, `price >= 0`).
    Все изменения записываются в историю.
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    order_exists = await deal_service.get_order_by_id_only(deal_id)
    if not order_exists:
        raise HTTPException(status_code=404, detail="Deal not found")

    try:
        deal = await deal_service.update_deal(deal_id, deal_data, company.id)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal")
    except BuyerOrderUpdateForbiddenError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Error updating deal %s", deal_id)
        raise HTTPException(status_code=500, detail="Internal server error") from e

    if not deal:
        raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this deal")
    return deal


class DeleteDealResponse(BaseModel):
    """Схема ответа при удалении сделки (все версии)."""
    message: str = "Deal versions deleted successfully"
    deal_id: int


@router.delete(
    "/deals/{deal_id}",
    response_model=DeleteDealResponse,
    status_code=status.HTTP_200_OK,
    tags=["deals", "orders", "delete"],
    summary="Удаление заказа (все версии)",
    description="""
    Удаление заказа по ID сделки (все версии).
    
    **Доступ:** Только для участников сделки (покупателя или продавца)
    
    **Действия при удалении:**
    - Удаляются все версии заказа
    - Каскадно удаляются все позиции заказа (order_items)
    - Каскадно удаляется история изменений заказа (order_history)
    
    **Ошибки:**
    - `404` - Заказ не найден или у пользователя нет доступа
    - `404` - Компания пользователя не найдена
    """,
    responses={
        200: {
            "description": "Заказ успешно удален",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Deal versions deleted successfully",
                        "deal_id": 123
                    }
                }
            }
        },
        404: {
            "description": "Заказ не найден или доступ запрещен",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Deal not found or access denied"
                    }
                }
            }
        }
    }
)
async def delete_deal(
    deal_id: int = Path(..., description="ID сделки для удаления", example=123, gt=0),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...
):
    """
    Удаление заказа
    
    Удаляет все версии заказа по ID сделки. Доступно только для участников сделки
    (покупателя или продавца).
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found for this user"
        )
    
    try:
        deleted = await deal_service.delete_deal(deal_id, company.id)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deal not found or access denied"
        )
    
    return DeleteDealResponse(message="Deal versions deleted successfully", deal_id=deal_id)


@router.post(
    "/deals/{deal_id}/versions",
    response_model=DealResponse,
    tags=["deals", "orders", "versions", "create"],
    summary="Создание новой версии заказа",
    description="""
    Создает новую версию сделки на основе текущей последней версии.

    - `id` сделки остается неизменным
    - `version` увеличивается на 1
    - предыдущие версии сохраняются
    """,
    responses={
        200: {
            "description": "Новая версия сделки создана",
            "content": {
                "application/json": {
                    "example": {
                        **_DEAL_RESPONSE_EXAMPLE,
                        "version": 4,
                        "comments": "copied from previous version",
                        "created_at": "2026-02-19T12:00:00",
                        "updated_at": "2026-02-19T12:00:00",
                    }
                }
            }
        },
        404: {"description": "Сделка не найдена или доступ запрещен"},
    },
)
async def create_new_deal_version(
    deal_id: int = Path(..., description="ID сделки", example=123, gt=0),
    deal_data: DealUpdate = Body(
        default_factory=DealUpdate,
        examples={
            "empty_body_copy_only": {
                "summary": "Создать новую версию без изменений",
                "value": {},
            },
            "copy_with_patch": {
                "summary": "Создать новую версию и обновить поля",
                "value": {
                    "comments": "Новая версия с изменениями",
                    "status": "Активная",
                    "amount_with_vat_rate": True,
                },
            },
        },
    ),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    """Создает новую версию сделки, не затрагивая предыдущие версии, и применяет поля из тела запроса."""
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    try:
        new_version_deal = await deal_service.create_new_deal_version(deal_id, company.id, deal_data)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    except BuyerOrderUpdateForbiddenError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.exception("Error creating deal version %s", deal_id)
        raise HTTPException(status_code=500, detail="Internal server error") from e
    if not new_version_deal:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")
    return new_version_deal


class DeleteLastVersionDealResponse(BaseModel):
    """Схема ответа при удалении последней версии сделки."""
    message: str = "Last deal version deleted successfully"
    deal_id: int
    deleted_version: int


@router.delete(
    "/deals/{deal_id}/versions/last",
    response_model=DeleteLastVersionDealResponse,
    status_code=status.HTTP_200_OK,
    tags=["deals", "orders", "versions", "delete"],
    summary="Удаление последней версии заказа",
    description="""
    Удаляет только последнюю версию сделки (`max(version)`).
    Другие версии с тем же `deal_id` сохраняются.
    """,
    responses={
        200: {
            "description": "Последняя версия сделки удалена",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Last deal version deleted successfully",
                        "deal_id": 321,
                        "deleted_version": 4
                    }
                }
            }
        },
        404: {"description": "Сделка не найдена или доступ запрещен"},
    },
)
async def delete_last_deal_version(
    deal_id: int = Path(..., description="ID сделки", example=123, gt=0),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    """Удаляет только последнюю версию сделки."""
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    try:
        deleted_version = await deal_service.delete_last_deal_version(deal_id, company.id)
    except DealChangeReviewForbiddenError:
        raise HTTPException(
            status_code=403,
            detail="Only counterparty can reject pending changes",
        )
    if deleted_version is None:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")

    return DeleteLastVersionDealResponse(
        deal_id=deal_id,
        deleted_version=deleted_version,
    )


@router.get(
    "/deals/{deal_id}/change-review",
    response_model=DealChangeReviewResponse,
    tags=["deals", "orders", "versions"],
    summary="Проверка неподтверждённых изменений по сделке",
)
async def get_deal_change_review(
    deal_id: int = Path(..., description="ID сделки", gt=0),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    review = await deal_service.get_deal_change_review(deal_id, company.id)
    if not review:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")
    return review


class AcceptDealChangesResponse(BaseModel):
    message: str = "Deal changes accepted"
    deal: DealResponse


@router.post(
    "/deals/{deal_id}/changes/accept",
    response_model=AcceptDealChangesResponse,
    tags=["deals", "orders", "versions"],
    summary="Принять изменения контрагента",
)
async def accept_deal_changes(
    deal_id: int = Path(..., description="ID сделки", gt=0),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    deal = await deal_service.accept_deal_changes(deal_id, company.id)
    if not deal:
        raise HTTPException(
            status_code=403,
            detail="Cannot accept changes: not found, not pending, or you are the proposer",
        )
    return AcceptDealChangesResponse(deal=deal)


class RejectDealChangesResponse(BaseModel):
    message: str = "Deal changes rejected"
    deal_id: int
    deleted_version: int


@router.post(
    "/deals/{deal_id}/changes/reject",
    response_model=RejectDealChangesResponse,
    tags=["deals", "orders", "versions"],
    summary="Отклонить изменения контрагента",
)
async def reject_deal_changes(
    deal_id: int = Path(..., description="ID сделки", gt=0),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    try:
        deleted_version = await deal_service.reject_deal_changes(deal_id, company.id)
    except DealChangeReviewForbiddenError:
        raise HTTPException(
            status_code=403,
            detail="Only counterparty can reject pending changes",
        )
    if deleted_version is None:
        raise HTTPException(
            status_code=403,
            detail="Cannot reject changes: not found, not pending, or you are the proposer",
        )
    return RejectDealChangesResponse(deal_id=deal_id, deleted_version=deleted_version)


@router.post("/deals/{deal_id}/documents", tags=["documents", "upload", "files"])
async def upload_document(
    deal_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated,
    document_type: str = Form(...),
    document_number: str = Form(None),
    document_date: str = Form(None),
    description: str = Form(None),
    file: UploadFile = File(...)
):
    """
    Загрузка документа к заказу в S3.
    Требует настройки S3 (Cloudflare R2, MinIO или AWS S3).
    """
    if not settings.S3_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="S3 storage is not configured. Set S3_BUCKET, S3_ACCESS_KEY, S3_SECRET_KEY (and optionally S3_ENDPOINT_URL for R2/MinIO).",
        )
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    try:
        if not await deal_service.ensure_seller_can_modify_deal(deal_id, company.id):
            raise HTTPException(status_code=404, detail="Deal not found or access denied")
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")

    content = await file.read()
    from app.core.s3 import upload_document as s3_upload_document

    try:
        file_path = await asyncio.to_thread(
            s3_upload_document,
            deal_id,
            file.filename or "document",
            content,
            file.content_type,
        )
    except Exception as e:
        logger.exception("S3 upload failed for deal %s", deal_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to upload file to storage",
        ) from e

    from app.api.purchases.schemas import DocumentUpload
    from datetime import datetime

    document_data = DocumentUpload(
        document_type=document_type,
        document_number=document_number if document_number and str(document_number).strip() else None,
        document_date=datetime.fromisoformat(document_date) if document_date else None,
        description=description,
        original_filename=(file.filename or "").strip() or None,
    )
    try:
        document = await deal_service.add_document(deal_id, document_data, file_path, company.id)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    except Exception as e:
        logger.exception("Failed to add document to deal %s", deal_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add document",
        ) from e
    if not document:
        raise HTTPException(status_code=400, detail="Failed to add document")
    return {"message": "Document uploaded successfully", "document_id": document.id}


@router.get(
    "/deals/{deal_id}/documents",
    response_model=List[DocumentResponse],
    tags=["documents", "list", "files"],
)
async def get_documents(
    deal_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated,
):
    """Получить список документов заказа."""
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    has_access = await deal_service.has_deal_access(deal_id, company.id)
    if not has_access:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")

    documents = await deal_service.get_documents(deal_id, company.id)

    # Возвращаем уже нормализованные DTO, чтобы избежать падений на сериализации ORM-объектов.
    return [
        DocumentResponse(
            document_id=doc.id,
            deal_id=deal_id,
            document_type=doc.document_type,
            document_number=doc.document_number if doc.document_number != "-" else None,
            document_date=doc.document_date.isoformat() if doc.document_date else None,
            document_file_path=doc.document_file_path,
            original_filename=(
                (doc.document_content or {}).get("original_filename")
                if isinstance(doc.document_content, dict)
                else None
            ),
            created_at=doc.created_at.isoformat() if doc.created_at else "",
            updated_at=doc.updated_at.isoformat() if doc.updated_at else "",
        )
        for doc in documents
    ]


async def _serve_deal_docx(
	deal_id: int,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: DealService,
	*,
	template_filename: str,
	attachment_prefix: str,
) -> Response:
	"""Общая выдача .docx по шаблону из DOCX_TEMPLATES_DIR и контексту сделки."""
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	deal = await deal_service.get_deal_by_id(deal_id, company.id)
	if not deal:
		raise HTTPException(status_code=404, detail="Deal not found")
	context = build_deal_docx_context(deal)
	template_path = resolve_docx_template_path(template_filename)
	try:
		content = await asyncio.to_thread(render_docx_bytes, template_path, context)
	except FileNotFoundError:
		logger.exception("Missing DOCX template: %s", template_path)
		raise HTTPException(
			status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
			detail=f"DOCX template is not configured on the server: {template_filename}",
		) from None
	except DocxTemplateRenderError as exc:
		logger.exception("DOCX template render failed: %s (%s)", template_filename, exc)
		raise HTTPException(
			status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
			detail=f"DOCX template render error ({template_filename}): {exc}",
		) from None
	filename = f"{attachment_prefix}-deal-{deal.id}.docx"
	return Response(
		content=content,
		media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
		headers={"Content-Disposition": f'attachment; filename="{filename}"'},
	)


@router.get(
	"/deals/{deal_id}/documents/order.docx",
	tags=["documents", "docx", "generated"],
	summary="Скачать заказ (.docx) по шаблону order.docx",
	description="Сервер подставляет данные сделки в шаблон `order.docx` (docxtpl) и отдаёт файл.",
	responses={
		200: _OPENAPI_DOCX_BINARY,
		**_OPENAPI_GEN_DOCX_ERRORS,
	},
)
async def download_order_docx(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_docx(
		deal_id,
		current_user,
		deal_service,
		template_filename=ORDER_DOCX_FILENAME,
		attachment_prefix="order",
	)


@router.get(
	"/deals/{deal_id}/documents/bill.docx",
	tags=["documents", "docx", "generated"],
	summary="Скачать счёт (.docx) по шаблону bill.docx",
	description="Шаблон `bill.docx`, контекст из сделки (см. build_deal_docx_context).",
	responses={
		200: _OPENAPI_DOCX_BINARY,
		**_OPENAPI_GEN_DOCX_ERRORS,
	},
)
async def download_bill_docx(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_docx(
		deal_id,
		current_user,
		deal_service,
		template_filename=BILL_DOCX_FILENAME,
		attachment_prefix="bill",
	)


@router.get(
	"/deals/{deal_id}/documents/bill-contract.docx",
	tags=["documents", "docx", "generated"],
	summary="Скачать счёт (договор, .docx) по шаблону bill_contract.docx",
	description="Шаблон `bill_contract.docx`.",
	responses={
		200: _OPENAPI_DOCX_BINARY,
		**_OPENAPI_GEN_DOCX_ERRORS,
	},
)
async def download_bill_contract_docx(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_docx(
		deal_id,
		current_user,
		deal_service,
		template_filename=BILL_CONTRACT_DOCX_FILENAME,
		attachment_prefix="bill-contract",
	)


@router.get(
	"/deals/{deal_id}/documents/bill-offer.docx",
	tags=["documents", "docx", "generated"],
	summary="Скачать счёт (оферта, .docx) по шаблону bill_offer.docx",
	description="Шаблон `bill_offer.docx`.",
	responses={
		200: _OPENAPI_DOCX_BINARY,
		**_OPENAPI_GEN_DOCX_ERRORS,
	},
)
async def download_bill_offer_docx(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_docx(
		deal_id,
		current_user,
		deal_service,
		template_filename=BILL_OFFER_DOCX_FILENAME,
		attachment_prefix="bill-offer",
	)


@router.get(
	"/deals/{deal_id}/documents/supply-contract.docx",
	tags=["documents", "docx", "generated"],
	summary="Скачать договор поставки (.docx) по шаблону supply_contract.docx",
	description="Шаблон `supply_contract.docx`, контекст из сделки (см. build_deal_docx_context).",
	responses={
		200: _OPENAPI_DOCX_BINARY,
		**_OPENAPI_GEN_DOCX_ERRORS,
	},
)
async def download_supply_contract_docx(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_docx(
		deal_id,
		current_user,
		deal_service,
		template_filename=SUPPLY_CONTRACT_DOCX_FILENAME,
		attachment_prefix="supply-contract",
	)


async def _serve_deal_pdf(
	deal_id: int,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: DealService,
	*,
	template_filename: str,
	attachment_prefix: str,
) -> Response:
	"""Тот же контент, что .docx, конвертированный в PDF через Gotenberg (LibreOffice)."""
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	deal = await deal_service.get_deal_by_id(deal_id, company.id)
	if not deal:
		raise HTTPException(status_code=404, detail="Deal not found")
	if not (settings.GOTENBERG_URL and str(settings.GOTENBERG_URL).strip()):
		raise HTTPException(
			status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
			detail="PDF conversion is not configured (set GOTENBERG_URL)",
		)
	context = build_deal_docx_context(deal)
	template_path = resolve_docx_template_path(template_filename)
	try:
		docx_bytes = await asyncio.to_thread(render_docx_bytes, template_path, context)
	except FileNotFoundError:
		logger.exception("Missing DOCX template: %s", template_path)
		raise HTTPException(
			status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
			detail=f"DOCX template is not configured on the server: {template_filename}",
		) from None
	except DocxTemplateRenderError as exc:
		logger.exception("DOCX template render failed before PDF: %s (%s)", template_filename, exc)
		raise HTTPException(
			status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
			detail=f"DOCX template render error ({template_filename}): {exc}",
		) from None
	# Gotenberg может идти десятки секунд — не держим DB-соединение (idle timeout).
	session = deal_service.session
	if session.is_active:
		await session.commit()
	await session.close()
	try:
		pdf_bytes = await convert_docx_bytes_to_pdf(
			docx_bytes,
			source_filename=f"{attachment_prefix}.docx",
		)
	except PdfConversionNotConfiguredError:
		raise HTTPException(
			status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
			detail="PDF conversion is not configured (set GOTENBERG_URL)",
		) from None
	except PdfConversionFailedError:
		logger.exception("Gotenberg PDF conversion failed for deal %s template %s", deal_id, template_filename)
		raise HTTPException(
			status_code=status.HTTP_502_BAD_GATEWAY,
			detail="PDF conversion failed",
		) from None
	except ValueError as e:
		raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e)) from e
	filename = f"{attachment_prefix}-deal-{deal.id}.pdf"
	return Response(
		content=pdf_bytes,
		media_type="application/pdf",
		headers={"Content-Disposition": f'attachment; filename="{filename}"'},
	)


@router.get(
	"/deals/{deal_id}/documents/order.pdf",
	tags=["documents", "pdf", "generated"],
	summary="Скачать заказ (.pdf) через Gotenberg",
	description=(
		"Тот же документ, что `order.docx`: рендер docxtpl, затем POST на Gotenberg "
		"`/forms/libreoffice/convert`. Нужен `GOTENBERG_URL` в настройках сервера."
	),
	responses={
		200: _OPENAPI_PDF_BINARY,
		**_OPENAPI_GEN_PDF_ERRORS,
	},
)
async def download_order_pdf(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_pdf(
		deal_id,
		current_user,
		deal_service,
		template_filename=ORDER_DOCX_FILENAME,
		attachment_prefix="order",
	)


@router.get(
	"/deals/{deal_id}/documents/bill.pdf",
	tags=["documents", "pdf", "generated"],
	summary="Скачать счёт (.pdf) через Gotenberg",
	description="PDF из шаблона `bill.docx` через Gotenberg (LibreOffice).",
	responses={
		200: _OPENAPI_PDF_BINARY,
		**_OPENAPI_GEN_PDF_ERRORS,
	},
)
async def download_bill_pdf(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_pdf(
		deal_id,
		current_user,
		deal_service,
		template_filename=BILL_DOCX_FILENAME,
		attachment_prefix="bill",
	)


@router.get(
	"/deals/{deal_id}/documents/bill-contract.pdf",
	tags=["documents", "pdf", "generated"],
	summary="Скачать счёт (договор, .pdf) через Gotenberg",
	description="PDF из шаблона `bill_contract.docx`.",
	responses={
		200: _OPENAPI_PDF_BINARY,
		**_OPENAPI_GEN_PDF_ERRORS,
	},
)
async def download_bill_contract_pdf(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_pdf(
		deal_id,
		current_user,
		deal_service,
		template_filename=BILL_CONTRACT_DOCX_FILENAME,
		attachment_prefix="bill-contract",
	)


@router.get(
	"/deals/{deal_id}/documents/bill-offer.pdf",
	tags=["documents", "pdf", "generated"],
	summary="Скачать счёт (оферта, .pdf) через Gotenberg",
	description="PDF из шаблона `bill_offer.docx`.",
	responses={
		200: _OPENAPI_PDF_BINARY,
		**_OPENAPI_GEN_PDF_ERRORS,
	},
)
async def download_bill_offer_pdf(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_pdf(
		deal_id,
		current_user,
		deal_service,
		template_filename=BILL_OFFER_DOCX_FILENAME,
		attachment_prefix="bill-offer",
	)


@router.get(
	"/deals/{deal_id}/documents/supply-contract.pdf",
	tags=["documents", "pdf", "generated"],
	summary="Скачать договор поставки (.pdf) через Gotenberg",
	description="PDF из шаблона `supply_contract.docx`.",
	responses={
		200: _OPENAPI_PDF_BINARY,
		**_OPENAPI_GEN_PDF_ERRORS,
	},
)
async def download_supply_contract_pdf(
	deal_id: DealGeneratedDownloadId,
	current_user: Annotated[User, Depends(get_current_user)],
	deal_service: deal_service_dep_annotated,
):
	return await _serve_deal_pdf(
		deal_id,
		current_user,
		deal_service,
		template_filename=SUPPLY_CONTRACT_DOCX_FILENAME,
		attachment_prefix="supply-contract",
	)


@router.get(
    "/deals/{deal_id}/documents/{document_id}/download",
    tags=["documents", "download", "files"],
    responses={
        200: {"description": "File content (stream=true) or JSON with url (stream=false)"},
        302: {"description": "Redirect to presigned URL (redirect=true)"},
        404: {"description": "Deal or document not found"},
        503: {"description": "S3 not configured"},
    },
)
async def download_document(
    deal_id: int,
    document_id: int,
    redirect: bool = Query(True, description="If true, redirect to URL"),
    stream: bool = Query(False, description="If true, stream file through backend (no presigned URL)"),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    """Скачать документ: stream=True — через backend, иначе presigned URL."""
    if not settings.S3_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="S3 storage is not configured.",
        )
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    doc = await deal_service.get_document(deal_id, document_id, company.id)
    if not doc or not doc.document_file_path:
        raise HTTPException(status_code=404, detail="Document not found or has no file")

    if stream:
        import asyncio
        from app.core.s3 import get_document_content

        content, content_type = await asyncio.to_thread(
            get_document_content, doc.document_file_path
        )
        filename = doc.document_file_path.split("/")[-1] if "/" in doc.document_file_path else "document"
        return Response(
            content=content,
            media_type=content_type or "application/octet-stream",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )

    from app.core.s3 import get_presigned_download_url

    url = await asyncio.to_thread(get_presigned_download_url, doc.document_file_path)
    if redirect:
        return RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)
    return {"url": url}


@router.delete(
    "/deals/{deal_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["documents", "delete", "files"],
)
async def delete_document(
    deal_id: int,
    document_id: int,
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
    background_tasks: BackgroundTasks = ...,
):
    """Удалить документ (файл в S3 и запись в БД)."""
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    try:
        if not await deal_service.ensure_seller_can_modify_deal(deal_id, company.id):
            raise HTTPException(status_code=404, detail="Deal not found or access denied")
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    doc = await deal_service.get_document(deal_id, document_id, company.id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    s3_key = doc.document_file_path if settings.S3_ENABLED else None
    try:
        deleted = await deal_service.delete_document(deal_id, document_id, company.id)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    if s3_key:
        from app.core.s3 import delete_document as s3_delete_document

        def _s3_delete_quiet(key: str) -> None:
            try:
                s3_delete_document(key)
            except Exception:
                logger.warning("S3 delete failed for key=%s", key, exc_info=True)

        background_tasks.add_task(_s3_delete_quiet, s3_key)


@router.post(
    "/deals/{deal_id}/bill",
    response_model=BillResponse,
    tags=["bill"],
    summary="Создать номер и дату счета",
    responses={
        200: {"description": "Номер и дата счета успешно присвоены заказу"},
        404: {"description": "Заказ не найден или доступ запрещен"},
    },
)
async def create_bill(
    deal_id: int,
    body: DocumentNumberDateRequest | None = Body(default=None),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...
):
    """
    Генерирует и присваивает номер счета и дату заказу.
    Номер: маска 00001, ежегодное обнуление. Дата — из body или текущая.
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    try:
        replace = bool(body and body.replace)
        result = await deal_service.assign_bill(
            deal_id,
            company.id,
            body.date if (body and body.date) else None,
            replace=replace,
        )
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not result:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")
    return BillResponse(bill_number=result[0], bill_date=result[1])


@router.post(
    "/deals/{deal_id}/transport-contract",
    response_model=TransportContractResponse,
    tags=["transport"],
    summary="Присвоить договор перевозки (MVP §8.5)",
)
async def create_transport_contract(
    deal_id: int,
    body: TransportContractAssignRequest | None = Body(default=None),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    try:
        result = await deal_service.assign_transport_contract(
            deal_id,
            company.id,
            body.date if (body and body.date) else None,
            body.number if body else None,
        )
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not result:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")
    return TransportContractResponse(number=result[0], date=result[1])


@router.get(
	"/transport-documents",
	response_model=TransportDocumentListResponse,
	tags=["transport"],
	summary="Список рамочных договоров перевозки/экспедиции по организации (§1.2)",
)
async def list_transport_documents(
	carrier_company_id: int = Query(..., gt=0),
	doc_type: str = Query(
		...,
		description="carriage_contract | expedition_contract",
	),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import TransportDocumentValidationError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.list_for_picker(
			company.id,
			carrier_company_id=carrier_company_id,
			doc_type=doc_type,
		)
	except TransportDocumentValidationError as exc:
		raise HTTPException(status_code=400, detail=exc.message) from exc


@router.get(
	"/transport-documents/next-number",
	response_model=TransportDocumentNextNumberResponse,
	tags=["transport"],
	summary="Следующий номер документа перевозки (§1.2)",
)
async def get_transport_document_next_number(
	doc_type: str = Query(...),
	carrier_company_id: int = Query(..., gt=0),
	parent_id: Optional[int] = Query(None, gt=0),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import TransportDocumentValidationError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.get_next_number(
			company.id,
			doc_type=doc_type,
			carrier_company_id=carrier_company_id,
			parent_id=parent_id,
		)
	except TransportDocumentValidationError as exc:
		raise HTTPException(status_code=400, detail=exc.message) from exc


@router.post(
	"/transport-documents",
	response_model=TransportDocumentResponse,
	tags=["transport"],
	summary="Создать документ перевозки / экспедиции (§1.2)",
)
async def create_transport_document(
	body: TransportDocumentCreate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import (
		TransportDocumentDuplicateError,
		TransportDocumentValidationError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.create(company.id, body)
	except TransportDocumentValidationError as exc:
		raise HTTPException(status_code=400, detail=exc.message) from exc
	except TransportDocumentDuplicateError as exc:
		raise HTTPException(status_code=409, detail=exc.message) from exc


@router.get(
	"/transport-documents/{document_id}",
	response_model=TransportDocumentResponse,
	tags=["transport"],
	summary="Документ перевозки по id (§1.2)",
)
async def get_transport_document(
	document_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import TransportDocumentAccessError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.get(document_id, company.id)
	except TransportDocumentAccessError as exc:
		raise HTTPException(status_code=404, detail=exc.message) from exc


async def _render_transport_document_docx(
	document_id: int,
	current_user: User,
	deal_service: DealService,
	transport_document_service,
) -> tuple[bytes, str, str]:
	"""Доступ как у GET; возвращает (docx_bytes, attachment_stem, doc_type)."""
	from app.api.purchases.services.transport_document import TransportDocumentAccessError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		doc = await transport_document_service.get(document_id, company.id)
	except TransportDocumentAccessError as exc:
		raise HTTPException(status_code=404, detail=exc.message) from exc

	parent_number: Optional[str] = None
	parent_date = None
	if doc.parent_id:
		try:
			parent = await transport_document_service.get(doc.parent_id, company.id)
			parent_number = parent.number
			parent_date = parent.date
		except TransportDocumentAccessError:
			parent_number = None
			parent_date = None

	doc_type = str(doc.doc_type)
	content = await asyncio.to_thread(
		build_transport_document_docx_bytes,
		doc_type=doc_type,
		number=doc.number,
		date=doc.date,
		payload_json=doc.payload_json if isinstance(doc.payload_json, dict) else None,
		parent_number=parent_number,
		parent_date=parent_date,
	)
	stem = f"{doc_type}-{doc.id}"
	return content, stem, doc_type


@router.get(
	"/transport-documents/{document_id}/document.docx",
	tags=["transport", "documents", "docx", "generated"],
	summary="Скачать бланк перевозки (.docx) из payload_json",
	description=(
		"Доступ как у GET /transport-documents/{id}. "
		"DOCX собирается python-docx из payload_json (7 типов бланков)."
	),
	responses={
		200: _OPENAPI_DOCX_BINARY,
		404: {"description": "Компания или документ не найдены / нет доступа"},
	},
)
async def download_transport_document_docx(
	document_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	content, stem, _doc_type = await _render_transport_document_docx(
		document_id,
		current_user,
		deal_service,
		transport_document_service,
	)
	filename = f"{stem}.docx"
	return Response(
		content=content,
		media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
		headers={"Content-Disposition": f'attachment; filename="{filename}"'},
	)


@router.get(
	"/transport-documents/{document_id}/document.pdf",
	tags=["transport", "documents", "pdf", "generated"],
	summary="Скачать бланк перевозки (.pdf) через Gotenberg",
	description=(
		"Тот же DOCX из payload_json, затем Gotenberg `/forms/libreoffice/convert`. "
		"Нужен `GOTENBERG_URL`. Доступ как у GET документа."
	),
	responses={
		200: _OPENAPI_PDF_BINARY,
		404: {"description": "Компания или документ не найдены / нет доступа"},
		413: {"description": "DOCX превышает GOTENBERG_MAX_DOCX_BYTES"},
		502: {"description": "Gotenberg недоступен или ошибка конвертации"},
		503: {"description": "Не задан GOTENBERG_URL — выдача PDF отключена"},
	},
)
async def download_transport_document_pdf(
	document_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	if not (settings.GOTENBERG_URL and str(settings.GOTENBERG_URL).strip()):
		raise HTTPException(
			status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
			detail="PDF conversion is not configured (set GOTENBERG_URL)",
		)
	docx_bytes, stem, _doc_type = await _render_transport_document_docx(
		document_id,
		current_user,
		deal_service,
		transport_document_service,
	)
	# Gotenberg может идти десятки секунд — не держим DB-соединение (idle timeout).
	session = transport_document_service.session
	if session.is_active:
		await session.commit()
	await session.close()
	try:
		pdf_bytes = await convert_docx_bytes_to_pdf(
			docx_bytes,
			source_filename=f"{stem}.docx",
		)
	except PdfConversionNotConfiguredError:
		raise HTTPException(
			status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
			detail="PDF conversion is not configured (set GOTENBERG_URL)",
		) from None
	except PdfConversionFailedError:
		logger.exception(
			"Gotenberg PDF conversion failed for transport_document %s", document_id
		)
		raise HTTPException(
			status_code=status.HTTP_502_BAD_GATEWAY,
			detail="PDF conversion failed",
		) from None
	except ValueError as e:
		raise HTTPException(
			status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e)
		) from e
	filename = f"{stem}.pdf"
	return Response(
		content=pdf_bytes,
		media_type="application/pdf",
		headers={"Content-Disposition": f'attachment; filename="{filename}"'},
	)


@router.patch(
	"/transport-documents/{document_id}",
	response_model=TransportDocumentResponse,
	tags=["transport"],
	summary="Обновить бланк документа перевозки (§2)",
)
async def update_transport_document(
	document_id: int,
	body: TransportDocumentUpdate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import (
		TransportDocumentAccessError,
		TransportDocumentDuplicateError,
		TransportDocumentValidationError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.update(document_id, company.id, body)
	except TransportDocumentAccessError as e:
		raise HTTPException(status_code=404, detail=e.message) from e
	except TransportDocumentValidationError as e:
		raise HTTPException(status_code=400, detail=e.message) from e
	except TransportDocumentDuplicateError as e:
		raise HTTPException(status_code=409, detail=e.message) from e


@router.post(
	"/deals/{deal_id}/transport-documents/bind",
	response_model=TransportDocumentResponse,
	tags=["transport"],
	summary="Привязать документ перевозки к сделке (§1.2)",
)
async def bind_transport_document_to_deal(
	deal_id: int,
	body: TransportDocumentBindRequest,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import TransportDocumentAccessError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.bind_to_deal(company.id, deal_id, body)
	except TransportDocumentAccessError as exc:
		raise HTTPException(status_code=403, detail=exc.message) from exc


@router.get(
	"/deals/{deal_id}/transport-documents",
	response_model=TransportDocumentListResponse,
	tags=["transport"],
	summary="Документы перевозки, привязанные к сделке (§1.2)",
)
async def list_deal_transport_documents(
	deal_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	transport_document_service: transport_document_service_dep_annotated = ...,
):
	from app.api.purchases.services.transport_document import TransportDocumentAccessError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await transport_document_service.list_for_deal(company.id, deal_id)
	except TransportDocumentAccessError as exc:
		raise HTTPException(status_code=404, detail=exc.message) from exc


@router.get(
	"/deals/{deal_id}/fill-addresses",
	tags=["transport"],
	summary="Адреса заполнения стороны сделки (§5.1 п.11 — места приёма покупателя)",
)
async def list_deal_fill_addresses(
	deal_id: int,
	db: async_db_dep,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	party: Literal["buyer", "seller"] = Query("buyer"),
	kind: Literal["loading", "receiving"] = Query("receiving"),
):
	"""Доступно участникам сделки: адреса ЛК покупателя/продавца для строгих бланков."""
	from app.api.company.models.fill_address import FillAddressKind
	from app.api.company.repositories.fill_address_repository import (
		CompanyFillAddressRepository,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	order = await deal_service.repository.get_order_by_id(deal_id, company.id)
	if not order:
		raise HTTPException(status_code=404, detail="Deal not found")
	target_id = order.buyer_company_id if party == "buyer" else order.seller_company_id
	kind_enum = FillAddressKind.RECEIVING if kind == "receiving" else FillAddressKind.LOADING
	repo = CompanyFillAddressRepository(db)
	rows = await repo.list_by_company(target_id, kind=kind_enum)
	return [
		{
			"id": r.id,
			"company_id": r.company_id,
			"kind": r.kind.value if hasattr(r.kind, "value") else str(r.kind),
			"address": r.address,
			"is_default": bool(r.is_default),
		}
		for r in rows
	]


@router.post(
    "/deals/{deal_id}/closing-document",
    response_model=ClosingDocumentResponse,
    tags=["closing"],
    summary="Создать или заменить закрывающий документ",
)
async def create_closing_document(
    deal_id: int,
    body: ClosingDocumentAssignRequest | None = Body(default=None),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...,
):
    from app.api.purchases.closing import ClosingConflict

    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    try:
        payload = body or ClosingDocumentAssignRequest()
        entry = await deal_service.append_closing_document(
            deal_id,
            company.id,
            doc_type=payload.doc_type,
            number=payload.number,
            date=payload.date,
            replace=payload.replace,
            expected_number=payload.expected_number,
        )
    except ClosingConflict as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from exc
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not entry:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")
    return ClosingDocumentResponse(
        type=entry["type"],
        number=entry["number"],
        date=entry["date"],
        name=entry["name"],
    )


@router.post(
    "/deals/{deal_id}/contract",
    response_model=ContractResponse,
    tags=["contract"],
    summary="Создать номер и дату договора",
    responses={
        200: {"description": "Номер и дата договора успешно присвоены заказу"},
        404: {"description": "Заказ не найден или доступ запрещен"},
    },
)
async def create_contract(
    deal_id: int,
    body: DocumentNumberDateRequest | None = Body(default=None),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...
):
    """
    Генерирует и присваивает номер договора и дату заказу.
    Номер: маска 00001, ежегодное обнуление. Дата — из body или текущая.
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")
    try:
        result = await deal_service.assign_contract(deal_id, company.id, body.date if (body and body.date) else None)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not result:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")
    return ContractResponse(contract_number=result[0], contract_date=result[1])


@router.post(
    "/deals/{deal_id}/supply-contract",
    response_model=SupplyContractNumberResponse,
    tags=["supply-contract"],
    summary="Создать номер и дату договора поставки",
    responses={
        200: {"description": "Номер и дата договора поставки успешно присвоены заказу"},
        404: {"description": "Заказ не найден или доступ запрещен"},
    },
)
async def create_supply_contract(
    deal_id: int,
    body: DocumentNumberDateRequest | None = Body(default=None),
    current_user: Annotated[User, Depends(get_current_user)] = ...,
    deal_service: deal_service_dep_annotated = ...
):
    """
    Генерирует и присваивает номер и дату договора поставки заказу.
    Номер: маска 00001, ежегодное обнуление. Дата — из body или текущая.
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    try:
        result = await deal_service.assign_supply_contract(deal_id, company.id, body.date if (body and body.date) else None)
    except OnlySellerCanModifyDealError:
        raise HTTPException(status_code=403, detail="Only seller can modify deal documents")
    if not result:
        raise HTTPException(status_code=404, detail="Deal not found or access denied")

    return SupplyContractNumberResponse(supply_contract_number=result[0], supply_contract_date=result[1])


@router.post(
    "/checkout",
    response_model=CheckoutResponse,
    tags=["checkout", "orders", "create"],
    responses={
        200: {
            "description": "Заказы из корзины созданы",
            "content": {"application/json": {"example": {"deals": [_DEAL_RESPONSE_EXAMPLE]}}},
        },
    },
)
async def create_order_from_checkout(
    checkout_data: CheckoutRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    deal_service: deal_service_dep_annotated,
    background_tasks: BackgroundTasks,
):
    """
    Создание заказов из корзины

    Группирует позиции по продавцам и типу (товары / услуги),
    создаёт отдельный заказ на каждую группу.
    Уведомление продавца в чате — в BackgroundTasks (не блокирует ответ).
    """
    company = await deal_service.get_company_by_user_id(current_user.id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found for this user")

    checkout_dict = {
        "items": [item.dict() for item in checkout_data.items],
        "comments": checkout_data.comments
    }

    try:
        deals, pending_notifies = await deal_service.create_deals_from_checkout(
            checkout_dict,
            company.id,
            buyer_user_id=current_user.id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Checkout failed for company %s", company.id)
        raise HTTPException(status_code=500, detail="Failed to create order from checkout") from e
    if not deals:
        raise HTTPException(status_code=400, detail="Failed to create order from checkout")

    # Коммитим заказы до фона: BackgroundTasks открывают свою сессию.
    if deal_service.session.is_active:
        await deal_service.session.commit()

    if pending_notifies:
        from app.api.purchases.tasks import run_checkout_seller_notify

        for payload in pending_notifies:
            background_tasks.add_task(run_checkout_seller_notify, **payload)

    return CheckoutResponse(deals=deals)


@router.get("/units", response_model=List[dict], tags=["units", "measurement"])
async def get_units_of_measurement(
    deal_service: deal_service_dep_annotated
):
    """
    Получение единиц измерения с кодами ОКЕИ
    
    Возвращает список всех доступных единиц измерения с их кодами по ОКЕИ.
    """
    units = await deal_service.get_units_of_measurement()
    return [
        {
            "id": unit.id,
            "name": unit.name,
            "symbol": unit.symbol,
            "code": unit.code
        }
        for unit in units
    ]


@router.get(
	"/company-contracts",
	response_model=CompanyContractListResponse,
	tags=["company-contract"],
	summary="Список договоров (ЛК «Договоры»)",
)
async def list_company_contracts(
	counterparty_company_id: int | None = Query(
		default=None,
		gt=0,
		description="ID контрагента; без параметра — все договоры компании",
	),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	company_contract_service: company_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	"""Договоры текущей компании — для ЛК «Договоры» и диалога «Создать счет»."""
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	if counterparty_company_id is not None:
		return await company_contract_service.list_by_counterparty(
			company.id, counterparty_company_id
		)
	return await company_contract_service.list_for_company(company.id)


@router.get(
	"/company-contracts/next-number",
	response_model=CompanyContractNextNumberResponse,
	tags=["company-contract"],
	summary="Следующий номер договора (маска 00000)",
)
async def get_company_contract_next_number(
	relation: Literal["as_seller", "as_buyer"] = Query(default="as_seller"),
	counterparty_company_id: int | None = Query(default=None, gt=0),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	company_contract_service: company_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await company_contract_service.get_next_number(
			company.id,
			relation=relation,
			counterparty_company_id=counterparty_company_id,
		)
	except ValueError as exc:
		raise HTTPException(status_code=422, detail=str(exc))


@router.post(
	"/company-contracts",
	response_model=CompanyContractResponse,
	status_code=status.HTTP_201_CREATED,
	tags=["company-contract"],
	summary="Создать договор с контрагентом",
)
async def create_company_contract(
	body: CompanyContractCreate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	company_contract_service: company_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	from app.api.purchases.services.company_contract import (
		CompanyContractDuplicateError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await company_contract_service.create(company.id, body)
	except CompanyContractDuplicateError:
		raise HTTPException(
			status_code=409,
			detail="Contract with this number already exists for this counterparty pair",
		)
	except ValueError as exc:
		raise HTTPException(status_code=422, detail=str(exc))


@router.patch(
	"/company-contracts/{contract_id}",
	response_model=CompanyContractResponse,
	tags=["company-contract"],
	summary="Обновить договор",
)
async def update_company_contract(
	contract_id: int = Path(..., gt=0),
	body: CompanyContractUpdate = ...,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	company_contract_service: company_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	from app.api.purchases.services.company_contract import (
		CompanyContractAccessError,
		CompanyContractDuplicateError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await company_contract_service.update(contract_id, company.id, body)
	except CompanyContractAccessError:
		raise HTTPException(status_code=404, detail="Contract not found or access denied")
	except CompanyContractDuplicateError:
		raise HTTPException(
			status_code=409,
			detail="Contract with this number already exists for this counterparty pair",
		)
	except ValueError as exc:
		raise HTTPException(status_code=422, detail=str(exc))


@router.delete(
	"/company-contracts/{contract_id}",
	status_code=status.HTTP_204_NO_CONTENT,
	tags=["company-contract"],
	summary="Удалить договор",
)
async def delete_company_contract(
	contract_id: int = Path(..., gt=0),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	company_contract_service: company_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	from app.api.purchases.services.company_contract import CompanyContractAccessError

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		await company_contract_service.delete(contract_id, company.id)
	except CompanyContractAccessError:
		raise HTTPException(status_code=404, detail="Contract not found or access denied")
	return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
	"/supply-contracts/exists",
	response_model=SupplyContractExistsResponse,
	tags=["supply-contract"],
	summary="Проверить наличие договора поставки между компаниями",
)
async def supply_contract_exists(
	seller_company_id: int = Query(..., gt=0),
	buyer_company_id: int = Query(..., gt=0),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	if company.id not in (buyer_company_id, seller_company_id):
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this pair")
	return await supply_contract_service.exists_by_pair(buyer_company_id, seller_company_id)


@router.post(
	"/supply-contracts",
	response_model=SupplyContractResponse,
	tags=["supply-contract"],
	summary="Создать договор поставки",
	responses={
		409: {"description": "Договор на пару компаний уже существует"},
		403: {"description": "Компания пользователя не участвует в паре buyer/seller"},
	},
)
async def create_supply_contract_entity(
	body: SupplyContractCreate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	try:
		contract = await supply_contract_service.create_contract(company.id, body)
	except SupplyContractAlreadyExistsError:
		raise HTTPException(status_code=409, detail="Supply contract for this company pair already exists")

	if contract is None:
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this pair")
	return contract


@router.get(
	"/supply-contracts/{contract_id}",
	response_model=SupplyContractResponse,
	tags=["supply-contract"],
	summary="Получить договор поставки",
	responses={
		404: {"description": "Договор не найден"},
		403: {"description": "Нет доступа к договору"},
	},
)
async def get_supply_contract_entity(
	contract_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	contract_exists = await supply_contract_service.get_contract_by_id_only(contract_id)
	if not contract_exists:
		raise HTTPException(status_code=404, detail="Supply contract not found")

	contract = await supply_contract_service.get_contract(contract_id, company.id)
	if not contract:
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this contract")
	return contract


@router.patch(
	"/supply-contracts/{contract_id}",
	response_model=SupplyContractResponse,
	tags=["supply-contract"],
	summary="Обновить договор поставки",
	responses={
		404: {"description": "Договор не найден"},
		403: {"description": "Нет доступа к договору"},
	},
)
async def update_supply_contract_entity(
	contract_id: int,
	body: SupplyContractUpdate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	contract_exists = await supply_contract_service.get_contract_by_id_only(contract_id)
	if not contract_exists:
		raise HTTPException(status_code=404, detail="Supply contract not found")

	contract = await supply_contract_service.update_contract(contract_id, company.id, body)
	if not contract:
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this contract")
	return contract


@router.post(
	"/supply-contracts/{contract_id}/specifications",
	response_model=SpecificationResponse,
	tags=["supply-contract", "specification"],
	summary="Создать спецификацию к договору поставки",
	responses={
		404: {"description": "Договор не найден"},
		403: {"description": "Нет доступа к договору"},
	},
)
async def create_supply_specification(
	contract_id: int,
	body: SpecificationCreate | None = Body(default=None),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	contract_exists = await supply_contract_service.get_contract_by_id_only(contract_id)
	if not contract_exists:
		raise HTTPException(status_code=404, detail="Supply contract not found")

	spec = await supply_contract_service.create_specification(contract_id, company.id)
	if not spec:
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this contract")
	return spec


@router.get(
	"/supply-specifications/{spec_id}",
	response_model=SpecificationResponse,
	tags=["supply-contract", "specification"],
	summary="Получить спецификацию",
	responses={
		404: {"description": "Спецификация не найдена"},
		403: {"description": "Нет доступа к спецификации"},
	},
)
async def get_supply_specification(
	spec_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	spec_exists = await supply_contract_service.get_specification_by_id_only(spec_id)
	if not spec_exists:
		raise HTTPException(status_code=404, detail="Specification not found")

	spec = await supply_contract_service.get_specification(spec_id, company.id)
	if not spec:
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this specification")
	return spec


@router.patch(
	"/supply-specifications/{spec_id}",
	response_model=SpecificationResponse,
	tags=["supply-contract", "specification"],
	summary="Обновить спецификацию",
	responses={
		404: {"description": "Спецификация не найдена"},
		403: {"description": "Нет доступа к спецификации"},
	},
)
async def update_supply_specification(
	spec_id: int,
	body: SpecificationUpdate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	spec_exists = await supply_contract_service.get_specification_by_id_only(spec_id)
	if not spec_exists:
		raise HTTPException(status_code=404, detail="Specification not found")

	spec = await supply_contract_service.update_specification(spec_id, company.id, body)
	if not spec:
		raise HTTPException(status_code=403, detail="Access denied: your company is not buyer or seller of this specification")
	return spec


@router.post(
	"/deals/{deal_id}/supply-contract-entity/bind",
	tags=["supply-contract", "deals"],
	summary="Привязать сделку к сущности договора поставки (dual-write)",
	responses={
		404: {"description": "Сделка или договор не найдены"},
		403: {"description": "Нет доступа"},
	},
)
async def bind_deal_supply_contract_entity(
	deal_id: int,
	body: BindSupplyContractToDealRequest,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	order = await deal_service.get_deal_by_id(deal_id, company.id)
	if not order:
		raise HTTPException(status_code=404, detail="Deal not found or access denied")

	contract = await supply_contract_service.get_contract_by_id_only(body.contract_id)
	if not contract:
		raise HTTPException(status_code=404, detail="Supply contract not found")

	ok = await supply_contract_service.bind_order_to_contract(deal_id, body.contract_id, company.id)
	if not ok:
		raise HTTPException(status_code=403, detail="Access denied")

	return {"bound": True, "deal_id": deal_id, "contract_id": body.contract_id}


@router.post(
	"/deals/{deal_id}/supply-specification/bind",
	tags=["supply-contract", "deals", "specification"],
	summary="Привязать сделку к спецификации (dual-write)",
	responses={
		404: {"description": "Сделка или спецификация не найдены"},
		403: {"description": "Нет доступа"},
	},
)
async def bind_deal_supply_specification(
	deal_id: int,
	body: BindSupplySpecificationToDealRequest,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	supply_contract_service: supply_contract_service_dep_annotated = ...,
	deal_service: deal_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	order = await deal_service.get_deal_by_id(deal_id, company.id)
	if not order:
		raise HTTPException(status_code=404, detail="Deal not found or access denied")

	spec = await supply_contract_service.get_specification_by_id_only(body.spec_id)
	if not spec:
		raise HTTPException(status_code=404, detail="Specification not found")

	ok = await supply_contract_service.bind_order_to_specification(deal_id, body.spec_id, company.id)
	if not ok:
		raise HTTPException(status_code=403, detail="Access denied")

	return {"bound": True, "deal_id": deal_id, "spec_id": body.spec_id}


def _parse_template_type(raw_type: str) -> SupplyContractTemplateType:
	try:
		return SupplyContractTemplateType(raw_type)
	except ValueError as exc:
		raise HTTPException(
			status_code=400,
			detail="type must be supply_contract or specification",
		) from exc


@router.get(
	"/supply-contract-templates",
	response_model=List[SupplyContractTemplateResponse],
	tags=["supply-contract", "templates"],
	summary="Список шаблонов договора поставки компании",
)
async def list_supply_contract_templates(
	type: str = Query(..., description="supply_contract | specification"),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	supply_contract_template_service: supply_contract_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	template_type = _parse_template_type(type)
	return await supply_contract_template_service.list_templates(company.id, template_type)


@router.get(
	"/supply-contract-templates/default",
	response_model=SupplyContractTemplateResponse,
	tags=["supply-contract", "templates"],
	summary="Шаблон по умолчанию",
	responses={404: {"description": "Шаблон по умолчанию не найден"}},
)
async def get_default_supply_contract_template(
	type: str = Query(..., description="supply_contract | specification"),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	supply_contract_template_service: supply_contract_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	template_type = _parse_template_type(type)
	template = await supply_contract_template_service.get_default_template(company.id, template_type)
	if template is None:
		raise HTTPException(status_code=404, detail="Default template not found")
	return template


@router.get(
	"/supply-contract-templates/{template_id}",
	response_model=SupplyContractTemplateResponse,
	tags=["supply-contract", "templates"],
	summary="Получить шаблон по id",
	responses={
		404: {"description": "Шаблон не найден"},
	},
)
async def get_supply_contract_template(
	template_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	supply_contract_template_service: supply_contract_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	template = await supply_contract_template_service.get_template(template_id, company.id)
	if template is None:
		raise HTTPException(status_code=404, detail="Template not found")
	return template


@router.post(
	"/supply-contract-templates",
	response_model=SupplyContractTemplateResponse,
	status_code=status.HTTP_201_CREATED,
	tags=["supply-contract", "templates"],
	summary="Создать шаблон",
	responses={409: {"description": "Шаблон с таким именем уже существует"}},
)
async def create_supply_contract_template(
	body: SupplyContractTemplateCreate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	supply_contract_template_service: supply_contract_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	try:
		return await supply_contract_template_service.create_template(company.id, body)
	except SupplyContractTemplateAlreadyExistsError:
		raise HTTPException(status_code=409, detail="Template with this name already exists")
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch(
	"/supply-contract-templates/{template_id}",
	response_model=SupplyContractTemplateResponse,
	tags=["supply-contract", "templates"],
	summary="Обновить шаблон",
	responses={
		404: {"description": "Шаблон не найден"},
		409: {"description": "Шаблон с таким именем уже существует"},
	},
)
async def update_supply_contract_template(
	template_id: int,
	body: SupplyContractTemplateUpdate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	supply_contract_template_service: supply_contract_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	try:
		template = await supply_contract_template_service.update_template(template_id, company.id, body)
	except SupplyContractTemplateAlreadyExistsError:
		raise HTTPException(status_code=409, detail="Template with this name already exists")
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc

	if template is None:
		raise HTTPException(status_code=404, detail="Template not found")
	return template


@router.delete(
	"/supply-contract-templates/{template_id}",
	status_code=status.HTTP_204_NO_CONTENT,
	tags=["supply-contract", "templates"],
	summary="Удалить шаблон",
	responses={404: {"description": "Шаблон не найден"}},
)
async def delete_supply_contract_template(
	template_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	supply_contract_template_service: supply_contract_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")

	deleted = await supply_contract_template_service.delete_template(template_id, company.id)
	if not deleted:
		raise HTTPException(status_code=404, detail="Template not found")
	return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
	"/contract-condition-templates",
	response_model=List[ContractConditionTemplateResponse],
	tags=["bill", "templates"],
	summary="Список шаблонов условий счёта-договора / оферты",
)
async def list_contract_condition_templates(
	type: Optional[str] = Query(None, description="bill_contract | bill_offer"),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	contract_condition_template_service: contract_condition_template_service_dep_annotated = ...,
):
	from app.api.purchases.services.contract_condition_template import (
		ContractConditionTemplateAlreadyExistsError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await contract_condition_template_service.list_templates(company.id, type)
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
	"/contract-condition-templates/default",
	response_model=ContractConditionTemplateResponse,
	tags=["bill", "templates"],
	summary="Шаблон условий по умолчанию",
)
async def get_default_contract_condition_template(
	type: str = Query(..., description="bill_contract | bill_offer"),
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	contract_condition_template_service: contract_condition_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		template = await contract_condition_template_service.get_default_template(company.id, type)
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc
	if template is None:
		raise HTTPException(status_code=404, detail="Default template not found")
	return template


@router.post(
	"/contract-condition-templates",
	response_model=ContractConditionTemplateResponse,
	tags=["bill", "templates"],
	summary="Создать шаблон условий",
)
async def create_contract_condition_template(
	body: ContractConditionTemplateCreate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	contract_condition_template_service: contract_condition_template_service_dep_annotated = ...,
):
	from app.api.purchases.services.contract_condition_template import (
		ContractConditionTemplateAlreadyExistsError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		return await contract_condition_template_service.create_template(company.id, body)
	except ContractConditionTemplateAlreadyExistsError:
		raise HTTPException(status_code=409, detail="Template with this name already exists")
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch(
	"/contract-condition-templates/{template_id}",
	response_model=ContractConditionTemplateResponse,
	tags=["bill", "templates"],
	summary="Обновить шаблон условий",
)
async def update_contract_condition_template(
	template_id: int,
	body: ContractConditionTemplateUpdate,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	contract_condition_template_service: contract_condition_template_service_dep_annotated = ...,
):
	from app.api.purchases.services.contract_condition_template import (
		ContractConditionTemplateAlreadyExistsError,
	)

	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	try:
		template = await contract_condition_template_service.update_template(
			template_id, company.id, body
		)
	except ContractConditionTemplateAlreadyExistsError:
		raise HTTPException(status_code=409, detail="Template with this name already exists")
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc
	if template is None:
		raise HTTPException(status_code=404, detail="Template not found")
	return template


@router.delete(
	"/contract-condition-templates/{template_id}",
	status_code=status.HTTP_204_NO_CONTENT,
	tags=["bill", "templates"],
	summary="Удалить шаблон условий",
)
async def delete_contract_condition_template(
	template_id: int,
	current_user: Annotated[User, Depends(get_current_user)] = ...,
	deal_service: deal_service_dep_annotated = ...,
	contract_condition_template_service: contract_condition_template_service_dep_annotated = ...,
):
	company = await deal_service.get_company_by_user_id(current_user.id)
	if not company:
		raise HTTPException(status_code=404, detail="Company not found for this user")
	deleted = await contract_condition_template_service.delete_template(template_id, company.id)
	if not deleted:
		raise HTTPException(status_code=404, detail="Template not found")
	return Response(status_code=status.HTTP_204_NO_CONTENT)

