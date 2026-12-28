<script setup lang="ts">
import type { OrderData, ProductsInOrder } from '~/types/order';
import { useDeals } from '~/composables/useDeals';
import type { Deal } from '~/types/dealState';
import { orderAmountWords } from '~/stores/deals'
import { lineAmount, orderTotal } from '~/utils/orderPricing'
import { priceDisclaimer } from '~/utils/catalogPrice'
import { Editor, TemplateElement } from '~/constants/keys';
import { normalizeDate, normalizePrice } from '~/utils/normalize';
import { useRoute } from 'vue-router';
import { useRouter } from 'vue-router';
import { dealSide, isDealBuyer } from '~/permissions'
import { useSaveDeals } from '~/composables/useSaveDeals';
import {
	buildOrderDisplayRows,
	findLineChange,
	orderCellHighlightClass,
	orderRowHighlightClass,
} from '~/utils/orderChangeDiff';
import OrderProductPicker from '~/components/EditorMenu/OrderProductPicker.vue'
import OkeiUnitSelect from '~/components/company/OkeiUnitSelect.vue'

const route = useRoute()
const router = useRouter()
const { deals, findDeal, deleteDeal, editProductList, editProductComments } = useDeals()
const { applied, priceFor, sellerDealId, requestPicker } = useOrderPrices()
const { completeSave, saveState } = useSaveDeals()
const openSaveChanges = useTypedState(Editor.OPEN_SAVE_CHANGES, () => ref(0))
const { getOkeiCode } = useUnitsOfMeasurement()
const isDisabled = useTypedState(Editor.IS_DISABLED)
const clearState = useTypedState(Editor.CLEAR_STATE)
const removeDealState = useTypedState(Editor.REMOVE_DEAL)
const loadDealTrigger = useTypedState(Editor.LOAD_DEAL_TRIGGER, () => ref(0))
const orderChangeDiff = useTypedState(Editor.ORDER_CHANGE_DIFF, () => ref(null))

/** Реквизиты на заказе только для просмотра; правки — в ЛК «Данные компании». */
const isRequisitesDisabled = computed(() => true)

const displayProducts = computed(() =>
	buildOrderDisplayRows(orderData.value.products, orderChangeDiff.value),
)

const removedDisplayRows = computed(() =>
	displayProducts.value.filter((row) => row.isRemovedRow),
)

const lineChangeFor = (product: ProductsInOrder) =>
	findLineChange(orderChangeDiff.value, product)

const rowClass = (product: ProductsInOrder) =>
	orderRowHighlightClass({
		changeStatus: lineChangeFor(product)?.status,
		changedFields: lineChangeFor(product)?.changed_fields ?? [],
	})

const cellClass = (product: ProductsInOrder, field: string) =>
	orderCellHighlightClass(
		{
			changeStatus: lineChangeFor(product)?.status,
			changedFields: lineChangeFor(product)?.changed_fields ?? [],
		},
		field,
	)

const html = useTemplateRef('html')
const htmlOrder = useTypedState(TemplateElement.ORDER, () => ref(null))

//сделка для заполнения формы
const deal: Ref<Deal | undefined> = ref(undefined)

let products: ProductsInOrder[] = []
let seller: OrderData['seller'] = {}
let buyer: OrderData['buyer'] = {}

const orderData: Ref<OrderData> = ref({
  orderNumber: '',
  dealId: 0,
	orderDate: '',
	comments: '',
	seller,
	buyer,
	products,
})

const total = computed(() => orderTotal(orderData.value.products))
const totalWords = computed(() => orderAmountWords(total.value))

watch(applied, selection => {
	if (!selection || orderData.value.dealId !== Number(route.query.dealId)) return
	for (const product of orderData.value.products) {
		product.price = priceFor.value(product)
		product.amount = lineAmount(product)
	}
})

//заполнение query параметров по данным в форме
const fillQuery = () => {
  const query: Record<string, any> = {...route.query}

  if (orderData.value.dealId) {
    query.dealId = String(orderData.value.dealId)
  }

  const side = dealSide({
    buyer: { companyId: orderData.value.buyer.companyId },
    seller: { companyId: orderData.value.seller.companyId },
  })
  if (side) query.role = side

  router.replace({
    query,
    hash: '#order'
  })
} 

