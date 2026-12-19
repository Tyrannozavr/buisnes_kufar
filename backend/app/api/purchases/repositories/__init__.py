from typing import Optional, List, Tuple, Any, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc, extract
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from datetime import date, datetime, timezone
import enum
import json

from app.api.purchases.models import Order, OrderItem, OrderHistory, OrderDocument, UnitOfMeasurement, OrderStatus, OrderType
from app.api.purchases.schemas import DealCreate, DealUpdate
from app.api.purchases.closing import CLOSING_TYPES, ClosingConflict, lock_closing_order, next_number
from app.api.purchases.pricing import PriceIndex, seller_products, set_masses
from app.api.purchases.utils.total_amount_word import format_total_amount_word
from app.api.purchases.deal_bill_defaults import (
	DEFAULT_BILL_DELIVERY_TERMS_DAYS,
	DEFAULT_BILL_PAYMENT_TERMS_DAYS,
	default_contract_terms_text_contract,
	default_contract_terms_text_offer,
)
from app.api.company.models.company import Company
from app_logging.logger import logger


def _utc_now() -> datetime:
	"""Naive UTC timestamp for DateTime columns without timezone=True."""
	return datetime.now(timezone.utc).replace(tzinfo=None)


class DealRepository:
    """Репозиторий для работы с заказами и сделками"""

    @staticmethod
    def _sync_total_amount_word(order: Order) -> None:
        order.total_amount_word = format_total_amount_word(order.total_amount)

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_order(self, order_data: DealCreate, buyer_company_id: int, *, checkout: bool = False) -> Order:
        """Создание нового заказа"""
        logger.debug("Начинаем создание заказа для покупателя %s", buyer_company_id)
        
        try:
            seller_company = await self.get_company_by_id(order_data.seller_company_id)

            # Генерируем номера заказов для покупателя и продавца (ежегодное обнуление)
            logger.debug("Генерируем номер заказа для покупателя %s", buyer_company_id)
            buyer_order_number = await self._generate_order_number(buyer_company_id, "buyer")
            logger.debug("Номер покупателя: %s", buyer_order_number)

            logger.debug("Генерируем номер заказа для продавца %s", order_data.seller_company_id)
            seller_order_number = await self._generate_order_number(order_data.seller_company_id, "seller")
            logger.debug("Номер продавца: %s", seller_order_number)

            # Создаем заказ (version starts at 1 for a new deal id)
            logger.debug("Создаем объект Order")
            seller_production_address = (
                (getattr(seller_company, "production_address", None) or "")
                if seller_company
                else ""
            )
            _ct_contract = default_contract_terms_text_contract(
                payment_terms_contract=DEFAULT_BILL_PAYMENT_TERMS_DAYS,
                delivery_terms_contract=DEFAULT_BILL_DELIVERY_TERMS_DAYS,
            )
            _ct_offer = default_contract_terms_text_offer(
                payment_terms_offer=DEFAULT_BILL_PAYMENT_TERMS_DAYS,
                production_address=seller_production_address,
            )
            order = Order(
                id=await self._generate_deal_id(),
                version=1,
                buyer_order_number=buyer_order_number,
                seller_order_number=seller_order_number,
                buyer_company_id=buyer_company_id,
                seller_company_id=order_data.seller_company_id,
                seller_vat_rate=seller_company.vat_rate if seller_company else None,
                deal_type=OrderType(order_data.deal_type.value),
                status=OrderStatus.ACTIVE,
                comments=order_data.comments,
                payment_terms_contract=DEFAULT_BILL_PAYMENT_TERMS_DAYS,
                delivery_terms_contract=DEFAULT_BILL_DELIVERY_TERMS_DAYS,
                payment_terms_offer=DEFAULT_BILL_PAYMENT_TERMS_DAYS,
                contract_terms_text_contract=_ct_contract,
                contract_terms_text_offer=_ct_offer,
            )
            
            logger.debug("Добавляем заказ в сессию")
            self.session.add(order)
            logger.debug("Выполняем flush для получения ID")
            await self.session.flush()  # Получаем ID заказа
            logger.debug("Получен ID заказа: %s", order.id)
            
            # Добавляем позиции заказа
            logger.debug("Добавляем %s позиций заказа", len(order_data.items))
            total_amount = 0

            products_by_article = await seller_products(self.session, order.seller_company_id, order_data.items)
            created_items = []

            for i, item_data in enumerate(order_data.items, 1):
                position = item_data.position if item_data.position else i

                # Если article указан, получаем данные из БД
                product_id = None
                if item_data.article:
                    product = products_by_article.get(item_data.article)
                    if not product or product.is_hidden:
                        raise ValueError(f"Product with article '{item_data.article}' not found")

                    product_id = product.id
                    # Используем данные из БД
                    product_name = product.name
                    product_slug = product.slug
                    product_description = product.description
                    product_article = product.article
                    logo_url = (product.images[0] if (product.images and len(product.images) > 0) else None)
                    unit_of_measurement = product.unit_of_measurement or "шт"
                    price = None
                    quantity = item_data.quantity
                else:
                    # Ручной ввод - используем данные из запроса
                    if not item_data.product_name:
                        raise ValueError("product_name is required when article is not specified")
                    if not item_data.unit_of_measurement:
                        raise ValueError("unit_of_measurement is required when article is not specified")

                    product_name = item_data.product_name
                    product_slug = item_data.product_slug
                    product_description = item_data.product_description
                    product_article = item_data.product_article
                    logo_url = item_data.logo_url
                    unit_of_measurement = item_data.unit_of_measurement
                    product = products_by_article.get(product_article)
                    product_id = product.id if product else None
                    price = None if checkout else item_data.price
                    quantity = item_data.quantity

                amount = quantity * price if price is not None else None
                total_amount += amount or 0

                logger.debug("Обрабатываем позицию %s: %s (qty=%s, price=%s)", position, product_name, quantity, price)

                order_item = OrderItem(
                    order_row_id=order.row_id,
                    product_id=product_id,
                    product_name=product_name,
                    product_slug=product_slug,
                    product_description=product_description,
                    product_article=product_article,
                    product_type=None,
                    logo_url=logo_url,
                    quantity=quantity,
                    unit_of_measurement=unit_of_measurement,
                    price=price,
                    amount=amount,
                    position=position
                )
                logger.debug("Добавляем позицию в сессию")
                self.session.add(order_item)
                created_items.append(order_item)

            set_masses(order, created_items, products_by_article)
            total_amount = float(total_amount)

            vat_rate = order.seller_vat_rate if order.seller_vat_rate is not None else ((seller_company.vat_rate or 0) if seller_company else 0)
            order.amount_vat_rate = self._calculate_amount_vat_rate(total_amount, vat_rate, order.amount_with_vat_rate)
            order.total_amount_excl_vat = total_amount
            order.total_amount = total_amount + order.amount_vat_rate if order.amount_with_vat_rate else total_amount
            self._sync_total_amount_word(order)
            logger.debug("Общая сумма заказа: %s", total_amount)
            
            # Записываем в историю
            logger.debug("Добавляем запись в историю")
            self._add_order_history(
                order.row_id,
                buyer_company_id,
                "created",
                "Заказ создан покупателем",
                None,
                order_data.dict()
            )
            
            logger.debug("Выполняем commit")
            await self.session.commit()
            logger.debug("Заказ успешно создан с ID %s", order.id)
            
            # Перезагружаем заказ с связанными данными
            logger.debug("Перезагружаем заказ с связанными данными")
            reloaded_order = await self.get_order_by_id(order.id, buyer_company_id)
            return reloaded_order
            
        except Exception as e:
            logger.exception("Ошибка в create_order: %s (тип: %s)", e, type(e).__name__)
            raise

    async def get_order_by_id_only(self, order_id: int) -> Optional[Order]:
        """Получение latest-версии заказа по ID без проверки доступа (для различения 404/403)."""
        query = (
            select(Order)
            .where(Order.id == order_id)
            .order_by(desc(Order.version))
            .limit(1)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_order_by_id_and_version(
        self, order_id: int, version: int, company_id: int
    ) -> Optional[Order]:
        """Получение конкретной версии заказа по deal ID и version с проверкой доступа."""
        query = (
            select(Order)
            .options(
                selectinload(Order.order_items),
                selectinload(Order.order_history),
                selectinload(Order.seller_company),
                selectinload(Order.buyer_company),
            )
            .where(
                and_(
                    Order.id == order_id,
                    Order.version == version,
                    or_(
                        Order.buyer_company_id == company_id,
                        Order.seller_company_id == company_id,
                    ),
                )
            )
            .limit(1)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_order_by_id(self, order_id: int, company_id: int) -> Optional[Order]:
        """Получение latest-версии заказа по ID с проверкой доступа (компания — покупатель или продавец)."""
        query = (
            select(Order)
            .options(
                selectinload(Order.order_items),
                selectinload(Order.order_history),
                selectinload(Order.seller_company),
                selectinload(Order.buyer_company),
            )
            .where(
                and_(
                    Order.id == order_id,
                    or_(
                        Order.buyer_company_id == company_id,
                        Order.seller_company_id == company_id,
                    ),
                )
            )
            .order_by(desc(Order.version))
            .limit(1)
        )
        result = await self.session.execute(query)
        order = result.scalar_one_or_none()
        return order

    async def get_order_transport_context(
        self, order_id: int, company_id: int
    ) -> Optional[Order]:
        """Лёгкая latest-версия заказа для bind/list документов перевозки (без items/history/companies)."""
        from sqlalchemy.orm import load_only

        query = (
            select(Order)
            .options(
                load_only(
                    Order.row_id,
                    Order.id,
                    Order.version,
                    Order.seller_company_id,
                    Order.buyer_company_id,
                    Order.transport_contract,
                )
            )
            .where(
                and_(
                    Order.id == order_id,
                    or_(
                        Order.buyer_company_id == company_id,
                        Order.seller_company_id == company_id,
                    ),
                )
            )
            .order_by(desc(Order.version))
            .limit(1)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_orders_by_ids(self, order_ids: List[int], company_id: int) -> List[Order]:
        """Latest-версии заказов по списку ID — один запрос вместо N."""
        if not order_ids:
            return []

        unique_ids = list(dict.fromkeys(order_ids))
        latest_subquery = (
            select(Order.id.label("deal_id"), func.max(Order.version).label("max_version"))
            .where(
                Order.id.in_(unique_ids),
                or_(
                    Order.buyer_company_id == company_id,
                    Order.seller_company_id == company_id,
                ),
            )
            .group_by(Order.id)
            .subquery()
        )

        query = (
            select(Order)
            .join(
                latest_subquery,
                and_(
                    Order.id == latest_subquery.c.deal_id,
                    Order.version == latest_subquery.c.max_version,
                ),
            )
            .options(
                selectinload(Order.order_items),
                selectinload(Order.order_history),
                selectinload(Order.seller_company),
                selectinload(Order.buyer_company),
            )
        )
        result = await self.session.execute(query)
        orders = list(result.scalars().all())
        order_by_id = {order.id: order for order in orders}
        return [order_by_id[oid] for oid in unique_ids if oid in order_by_id]

    async def get_buyer_orders(self, company_id: int, skip: int = 0, limit: int = 100) -> Tuple[List[Order], int]:
        """Получение latest-версий заказов покупателя."""
        # Общее количество (distinct deals)
        count_query = select(func.count(func.distinct(Order.id))).where(Order.buyer_company_id == company_id)
        count_result = await self.session.execute(count_query)
        total = count_result.scalar()

        latest_subquery = (
            select(Order.id.label("deal_id"), func.max(Order.version).label("max_version"))
            .where(Order.buyer_company_id == company_id)
            .group_by(Order.id)
            .subquery()
        )

        query = (
            select(Order)
            .join(
                latest_subquery,
                and_(
                    Order.id == latest_subquery.c.deal_id,
                    Order.version == latest_subquery.c.max_version,
                ),
            )
            .options(
                selectinload(Order.order_items),
                selectinload(Order.seller_company),
                selectinload(Order.buyer_company),
            )
            .order_by(desc(Order.updated_at))
            .offset(skip)
            .limit(limit)
        )

        result = await self.session.execute(query)
        orders = result.scalars().all()

        return list(orders), total

    async def get_seller_orders(self, company_id: int, skip: int = 0, limit: int = 100) -> Tuple[List[Order], int]:
        """Получение latest-версий заказов продавца."""
        # Общее количество (distinct deals)
        count_query = select(func.count(func.distinct(Order.id))).where(Order.seller_company_id == company_id)
        count_result = await self.session.execute(count_query)
        total = count_result.scalar()

        latest_subquery = (
            select(Order.id.label("deal_id"), func.max(Order.version).label("max_version"))
            .where(Order.seller_company_id == company_id)
            .group_by(Order.id)
            .subquery()
        )

        query = (
            select(Order)
            .join(
                latest_subquery,
                and_(
                    Order.id == latest_subquery.c.deal_id,
                    Order.version == latest_subquery.c.max_version,
                ),
            )
            .options(
                selectinload(Order.order_items),
                selectinload(Order.seller_company),
                selectinload(Order.buyer_company),
            )
            .order_by(desc(Order.updated_at))
            .offset(skip)
            .limit(limit)
        )

        result = await self.session.execute(query)
        orders = result.scalars().all()

        return list(orders), total

    async def delete_order(self, order_id: int, company_id: int) -> bool:
        """Удаление всех версий заказа."""
        latest_order = await self.get_order_by_id(order_id, company_id)
        if not latest_order:
            return False

        query = (
            select(Order)
            .where(
                and_(
                    Order.id == order_id,
                    or_(
                        Order.buyer_company_id == company_id,
                        Order.seller_company_id == company_id,
                    ),
                )
            )
            .order_by(desc(Order.version))
        )
        result = await self.session.execute(query)
        orders = list(result.scalars().all())
        for order in orders:
            await self.session.delete(order)
        await self.session.commit()
        return True

    async def delete_last_order_version(self, order_id: int, company_id: int) -> Optional[int]:
        """Удаление только последней версии заказа. Возвращает удаленную version."""
        await lock_closing_order(self.session, order_id)
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        await self.session.refresh(order, ["closing_documents", "proposed_by_company_id",
                                           "buyer_accepted_at", "seller_accepted_at"], with_for_update=True)
        if not await self._ensure_counterparty_can_review(order, company_id):
            return None
        # Отказ от правок заказа не должен откатить независимый редактор документов.
        previous = await self.session.scalar(
            select(Order).where(Order.id == order_id, Order.version < order.version)
            .order_by(Order.version.desc()).limit(1).with_for_update()
        )
        if previous is not None:
            previous.closing_documents = order.closing_documents
        deleted_version = order.version
        await self.session.delete(order)
        await self.session.commit()
        return deleted_version

    async def infer_proposed_by_company_id(self, order: Order) -> Optional[int]:
        """Определяет инициатора версии по явному полю или записи в истории."""
        if order.proposed_by_company_id is not None:
            return order.proposed_by_company_id
        query = (
            select(OrderHistory.changed_by_company_id)
            .where(
                and_(
                    OrderHistory.order_row_id == order.row_id,
                    OrderHistory.change_type == "version_created",
                )
            )
            .order_by(desc(OrderHistory.created_at))
            .limit(1)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _is_pending_change_review(self, order: Order, proposed_by: Optional[int]) -> bool:
        if order.version <= 1 or proposed_by is None or order.rejected_by_company_id is not None:
            return False
        if order.proposed_by_company_id is not None:
            return True
        return order.buyer_accepted_at is None and order.seller_accepted_at is None

    async def _ensure_counterparty_can_review(self, order: Order, company_id: int) -> bool:
        """Только контрагент инициатора может отклонить (удалить) pending-версию."""
        proposed_by = await self.infer_proposed_by_company_id(order)
        if not await self._is_pending_change_review(order, proposed_by):
            return False
        return proposed_by != company_id

    async def accept_order_changes(self, order_id: int, company_id: int) -> Optional[Order]:
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        if not await self._ensure_counterparty_can_review(order, company_id):
            return None
        now = _utc_now()
        if company_id == order.buyer_company_id:
            order.buyer_accepted_at = now
        elif company_id == order.seller_company_id:
            order.seller_accepted_at = now
        order.proposed_by_company_id = None
        await self.session.commit()
        return await self.get_order_by_id(order_id, company_id)

    async def get_change_review_state(self, order_id: int, company_id: int) -> Optional[dict]:
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        proposed_by = await self.infer_proposed_by_company_id(order)
        has_pending = await self._is_pending_change_review(order, proposed_by)
        is_proposer = proposed_by == company_id if proposed_by else False
        can_respond = has_pending and not is_proposer
        diff = None
        if has_pending and order.version > 1:
            baseline = await self.get_order_by_id_and_version(
                order_id, order.version - 1, company_id
            )
            if baseline:
                diff = self._compute_order_diff(baseline, order)
        return {
            "has_pending_changes": has_pending,
            "can_respond": can_respond,
            "is_proposer": is_proposer,
            "proposed_by_company_id": proposed_by,
            "version": order.version,
            "diff": diff,
        }

    @staticmethod
    def _item_match_key(item: OrderItem) -> str:
        article = (item.product_article or "").strip()
        if article:
            return f"a:{article}"
        return f"n:{(item.product_name or '').strip().lower()}"

    def _compute_order_diff(self, baseline: Order, proposed: Order) -> dict:
        baseline_map = {self._item_match_key(i): i for i in baseline.order_items}
        proposed_map = {self._item_match_key(i): i for i in proposed.order_items}
        items: List[dict] = []

        def _line_payload(item: OrderItem, status: str, changed_fields: List[str]) -> dict:
            return {
                "status": status,
                "match_key": self._item_match_key(item),
                "product_name": item.product_name,
                "product_article": item.product_article,
                "quantity": item.quantity,
                "unit_of_measurement": item.unit_of_measurement,
                "price": item.price,
                "amount": item.amount,
                "changed_fields": changed_fields,
            }

        field_getters = (
            ("quantity", lambda i: i.quantity),
            ("price", lambda i: i.price),
            ("name", lambda i: i.product_name),
            ("article", lambda i: (i.product_article or "").strip()),
            ("units", lambda i: i.unit_of_measurement),
        )

        for key, prop_item in proposed_map.items():
            if key not in baseline_map:
                items.append(_line_payload(prop_item, "added", []))
                continue
            base_item = baseline_map[key]
            changed_fields = [
                name for name, getter in field_getters if getter(base_item) != getter(prop_item)
            ]
            if changed_fields:
                items.append(_line_payload(prop_item, "modified", changed_fields))

        for key, base_item in baseline_map.items():
            if key not in proposed_map:
                items.append(_line_payload(base_item, "removed", []))

        def _as_date(value: Optional[datetime]) -> Optional[date]:
            if value is None:
                return None
            return value.date() if isinstance(value, datetime) else value

        base_bill_date = _as_date(baseline.bill_date)
        prop_bill_date = _as_date(proposed.bill_date)

        return {
            "baseline_version": baseline.version,
            "proposed_version": proposed.version,
            "comments_changed": (baseline.comments or "") != (proposed.comments or ""),
            "total_amount_changed": baseline.total_amount != proposed.total_amount,
            "bill_document_type_before": getattr(baseline, "bill_document_type", None) or "bill",
            "bill_document_type_after": getattr(proposed, "bill_document_type", None) or "bill",
            "bill_document_type_changed": (
                (getattr(baseline, "bill_document_type", None) or "bill")
                != (getattr(proposed, "bill_document_type", None) or "bill")
            ),
            "bill_date_before": baseline.bill_date.isoformat() if baseline.bill_date else None,
            "bill_date_after": proposed.bill_date.isoformat() if proposed.bill_date else None,
            "bill_date_changed": base_bill_date != prop_bill_date,
            "items": items,
        }

    async def create_new_order_version(self, order_id: int, company_id: int) -> Optional[Order]:
        """Создание новой версии заказа по latest snapshot."""
        await lock_closing_order(self.session, order_id)
        latest_order = await self.get_order_by_id(order_id, company_id)
        if not latest_order:
            return None
        await self.session.refresh(latest_order, ["closing_documents"], with_for_update=True)

        new_version = latest_order.version + 1
        new_order = Order(
            id=latest_order.id,
            version=new_version,
            buyer_order_number=latest_order.buyer_order_number,
            seller_order_number=latest_order.seller_order_number,
            deal_type=latest_order.deal_type,
            status=latest_order.status,
            buyer_company_id=latest_order.buyer_company_id,
            seller_company_id=latest_order.seller_company_id,
            seller_vat_rate=latest_order.seller_vat_rate,
            contract_number=latest_order.contract_number,
            contract_date=self._normalize_datetime(latest_order.contract_date),
            bill_number=latest_order.bill_number,
            bill_date=self._normalize_datetime(latest_order.bill_date),
            bill_officials=latest_order.bill_officials,
            bill_reason=latest_order.bill_reason,
            payment_terms=getattr(latest_order, "payment_terms", None),
            payment_terms_contract=latest_order.payment_terms_contract,
            delivery_terms_contract=getattr(latest_order, "delivery_terms_contract", None),
            additional_info=latest_order.additional_info,
            contract_terms_contract=getattr(latest_order, "contract_terms_contract", "standard-delivery-supplier"),
            contract_terms_text_contract=getattr(latest_order, "contract_terms_text_contract", "") or "",
            payment_terms_offer=getattr(latest_order, "payment_terms_offer", None),
            contract_terms_offer=getattr(latest_order, "contract_terms_offer", "standard-delivery-supplier"),
            contract_terms_text_offer=getattr(latest_order, "contract_terms_text_offer", "") or "",
            additional_info_offer=getattr(latest_order, "additional_info_offer", None),
            supply_contracts_number=latest_order.supply_contracts_number,
            supply_contracts_date=self._normalize_datetime(latest_order.supply_contracts_date),
            supply_contract_id=latest_order.supply_contract_id,
            supply_spec_id=latest_order.supply_spec_id,
            supply_contract_template_id=latest_order.supply_contract_template_id,
            supply_specification_template_id=latest_order.supply_specification_template_id,
            closing_documents=latest_order.closing_documents,
            others_documents=latest_order.others_documents,
            comments=latest_order.comments,
            price_list_snapshot=latest_order.price_list_snapshot,
            net_mass=latest_order.net_mass,
            gross_mass=latest_order.gross_mass,
            total_amount=latest_order.total_amount,
            total_amount_word=format_total_amount_word(latest_order.total_amount),
            total_amount_excl_vat=getattr(latest_order, "total_amount_excl_vat", 0.0),
            amount_vat_rate=latest_order.amount_vat_rate,
            amount_with_vat_rate=getattr(latest_order, "amount_with_vat_rate", True),
            proposed_by_company_id=company_id,
            buyer_accepted_at=None,
            seller_accepted_at=None,
            rejected_by_company_id=None,
        )

        self.session.add(new_order)
        await self.session.flush()

        for item in latest_order.order_items:
            cloned_item = OrderItem(
                order_row_id=new_order.row_id,
                product_id=item.product_id,
                product_name=item.product_name,
                product_slug=item.product_slug,
                product_description=item.product_description,
                product_article=item.product_article,
                product_type=item.product_type,
                logo_url=item.logo_url,
                quantity=item.quantity,
                unit_of_measurement=item.unit_of_measurement,
                price=item.price,
                amount=item.amount,
                position=item.position,
            )
            self.session.add(cloned_item)

        self._add_order_history(
            new_order.row_id,
            company_id,
            "version_created",
            f"Создана новая версия сделки: v{new_version}",
            {"source_version": latest_order.version},
            {"version": new_version},
        )

        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            # Параллельное создание той же версии (uq_orders_id_version).
            raise ValueError("Concurrent deal version create, please retry")
        return await self.get_order_by_id_and_version(order_id, new_version, company_id)

    async def update_order(
        self, order_id: int, order_data: DealUpdate, company_id: int, *, apply_date_fields: bool = False
    ) -> Optional[Order]:
        """Обновление заказа"""
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        
        # Сохраняем старые данные для истории
        old_data = {
            "status": order.status,
            "comments": order.comments,
            "contract_number": order.contract_number,
            "bill_number": order.bill_number,
            "bill_date": order.bill_date,
            "bill_reason": order.bill_reason,
            "payment_terms": getattr(order, "payment_terms", None),
            "payment_terms_contract": order.payment_terms_contract,
            "delivery_terms_contract": getattr(order, "delivery_terms_contract", None),
            "additional_info": order.additional_info,
            "contract_terms_contract": getattr(order, "contract_terms_contract", "standard-delivery-supplier"),
            "contract_terms_text_contract": getattr(order, "contract_terms_text_contract", "") or "",
            "payment_terms_offer": getattr(order, "payment_terms_offer", None),
            "contract_terms_offer": getattr(order, "contract_terms_offer", "standard-delivery-supplier"),
            "contract_terms_text_offer": getattr(order, "contract_terms_text_offer", "") or "",
            "additional_info_offer": getattr(order, "additional_info_offer", None),
            "seller_vat_rate": order.seller_vat_rate,
            "amount_vat_rate": order.amount_vat_rate,
            "supply_contracts_number": order.supply_contracts_number,
            "supply_contracts_date": order.supply_contracts_date,
            "amount_with_vat_rate": getattr(order, "amount_with_vat_rate", True),
        }

        old_total_amount = order.total_amount
        old_flag = old_data.get("amount_with_vat_rate", True)
        old_amount_vat_rate = (old_data.get("amount_vat_rate") or 0)

        if order_data.status is not None:
            order.status = order_data.status
        if order_data.comments is not None:
            order.comments = order_data.comments
        if order_data.contract:
            first_contract = order_data.contract[0]
            if first_contract.number is not None:
                order.contract_number = first_contract.number
            if first_contract.date is not None:
                order.contract_date = first_contract.date

        if apply_date_fields and order_data.contract_date is not None:
            order.contract_date = order_data.contract_date

        if apply_date_fields and order_data.bill_date is not None:
            order.bill_date = order_data.bill_date

        if order_data.bill is not None and order_data.bill.number is not None:
            order.bill_number = order_data.bill.number
        elif apply_date_fields and not order.bill_number:
            order.bill_number = order.seller_order_number

        if order_data.bill is not None and order_data.bill.officials is not None:
            from app.api.purchases.supply_contract_sync import officials_to_json

            order.bill_officials = officials_to_json(order_data.bill.officials)
            for item in order.bill_officials:
                item.setdefault("company_id", order.seller_company_id)
        if order_data.bill is not None and order_data.bill.reason is not None:
            order.bill_reason = order_data.bill.reason
        if order_data.bill is not None and order_data.bill.document_type is not None:
            allowed = {"bill", "bill-contract", "bill-offer"}
            if order_data.bill.document_type in allowed:
                order.bill_document_type = order_data.bill.document_type
        if order_data.bill is not None and order_data.bill.payment_terms is not None:
            order.payment_terms = order_data.bill.payment_terms
        if order_data.bill is not None and order_data.bill.payment_terms_contract is not None:
            order.payment_terms_contract = order_data.bill.payment_terms_contract
        if order_data.bill is not None and order_data.bill.delivery_terms_contract is not None:
            order.delivery_terms_contract = order_data.bill.delivery_terms_contract
        if order_data.bill is not None and order_data.bill.additional_info is not None:
            order.additional_info = order_data.bill.additional_info
        if order_data.bill is not None and order_data.bill.contract_terms_contract is not None:
            order.contract_terms_contract = order_data.bill.contract_terms_contract.value
        if order_data.bill is not None and order_data.bill.contract_terms_text_contract is not None:
            order.contract_terms_text_contract = order_data.bill.contract_terms_text_contract
        if order_data.bill is not None and order_data.bill.payment_terms_offer is not None:
            order.payment_terms_offer = order_data.bill.payment_terms_offer
        if order_data.bill is not None and order_data.bill.contract_terms_offer is not None:
            order.contract_terms_offer = order_data.bill.contract_terms_offer.value
        if order_data.bill is not None and order_data.bill.contract_terms_text_offer is not None:
            order.contract_terms_text_offer = order_data.bill.contract_terms_text_offer
        if order_data.bill is not None and order_data.bill.additional_info_offer is not None:
            order.additional_info_offer = order_data.bill.additional_info_offer
        if order_data.bill is not None and order_data.bill.supplier_details_check is not None:
            order.bill_supplier_details_check = order_data.bill.supplier_details_check
        if order_data.bill is not None and order_data.bill.buyer_details_check is not None:
            order.bill_buyer_details_check = order_data.bill.buyer_details_check

        if order_data.supply_contract is not None:
            if order_data.supply_contract.number is not None:
                order.supply_contracts_number = order_data.supply_contract.number

            from app.api.purchases.supply_contract_sync import dual_write_supply_contract_from_order_update

            supply_date = order.supply_contracts_date
            if apply_date_fields and order_data.supply_contract_date is not None:
                order.supply_contracts_date = order_data.supply_contract_date
                supply_date = order.supply_contracts_date

            await dual_write_supply_contract_from_order_update(
                self.session,
                order,
                order_data.supply_contract,
                supply_date=supply_date,
            )
        elif apply_date_fields and order_data.supply_contract_date is not None:
            order.supply_contracts_date = order_data.supply_contract_date

        # Closing documents are owned by dedicated endpoints, never by a stale deal snapshot.
        if order_data.others_documents is not None:
            order.others_documents = order_data.others_documents

        if order_data.seller_company is not None and order_data.seller_company.vat_rate is not None:
            order.seller_vat_rate = order_data.seller_company.vat_rate

        if order_data.amount_vat_rate is not None:
            order.amount_vat_rate = order_data.amount_vat_rate

        if order_data.amount_with_vat_rate is not None:
            order.amount_with_vat_rate = order_data.amount_with_vat_rate

        if order_data.items is None and (
            order_data.amount_vat_rate is not None
            or order_data.total_amount is not None
            or order_data.amount_with_vat_rate is not None
            or (order_data.seller_company is not None and order_data.seller_company.vat_rate is not None)
        ):
            seller_company = await self.get_company_by_id(order.seller_company_id)
            new_vat_rate = order.seller_vat_rate if order.seller_vat_rate is not None else ((seller_company.vat_rate or 0) if seller_company else 0)
            base_total = old_total_amount - old_amount_vat_rate if old_flag else old_total_amount
            if order_data.total_amount is not None:
                base_total = order_data.total_amount - order.amount_vat_rate if order.amount_with_vat_rate else order_data.total_amount
            if order_data.amount_vat_rate is None:
                order.amount_vat_rate = self._calculate_amount_vat_rate(base_total, new_vat_rate, order.amount_with_vat_rate)
            elif not order.amount_with_vat_rate:
                order.amount_vat_rate = 0
            order.total_amount_excl_vat = float(base_total)
            order.total_amount = (
                float(base_total) + float(order.amount_vat_rate)
                if order.amount_with_vat_rate
                else float(base_total)
            )
            self._sync_total_amount_word(order)

        # Обновляем позиции если нужно
        if order_data.items is not None:
            products_by_article = await seller_products(self.session, order.seller_company_id, order_data.items)
            prices = PriceIndex(order.price_list_snapshot)
            previous = {i.product_article: i for i in order.order_items if i.product_article}

            # Заменяем позиции: очищаем связь (delete-orphan удалит строки в БД), затем добавляем только новые
            order.order_items.clear()
            await self.session.flush()

            total_amount = 0
            for i, item_data in enumerate(order_data.items, 1):
                # Если article указан, получаем данные из БД
                product_id = None
                if item_data.article:
                    product = products_by_article.get(item_data.article)
                    if not product:
                        raise ValueError(f"Product with article '{item_data.article}' not found")

                    product_id = product.id
                    # Используем данные из БД
                    product_name = product.name
                    product_slug = product.slug
                    product_description = product.description
                    product_article = product.article
                    logo_url = (product.images[0] if (product.images and len(product.images) > 0) else None)
                    unit_of_measurement = product.unit_of_measurement or "шт"
                    price = item_data.price
                    if price is None and product_article in previous:
                        price = previous[product_article].price
                else:
                    # Ручной ввод - используем данные из запроса (price может быть 0 при обновлении)
                    if not item_data.product_name:
                        raise ValueError("product_name is required when article is not specified")
                    if not item_data.unit_of_measurement:
                        raise ValueError("unit_of_measurement is required when article is not specified")

                    product_name = item_data.product_name
                    product_slug = item_data.product_slug or None
                    product_description = item_data.product_description or None
                    product_article = item_data.product_article or None
                    logo_url = item_data.logo_url or None
                    unit_of_measurement = item_data.unit_of_measurement or "шт"
                    product = products_by_article.get(product_article)
                    product_id = product.id if product else None
                    if product_article in previous and previous[product_article].product_id:
                        product_id = previous[product_article].product_id
                    price = item_data.price

                row = prices.match(product_id, product_article, product_name)
                if row:
                    price = row["price"]
                amount = item_data.quantity * price if price is not None else None
                total_amount += amount or 0

                order_item = OrderItem(
                    order_row_id=order.row_id,
                    product_id=product_id,
                    product_name=product_name,
                    product_slug=product_slug,
                    product_description=product_description,
                    product_article=product_article,
                    product_type=None,
                    logo_url=logo_url,
                    quantity=item_data.quantity,
                    unit_of_measurement=unit_of_measurement,
                    price=price,
                    amount=amount,
                    position=i
                )
                order.order_items.append(order_item)

            set_masses(order, order.order_items, products_by_article)
            total_amount = float(total_amount)

            seller_company = await self.get_company_by_id(order.seller_company_id)
            vat_rate = order.seller_vat_rate if order.seller_vat_rate is not None else ((seller_company.vat_rate or 0) if seller_company else 0)
            if order.price_list_snapshot or order_data.amount_vat_rate is None:
                order.amount_vat_rate = self._calculate_amount_vat_rate(total_amount, vat_rate, order.amount_with_vat_rate)
            elif not order.amount_with_vat_rate:
                order.amount_vat_rate = 0
            order.total_amount_excl_vat = total_amount
            order.total_amount = total_amount + order.amount_vat_rate if order.amount_with_vat_rate else total_amount
            self._sync_total_amount_word(order)

        order.updated_at = _utc_now()
        
        # Записываем в историю
        new_data = {
            "status": order.status,
            "comments": order.comments,
            "contract_number": order.contract_number,
            "bill_number": order.bill_number,
            "bill_date": order.bill_date,
            "bill_reason": order.bill_reason,
            "payment_terms": getattr(order, "payment_terms", None),
            "payment_terms_contract": order.payment_terms_contract,
            "delivery_terms_contract": getattr(order, "delivery_terms_contract", None),
            "additional_info": order.additional_info,
            "contract_terms_contract": getattr(order, "contract_terms_contract", "standard-delivery-supplier"),
            "contract_terms_text_contract": getattr(order, "contract_terms_text_contract", "") or "",
            "payment_terms_offer": getattr(order, "payment_terms_offer", None),
            "contract_terms_offer": getattr(order, "contract_terms_offer", "standard-delivery-supplier"),
            "contract_terms_text_offer": getattr(order, "contract_terms_text_offer", "") or "",
            "additional_info_offer": getattr(order, "additional_info_offer", None),
            "seller_vat_rate": order.seller_vat_rate,
            "amount_vat_rate": order.amount_vat_rate,
            "supply_contracts_number": order.supply_contracts_number,
            "supply_contracts_date": order.supply_contracts_date,
            "amount_with_vat_rate": getattr(order, "amount_with_vat_rate", True),
        }
        
        self._add_order_history(
            order.row_id,
            company_id,
            "updated",
            "Заказ обновлен",
            old_data,
            new_data
        )
        
        await self.session.commit()
        # Перезагружаем заказ с позициями для ответа (order.order_items иначе может быть пуст/устаревший)
        reloaded = await self.get_order_by_id(order_id, company_id)
        return reloaded if reloaded else order

    async def add_document(self, order_id: int, document_data: dict, file_path: str, company_id: int) -> Optional[OrderDocument]:
        """Добавление документа к заказу"""
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        
        original_filename = (document_data.get("original_filename") or "").strip() or None
        description = (document_data.get("description") or "").strip() or None
        content: dict = {}
        if original_filename:
            content["original_filename"] = original_filename
        if description:
            content["description"] = description

        document = OrderDocument(
            order_row_id=order.row_id,
            document_type=document_data.get("document_type"),
            document_number=(document_data.get("document_number") or "").strip() or "-",
            document_date=document_data.get("document_date") or _utc_now(),
            document_file_path=file_path,
            document_content=content or None,
        )
        
        self.session.add(document)
        await self.session.commit()

        # Записываем в историю
        self._add_order_history(
            order.row_id,
            company_id,
            "document_added",
            f"Добавлен документ: {document_data.get('document_type', 'Неизвестный тип')}",
            None,
            document_data
        )
        await self.session.commit()

        return document

    async def get_document_by_id(
        self, deal_id: int, document_id: int, company_id: int
    ) -> Optional[OrderDocument]:
        """Получение документа по ID с проверкой доступа к сделке (любая версия заказа)."""
        if not await self.get_order_by_id(deal_id, company_id):
            return None
        query = (
            select(OrderDocument)
            .join(Order, OrderDocument.order_row_id == Order.row_id)
            .options(selectinload(OrderDocument.order))
            .where(
                and_(
                    OrderDocument.id == document_id,
                    Order.id == deal_id,
                    or_(
                        Order.buyer_company_id == company_id,
                        Order.seller_company_id == company_id,
                    ),
                )
            )
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_documents_by_deal_id(
        self, deal_id: int, company_id: int
    ) -> List[OrderDocument]:
        """Получение списка документов сделки (все версии заказа)."""
        if not await self.get_order_by_id(deal_id, company_id):
            return []

        query = (
            select(OrderDocument)
            .join(Order, OrderDocument.order_row_id == Order.row_id)
            .options(selectinload(OrderDocument.order))
            .where(
                and_(
                    Order.id == deal_id,
                    or_(
                        Order.buyer_company_id == company_id,
                        Order.seller_company_id == company_id,
                    ),
                )
            )
            .order_by(desc(OrderDocument.created_at))
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def delete_document(
        self, deal_id: int, document_id: int, company_id: int
    ) -> bool:
        """Удаление документа (после удаления файла из S3 вызывающий код должен удалить запись)."""
        doc = await self.get_document_by_id(deal_id, document_id, company_id)
        if not doc:
            return False
        await self.session.delete(doc)
        await self.session.commit()
        return True

    async def get_company_by_user_id(self, user_id: int) -> Optional[Company]:
        """Получение компании по ID пользователя"""
        from app.api.authentication.models.user import User
        # Сначала получаем пользователя, затем его компанию
        user_query = select(User).where(User.id == user_id)
        user_result = await self.session.execute(user_query)
        user = user_result.scalar_one_or_none()
        
        if not user or not user.company_id:
            return None
        
        # Получаем компанию по company_id из пользователя
        company_query = select(Company).where(Company.id == user.company_id)
        company_result = await self.session.execute(company_query)
        return company_result.scalar_one_or_none()

    async def get_company_by_id(self, company_id: int) -> Optional[Company]:
        """Получение компании по ID"""
        query = select(Company).where(Company.id == company_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_company_with_officials(self, company_id: int) -> Optional[Company]:
        """Получение компании по ID с загрузкой должностных лиц"""
        query = select(Company).options(selectinload(Company.officials)).where(Company.id == company_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_company_owner_name(self, company_id: int) -> Optional[str]:
        """Получение имени владельца компании"""
        from app.api.authentication.models.user import User
        from app.api.authentication.models.roles_positions import UserRole
        
        # Сначала ищем пользователя с ролью OWNER
        owner_query = select(User).where(
            and_(
                User.company_id == company_id,
                User.role == UserRole.OWNER
            )
        ).order_by(User.id.asc()).limit(1)
        
        owner_result = await self.session.execute(owner_query)
        owner = owner_result.scalar_one_or_none()
        
        if owner:
            # Формируем полное имя из first_name, last_name, patronymic
            name_parts = []
            if owner.first_name:
                name_parts.append(owner.first_name)
            if owner.last_name:
                name_parts.append(owner.last_name)
            if owner.patronymic:
                name_parts.append(owner.patronymic)
            
            if name_parts:
                return " ".join(name_parts)
            # Если нет имени, возвращаем email
            return owner.email or ""
        
        # Если нет OWNER, берем первого пользователя компании
        first_user_query = select(User).where(
            User.company_id == company_id
        ).order_by(User.id.asc()).limit(1)
        
        first_user_result = await self.session.execute(first_user_query)
        first_user = first_user_result.scalar_one_or_none()
        
        if first_user:
            name_parts = []
            if first_user.first_name:
                name_parts.append(first_user.first_name)
            if first_user.last_name:
                name_parts.append(first_user.last_name)
            if first_user.patronymic:
                name_parts.append(first_user.patronymic)
            
            if name_parts:
                return " ".join(name_parts)
            return first_user.email or ""
        
        return None

    @staticmethod
    def _format_user_display_name(user) -> str:
        name_parts = []
        if user.first_name:
            name_parts.append(user.first_name)
        if user.last_name:
            name_parts.append(user.last_name)
        if user.patronymic:
            name_parts.append(user.patronymic)
        if name_parts:
            return " ".join(name_parts)
        return user.email or ""

    async def get_company_owner_names(self, company_ids: List[int]) -> Dict[int, str]:
        """Имена владельцев компаний одним запросом (для пакетной загрузки сделок)."""
        if not company_ids:
            return {}

        from app.api.authentication.models.user import User
        from app.api.authentication.models.roles_positions import UserRole

        unique_ids = list(dict.fromkeys(company_ids))
        query = (
            select(User)
            .where(User.company_id.in_(unique_ids))
            .order_by(User.company_id.asc(), User.id.asc())
        )
        result = await self.session.execute(query)
        users = list(result.scalars().all())

        names: Dict[int, str] = {}
        for user in users:
            cid = user.company_id
            if cid in names:
                continue
            if user.role == UserRole.OWNER:
                names[cid] = self._format_user_display_name(user)

        for user in users:
            cid = user.company_id
            if cid not in names:
                names[cid] = self._format_user_display_name(user)

        return names

    async def get_units_of_measurement(self) -> List[UnitOfMeasurement]:
        """Получение всех единиц измерения"""
        query = select(UnitOfMeasurement).order_by(UnitOfMeasurement.name)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def _generate_order_number(self, company_id: int, order_type: str) -> str:
        """Генерация номера заказа (маска 00001, ежегодное обнуление).

        order_type: "buyer" — max(buyer_order_number) по buyer_company_id;
                   "seller" — max(seller_order_number) по seller_company_id.
        """
        current_year = datetime.now(timezone.utc).year
        if order_type == "buyer":
            col = Order.buyer_order_number
            filter_col = Order.buyer_company_id
        else:
            col = Order.seller_order_number
            filter_col = Order.seller_company_id

        query = select(func.max(col)).where(
            and_(filter_col == company_id, extract("year", Order.created_at) == current_year)
        )
        result = await self.session.execute(query)
        max_number = result.scalar()

        if max_number:
            try:
                number_part = int("".join(filter(str.isdigit, max_number)))
                next_number = number_part + 1
            except (ValueError, AttributeError):
                next_number = 1
        else:
            next_number = 1

        return f"{next_number:05d}"

    async def _generate_deal_id(self) -> int:
        """Генерация нового business deal id (стабильный для всех версий)."""
        query = select(func.max(Order.id))
        result = await self.session.execute(query)
        max_id = result.scalar()
        return (max_id or 0) + 1

    async def _generate_bill_number(self, seller_company_id: int) -> str:
        """Генерация номера счета на оплату (маска 00001, ежегодное обнуление)."""
        current_year = datetime.now(timezone.utc).year
        # Используем bill_date если есть, иначе created_at
        date_col = func.coalesce(Order.bill_date, Order.created_at)
        query = (
            select(func.max(Order.bill_number))
            .where(Order.seller_company_id == seller_company_id)
            .where(Order.bill_number.isnot(None))
            .where(extract("year", date_col) == current_year)
        )
        result = await self.session.execute(query)
        max_number = result.scalar()

        if max_number:
            try:
                number_part = int("".join(filter(str.isdigit, max_number)))
                next_number = number_part + 1
            except (ValueError, AttributeError):
                next_number = 1
        else:
            next_number = 1

        return f"{next_number:05d}"

    async def _generate_supply_contract_number(self, seller_company_id: int) -> str:
        """Генерация номера договора поставки (маска 00001, ежегодное обнуление)."""
        current_year = datetime.now(timezone.utc).year
        date_col = func.coalesce(Order.supply_contracts_date, Order.created_at)
        query = (
            select(func.max(Order.supply_contracts_number))
            .where(Order.seller_company_id == seller_company_id)
            .where(Order.supply_contracts_number.isnot(None))
            .where(extract("year", date_col) == current_year)
        )
        result = await self.session.execute(query)
        max_number = result.scalar()

        if max_number:
            try:
                number_part = int("".join(filter(str.isdigit, max_number)))
                next_number = number_part + 1
            except (ValueError, AttributeError):
                next_number = 1
        else:
            next_number = 1

        return f"{next_number:05d}"

    async def _generate_contract_number(self, seller_company_id: int) -> str:
        """Генерация номера договора (маска 00001, ежегодное обнуление)."""
        current_year = datetime.now(timezone.utc).year
        date_col = func.coalesce(Order.contract_date, Order.created_at)
        query = (
            select(func.max(Order.contract_number))
            .where(Order.seller_company_id == seller_company_id)
            .where(Order.contract_number.isnot(None))
            .where(extract("year", date_col) == current_year)
        )
        result = await self.session.execute(query)
        max_number = result.scalar()

        if max_number:
            try:
                number_part = int("".join(filter(str.isdigit, max_number)))
                next_number = number_part + 1
            except (ValueError, AttributeError):
                next_number = 1
        else:
            next_number = 1

        return f"{next_number:05d}"

    async def assign_bill(
        self,
        order_id: int,
        company_id: int,
        date: Optional[datetime] = None,
        *,
        replace: bool = False,
    ) -> Optional[Tuple[str, datetime]]:
        """Генерирует и присваивает номер и дату счета заказу. bill_number привязан к seller_order_number — счёт выставляет продавец, его номер = номер заказа продавца."""
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        if replace and order.bill_number:
            self._reset_bill_fields(order)
        bill_date = date or _utc_now()
        if not order.bill_number:
            order.bill_number = order.seller_order_number
        order.bill_date = bill_date
        order.updated_at = _utc_now()
        action = "bill_replaced" if replace else "bill_assigned"
        self._add_order_history(
            order.row_id, company_id, action,
            f"Присвоен счет № {order.bill_number} от {bill_date.strftime('%d.%m.%Y')}",
            None, {"bill_number": order.bill_number, "bill_date": str(bill_date)}
        )
        await self.session.commit()
        return (order.bill_number, order.bill_date)

    @staticmethod
    def _reset_bill_fields(order: Order) -> None:
        order.bill_number = None
        order.bill_date = None
        order.bill_reason = ""
        order.bill_officials = None
        order.bill_document_type = "bill"
        order.bill_supplier_details_check = True
        order.bill_buyer_details_check = True
        order.payment_terms = None
        order.payment_terms_contract = None
        order.delivery_terms_contract = None
        order.additional_info = None
        order.contract_terms_contract = "standard-delivery-supplier"
        order.contract_terms_text_contract = ""
        order.payment_terms_offer = None
        order.contract_terms_offer = "standard-delivery-supplier"
        order.contract_terms_text_offer = ""
        order.additional_info_offer = None

    async def assign_transport_contract(
        self,
        order_id: int,
        company_id: int,
        date: Optional[datetime] = None,
        number: Optional[str] = None,
    ) -> Optional[Tuple[str, datetime]]:
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        contract_date = date or _utc_now()
        contract_number = (number or "").strip() or order.seller_order_number
        order.transport_contract = {
            "number": contract_number,
            "date": contract_date.isoformat(),
            "type": "transport_expedition",
        }
        order.updated_at = _utc_now()
        self._add_order_history(
            order.row_id, company_id, "transport_contract_assigned",
            f"Присвоен договор перевозки № {contract_number} от {contract_date.strftime('%d.%m.%Y')}",
            None, order.transport_contract,
        )
        await self.session.commit()
        return (contract_number, contract_date)

    async def append_closing_document(
        self,
        order_id: int,
        company_id: int,
        doc_type: str = "UPD",
        number: Optional[str] = None,
        date: Optional[datetime] = None,
        *,
        replace: bool = False,
        expected_number: Optional[str] = None,
    ) -> Optional[dict]:
        await lock_closing_order(self.session, order_id)
        order = await self.session.scalar(
            select(Order).where(Order.id == order_id, Order.seller_company_id == company_id)
            .order_by(Order.version.desc()).limit(1).with_for_update()
            .execution_options(populate_existing=True)
        )
        if not order:
            return None
        doc_date = date or _utc_now()
        existing = list(order.closing_documents or [])
        def matches(doc):
            return isinstance(doc, dict) and str(doc.get("type")).upper() == doc_type

        current = next((doc for doc in reversed(existing) if matches(doc)), None)
        if current and not replace:
            raise ClosingConflict("already_exists", current)
        if replace and (not current or not expected_number or current.get("number") != expected_number):
            raise ClosingConflict("stale_document", current)
        doc_number = await next_number(self.session, company_id, doc_type, number)
        type_label = CLOSING_TYPES[doc_type]
        name = f"{type_label} № {doc_number} от {doc_date.strftime('%d.%m.%Y')} г."
        entry = {
            "type": doc_type.upper(),
            "number": doc_number,
            "date": doc_date.isoformat(),
            "name": name,
        }
        order.closing_documents = [doc for doc in existing if not matches(doc)] + [entry]
        order.updated_at = _utc_now()
        self._add_order_history(
            order.row_id, company_id, "closing_document_added",
            f"Добавлен закрывающий документ: {name}",
            None, entry,
        )
        await self.session.commit()
        return entry

    async def assign_contract(self, order_id: int, company_id: int, date: Optional[datetime] = None) -> Optional[Tuple[str, datetime]]:
        """Генерирует и присваивает номер и дату договора заказу. contract_number = seller_order_number. Возвращает (contract_number, contract_date)."""
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        contract_date = date or _utc_now()
        if not order.contract_number:
            order.contract_number = order.seller_order_number
        order.contract_date = contract_date
        order.updated_at = _utc_now()
        self._add_order_history(
            order.row_id, company_id, "contract_assigned",
            f"Присвоен договор № {order.contract_number} от {contract_date.strftime('%d.%m.%Y')}",
            None, {"contract_number": order.contract_number, "contract_date": str(contract_date)}
        )
        await self.session.commit()
        return (order.contract_number, order.contract_date)

    async def assign_supply_contract(self, order_id: int, company_id: int, date: Optional[datetime] = None) -> Optional[Tuple[str, datetime]]:
        """Генерирует и присваивает номер и дату договора поставки заказу. supply_contracts_number = seller_order_number. Возвращает (supply_contracts_number, supply_contracts_date)."""
        order = await self.get_order_by_id(order_id, company_id)
        if not order:
            return None
        supply_date = date or _utc_now()
        if not order.supply_contracts_number:
            order.supply_contracts_number = order.seller_order_number
        order.supply_contracts_date = supply_date
        order.updated_at = _utc_now()

        from app.api.purchases.supply_contract_sync import dual_write_assign_supply_contract

        await dual_write_assign_supply_contract(
            self.session,
            order,
            order.supply_contracts_number,
            supply_date,
        )
        self._add_order_history(
            order.row_id, company_id, "supply_contract_assigned",
            f"Присвоен договор поставки № {order.supply_contracts_number} от {supply_date.strftime('%d.%m.%Y')}",
            None, {"supply_contracts_number": order.supply_contracts_number, "supply_contracts_date": str(supply_date)}
        )
        await self.session.commit()
        return (order.supply_contracts_number, order.supply_contracts_date)

    @staticmethod
    def _to_json_serializable(obj: Any) -> Any:
        """Приводит значение к виду, сериализуемому в JSON (datetime → строка, enum → value)."""
        if obj is None:
            return None
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, enum.Enum):
            return obj.value
        if isinstance(obj, dict):
            return {k: DealRepository._to_json_serializable(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [DealRepository._to_json_serializable(v) for v in obj]
        return obj

    @staticmethod
    def _normalize_datetime(value: Optional[datetime]) -> Optional[datetime]:
        """Приводит datetime к naive UTC для полей БД без timezone."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value
        return value.replace(tzinfo=None)

    @staticmethod
    def _calculate_amount_vat_rate(base_total: Any, vat_rate: Any, amount_with_vat_rate: bool) -> float:
        """Считает сумму НДС для сделки только при включенном флаге amount_with_vat_rate."""
        if not amount_with_vat_rate:
            return 0.0
        # float/Decimal/int из БД и схем — без смешения типов при умножении
        bt = float(base_total or 0)
        vr = float(vat_rate or 0)
        return bt * (vr / 100.0)

    def _add_order_history(self, order_row_id: int, company_id: int, change_type: str,
                                description: str, old_data: Optional[dict] = None,
                                new_data: Optional[dict] = None):
        """Добавление записи в историю заказа"""
        history = OrderHistory(
            order_row_id=order_row_id,
            changed_by_company_id=company_id,
            change_type=change_type,
            change_description=description,
            old_data=DealRepository._to_json_serializable(old_data),
            new_data=DealRepository._to_json_serializable(new_data)
        )
        self.session.add(history)