//заполнение формы по данным сделки
const fillOrderData = () => {
	if (deal.value) {

		const productList = deal.value.product.productList ?? []
		products = productList.map(product => ({ ...product }))
		const sellerData = deal.value.seller ?? {}
    seller = {
      companyId: sellerData.companyId,
      ownerName: sellerData.ownerName,
      companyName: sellerData.companyName,
      phone: sellerData.phone,
      legalAddress: sellerData.legalAddress,
      inn: Number(sellerData.inn) || 0,
		}
		const buyerData = deal.value.buyer ?? {}
    buyer = {
      companyId: buyerData.companyId,
      ownerName: buyerData.ownerName,
      companyName: buyerData.companyName,
      phone: buyerData.phone,
      legalAddress: buyerData.legalAddress,
      inn: Number(buyerData.inn) || 0,
    }

    orderData.value = {
      orderNumber: isDealBuyer(deal.value) ? deal.value.buyerOrderNumber || '' : deal.value.sellerOrderNumber || '',
      dealId: deal.value.dealId,
      orderDate: deal.value.date,
      comments: deal.value.product.comments,
      seller,
      buyer,
      products: [...products],
    }
  } 
  fillQuery()
}

//заполнение формы по данным сделки из query
const fillFromQuery = () => {
	const query = route.query
	if (!query?.dealId) return

	deal.value = findDeal(Number(query.dealId)) ?? undefined
	if (!deal.value) return

	fillOrderData()
}

//заполнение формы из query при наличии данных в store
watch(
  () => [
    route.query.dealId,
    deals?.value?.length ?? 0,
    loadDealTrigger.value,
  ],
  () => fillFromQuery(),
  { immediate: true, deep: true }
)

//сохранение заказа в store при нажатии на кнопку сохранения в меню
watch(() => saveState.value,
	async () => {
		if (!saveState.value) return
		
		try {
			const dealId = orderData.value.dealId
			await editProductList(dealId, orderData.value.products.map(item => ({
				...item, price: Number.isFinite(item.price) ? item.price : null, amount: lineAmount(item),
			})))
			await editProductComments(dealId, orderData.value.comments ?? "")
		} finally {
			completeSave()
		}

	},
	{ deep: true }
)

//добавление товара в заказ — выбор из прайса поставщика (§3.3)
const isProductPickerOpen = ref(false)

const sellerCompanyId = computed(() => deal.value?.seller?.companyId ?? 0)

const openProductPicker = () => {
	if (!sellerCompanyId.value) return
	isProductPickerOpen.value = true
}

const addProductFromCatalog = (product: import('~/types/product').ProductResponse) => {
	const quantity = 1
	const row: ProductsInOrder = {
		product_id: product.id,
		name: product.name ?? '',
		article: product.article ?? '',
		quantity,
		units: product.unit_of_measurement?.trim() || 'шт',
		price: null,
		amount: null,
	}
	row.price = priceFor.value(row)
	row.amount = lineAmount(row)
	orderData.value.products.push(row)
}

const addProduct = () => {
	openProductPicker()
}

const requestSaveChanges = () => {
	openSaveChanges.value++
}

const focusCellField = (event: MouseEvent) => {
	if (isDisabled.value) return
	const cell = event.currentTarget as HTMLElement
	const target = event.target as HTMLElement
	if (target.closest('input, textarea, select, button')) return
	const field = cell.querySelector<HTMLElement>(
		'input:not([disabled]), textarea:not([disabled]), select:not([disabled]), button:not([disabled])',
	)
	if (field instanceof HTMLButtonElement) field.click()
	else field?.focus()
}

/** Цена из прайса или ещё не задана — в ячейке не правится, выбор идёт через прайс-лист. */
const isPriceLocked = (product: ProductsInOrder) =>
	product.price == null || priceFor.value(product) != null

const canOpenPricePicker = computed(() => Boolean(sellerDealId.value) && !isDisabled.value)

const priceLabel = (product: ProductsInOrder) =>
	product.price == null || !Number.isFinite(product.price) ? '—' : String(product.price)

const onPriceCellClick = (event: MouseEvent, product: ProductsInOrder) => {
	if (!isPriceLocked(product)) {
		focusCellField(event)
		return
	}
	if (!canOpenPricePicker.value) return
	requestPicker()
}

//очистка формы
const clearForm = () => {
	products = []
  seller = {}
  buyer = {}

	orderData.value = {
		orderNumber: '',
		dealId: 0,
		orderDate: '',
		comments: '',
		seller,
		buyer,
		products,
	}
}

//очистка формы при нажатии на кнопку очистки в меню
watch(() => clearState.value,
	() => {
		if (clearState.value) {
			clearForm()
		}
	},
	{ deep: true }
)

//удаление сделки из store и сервера
const removeDeal = () => {
	deleteDeal(orderData.value.dealId)
	deal.value = undefined
	clearForm()
}

//удаление сделки при нажатии на кнопку удаления в меню
watch(() => removeDealState.value,
	() => {
		if (removeDealState.value) {
			removeDeal()
		}
	},
	{ deep: true }
)

const {
	deleteOpen,
	deleteLoading,
	deleteTitle,
	deleteMessage,
	askDelete,
	confirmDelete,
} = useConfirmDelete()

const removeProduct = (product: ProductsInOrder): void => {
	const label = product.name?.trim() || product.article?.trim() || 'эту строку'
	askDelete({
		title: 'Удалить продукт?',
		message: `Удалить продукт «${label}» из заказа?`,
		onConfirm: () => {
			const index = orderData.value.products.indexOf(product)
			if (index !== -1) orderData.value.products.splice(index, 1)
		},
	})
}

//заполнение htmlOrder
onMounted(() => {
	htmlOrder.value = html.value
})
</script>

<template>
	<div ref="html" class="relative">

		<div class="order-parties">
			<section class="order-party">
				<div class="order-party__title">Поставщик</div>
				<input
					:disabled="isRequisitesDisabled"
					class="order-party__name"
					placeholder="Название компании"
					v-model.lazy="orderData.seller.companyName"
				/>
				<label class="order-party__row">
					<span>ИНН</span>
					<input :disabled="isRequisitesDisabled" placeholder="ИНН" v-model.trim.lazy="orderData.seller.inn" />
				</label>
				<label class="order-party__row">
					<span>Адрес</span>
					<input :disabled="isRequisitesDisabled" placeholder="Юридический адрес" v-model.lazy="orderData.seller.legalAddress" />
				</label>
				<label class="order-party__row">
					<span>Тел.</span>
					<input :disabled="isRequisitesDisabled" placeholder="Контактный телефон" v-model.trim.lazy="orderData.seller.phone" />
				</label>
			</section>
			<section class="order-party">
				<div class="order-party__title">Покупатель</div>
				<input
					:disabled="isRequisitesDisabled"
					class="order-party__name"
					placeholder="Название компании"
					v-model.lazy="orderData.buyer.companyName"
				/>
				<label class="order-party__row">
					<span>ИНН</span>
					<input :disabled="isRequisitesDisabled" placeholder="ИНН" v-model.trim.lazy="orderData.buyer.inn" />
				</label>
				<label class="order-party__row">
					<span>Адрес</span>
					<input :disabled="isRequisitesDisabled" placeholder="Юридический адрес" v-model.lazy="orderData.buyer.legalAddress" />
				</label>
				<label class="order-party__row">
					<span>Тел.</span>
					<input :disabled="isRequisitesDisabled" placeholder="Контактный телефон" v-model.lazy="orderData.buyer.phone" />
				</label>
			</section>
		</div>

		<h1 style="font-weight: 700;" class="font-bold my-2">Заказ на поставку
			<span>{{ orderData.orderNumber }}</span>
			от {{ normalizeDate(orderData.orderDate || '') }} г.
		</h1>

    <table class="table-fixed p-5 mb-5 w-[99%] text-center" id="products">
      <colgroup>
        <col style="width: 3%">
        <col style="width: 24%">
        <col style="width: 17%">
        <col style="width: 7%">
        <col style="width: 9%">
        <col style="width: 6%">
        <col style="width: 9%">
        <col style="width: 10%">
        <col style="width: 3%">
      </colgroup>
      <thead>
        <tr>
          <td class="border"><span>№</span></td>
          <td class="border"><span>Название продукта</span></td>
          <td class="border"><span>Артикул</span></td>
          <td class="border"><span>Кол-во</span></td>
          <td class="border"><span>Ед. изм.</span></td>
          <td class="border"><span>ОКЕИ</span></td>
          <td class="border"><span>Цена</span></td>
          <td class="border"><span>Сумма</span></td>
          <td><span></span></td>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="(product, index) in orderData.products"
          :key="`${product.article}-${product.name}-${index}`"
          :class="rowClass(product)"
        >
          <td class="border align-middle">
            <span>{{ index + 1 }}</span>
          </td>
          <td
            class="border align-middle product-field-cell"
            :class="cellClass(product, 'name')"
            @click="focusCellField"
          >
            <textarea
              v-if="!isDisabled"
              rows="2"
              class="product-name-field w-full min-w-0 px-1 text-left text-sm resize-none"
              placeholder="Название"
              v-model.trim="product.name"
            />
            <span v-else class="product-name-field">{{ product.name }}</span>
          </td>
          <td
            class="border align-middle product-field-cell"
            :class="cellClass(product, 'article')"
            @click="focusCellField"
          >
            <input
              v-if="!isDisabled"
              class="product-article-field w-full min-w-0 px-1 text-center text-sm"
              placeholder="Артикул"
              v-model.trim="product.article"
            />
            <span v-else class="product-article-field">{{ product.article }}</span>
          </td>
          <td
            class="border align-middle product-field-cell"
            :class="cellClass(product, 'quantity')"
            @click="focusCellField"
          >
            <input
              :disabled="isDisabled"
              class="w-full min-w-0 px-1 text-center text-sm"
              placeholder="Кол-во"
              v-model.number="product.quantity"
            />
          </td>
          <td
            class="border align-middle product-field-cell"
            :class="cellClass(product, 'units')"
            @click="focusCellField"
          >
            <OkeiUnitSelect
              v-if="!isDisabled"
              v-model="product.units"
              variant="cell"
            />
            <span v-else class="block w-full text-center text-sm">{{ product.units || '—' }}</span>
          </td>
          <td class="border align-middle">
            <span class="block w-full text-center text-sm">{{ getOkeiCode(product.units) || '—' }}</span>
          </td>
          <td
            class="border align-middle product-field-cell"
            :class="[
              cellClass(product, 'price'),
              canOpenPricePicker && isPriceLocked(product) ? 'is-price-locked' : '',
            ]"
            :title="canOpenPricePicker && isPriceLocked(product) ? 'Цена задаётся прайс-листом' : undefined"
            @click="onPriceCellClick($event, product)"
          >
            <input
              v-if="!isDisabled && !isPriceLocked(product)"
              class="w-full min-w-0 px-1 text-center text-sm"
              aria-label="Цена"
              v-model.number="product.price"
            />
            <span
              v-else
              class="price-value block w-full text-center text-sm"
              :class="{ 'text-neutral-400': product.price == null }"
            >{{ priceLabel(product) }}</span>
          </td>
          <td class="border align-middle" :class="cellClass(product, 'amount')">
            <span>{{ lineAmount(product)?.toFixed(2) }}</span>
          </td>
          <td class="align-middle print:hidden" data-no-print>
            <button
              v-show="!isDisabled"
              type="button"
              class="inline-flex items-center justify-center rounded p-0.5 text-neutral-400 hover:bg-red-50 hover:text-red-500"
              aria-label="Удалить продукт"
              title="Удалить продукт"
              @click="removeProduct(product)"
            >
              <UIcon name="i-lucide-trash-2" class="size-5" />
            </button>
          </td>

        </tr>
        <tr
          v-for="(product, index) in removedDisplayRows"
          :key="`removed-${product.article}-${index}`"
          class="order-change-row-removed"
        >
          <td class="border order-change-removed"><span>—</span></td>
          <td class="border order-change-removed"><span>{{ product.name }}</span></td>
          <td class="border order-change-removed"><span>{{ product.article }}</span></td>
          <td class="border order-change-removed"><span>{{ product.quantity }}</span></td>
          <td class="border order-change-removed"><span>{{ product.units || '—' }}</span></td>
          <td class="border order-change-removed"><span>{{ getOkeiCode(product.units) || '—' }}</span></td>
          <td class="border order-change-removed"><span>{{ product.price }}</span></td>
          <td class="border order-change-removed"><span>{{ product.amount }}</span></td>
          <td />
        </tr>
      </tbody>
    </table>

		<div v-if="!isDisabled" class="mt-3 print:hidden" data-no-print>
			<button
				type="button"
				class="flex w-full items-center justify-center gap-2 rounded-md border-2 border-dashed border-emerald-500 bg-emerald-50 px-3 py-2.5 text-sm font-semibold text-emerald-800 transition-colors hover:border-emerald-600 hover:bg-emerald-100"
				@click="addProduct()"
			>
				<UIcon name="i-lucide-plus" class="size-4 shrink-0" />
				Добавить продукт
			</button>
		</div>

		<p
			:class="{ 'order-change-modified-inline': orderChangeDiff?.total_amount_changed }"
		>
			<span>Всего наименований: {{ orderData.products.length }}</span>
			<span v-if="total != null">, на сумму: {{ normalizePrice(total) }} р.*</span>
		</p>
		<p><span class="underline underline-offset-4">{{ totalWords }}</span></p>
		<p class="order-price-disclaimer">{{ priceDisclaimer }}</p>
		<br />

		<div class="order-signs">
			<label class="order-sign">
				<span>Менеджер</span>
				<input :disabled="isRequisitesDisabled" placeholder="Имя продавца" v-model.lazy="orderData.seller.ownerName" />
			</label>
			<label class="order-sign">
				<span>Покупатель</span>
				<input :disabled="isRequisitesDisabled" placeholder="Имя покупателя" v-model.lazy="orderData.buyer.ownerName" />
			</label>
		</div>
		<br />
		<textarea
			:disabled="isDisabled"
			placeholder="Комментарии"
			v-model.lazy="orderData.comments"
			class="w-full h-15 max-h-40"
			:class="{ 'order-change-modified': orderChangeDiff?.comments_changed }"
		/>

		<div v-if="!isDisabled" class="mt-4 print:hidden" data-no-print>
			<UButton
				label="Сохранить изменения"
				icon="i-lucide-save"
				size="xl"
				color="primary"
				class="w-full justify-center"
				@click="requestSaveChanges"
			/>
		</div>

		<OrderProductPicker
			v-model:open="isProductPickerOpen"
			:seller-company-id="sellerCompanyId"
			@select="addProductFromCatalog"
		/>

		<ConfirmDeleteModal
			v-model:open="deleteOpen"
			:title="deleteTitle"
			:message="deleteMessage"
			:loading="deleteLoading"
			@confirm="confirmDelete"
		/>
	</div>
</template>

<style lang="css" scoped>
* {
	line-height: 1.2em;
}

h1,
h2 {
	text-align: center;
	line-height: 3em;
}

p {
	text-indent: 0em;
	line-height: 1.5em;
}

input,
textarea {
	/* margin: 3px 0 3px 3px; */
	line-height: 1.75;
	padding: 1px 5px;
	vertical-align: middle;
}

.order-parties {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 10px;
	margin-top: 0;
	margin-bottom: 8px;
}

.order-party {
	min-width: 0;
}

.order-party__title {
	font-weight: 700;
	font-size: 14px;
	margin-top: 0;
	margin-bottom: 4px;
}

.order-party__name {
	display: block;
	width: 100%;
	box-sizing: border-box;
	font-weight: 700;
	margin-bottom: 4px;
	padding-left: 0;
	padding-right: 0;
}

.order-party__row {
	display: grid;
	grid-template-columns: 42px 1fr;
	align-items: center;
	gap: 6px;
	margin: 0;
}

.order-party__row span {
	color: #555;
	font-size: 12px;
}

.order-party__row input,
.order-party input {
	display: block;
	width: 100%;
	min-width: 0;
	box-sizing: border-box;
	padding-left: 0;
}

.order-signs {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 10px;
	margin: 4px 0 8px;
}

.order-sign {
	display: grid;
	grid-template-columns: auto 1fr;
	align-items: center;
	gap: 8px;
	min-width: 0;
	margin: 0;
}

.order-sign span {
	font-weight: 700;
	font-size: 14px;
	white-space: nowrap;
}

.order-sign input {
	display: block;
	width: 100%;
	min-width: 0;
	box-sizing: border-box;
	padding-left: 0;
}

.product-name-field {
	display: block;
	white-space: normal;
	word-break: break-word;
	overflow-wrap: anywhere;
	text-align: left;
	line-height: 1.35;
}

.product-article-field {
	display: block;
	white-space: normal;
	word-break: break-all;
	overflow-wrap: anywhere;
	text-align: center;
	line-height: 1.35;
}

#products td.product-field-cell {
	padding: 0;
	cursor: text;
	vertical-align: middle;
}

#products td.product-field-cell.is-price-locked {
	cursor: pointer;
}

#products td.product-field-cell.is-price-locked:hover {
	background-color: #fff7ed;
}

#products td.product-field-cell .price-value {
	display: flex;
	align-items: center;
	justify-content: center;
	min-height: 2.5rem;
}

#products td.product-field-cell input,
#products td.product-field-cell textarea,
#products td.product-field-cell button {
	box-sizing: border-box;
	width: 100%;
	min-height: 2.5rem;
	height: 100%;
	margin: 0;
	border: none;
	background: transparent;
}

.order-price-disclaimer {
	margin-top: 6px;
	font-size: 12px;
	line-height: 1.4;
	color: #6b7280;
}

.order-change-modified,
.order-change-modified-inline {
	background-color: #fef3c7;
}

.order-change-added {
	background-color: #dcfce7;
}

.order-change-row-added td {
	background-color: #ecfdf5;
}

.order-change-row-removed td,
.order-change-removed {
	background-color: #fee2e2;
	text-decoration: line-through;
	opacity: 0.9;
}
</style>