<template>
	<div class="pb-2">
		<div v-if="isTableLoading" class="flex justify-center py-12">
			<UIcon name="i-heroicons-arrow-path" class="animate-spin h-8 w-8 text-gray-400" />
		</div>
		<template v-else>
		<UTable
			v-model:sorting="tableSorting"
			v-model:pagination="tablePagination"
			:pagination-options="paginationOptions"
			:data="type === 'purchases' ? purchasesTable : salesTable"
			:columns="activeTableColumns"
			:ui="dealsTableUi"
		/>

		<div v-if="tableRowCount > PAGE_SIZE" class="mt-4 flex justify-center">
			<UPagination
				v-model="currentPage"
				:total="tableRowCount"
				:per-page="PAGE_SIZE"
			/>
		</div>
		</template>
	</div>

	<UModal v-model:open="isSupplyContractChoiceModalOpen" title="Договор поставки уже существует">
		<template #body>
			<div class="flex flex-col gap-3">
				<p class="text-sm text-gray-600">
					Для сделки № {{ selectedSupplyContractDealNumber }} найден действующий договор поставки с данным покупателем. Вы можете создать спецификацию к существующему договору или создать новый договор поставки.
				</p>
				<div class="flex flex-col gap-2 sm:flex-row">
					<UButton
						label="Создать спецификацию"
						color="primary"
						class="w-full justify-center"
						:loading="isSupplyContractActionBusy"
						:disabled="isSupplyContractActionBusy"
						@click="handleOpenSupplyContractSelection"
					/>
					<UButton
						label="Создать новый договор"
						color="neutral"
						variant="subtle"
						class="w-full justify-center"
						:loading="isSupplyContractActionBusy"
						:disabled="isSupplyContractActionBusy"
						@click="handleCreateNewSupplyContractFromChoice"
					/>
				</div>
			</div>
		</template>
	</UModal>

	<UModal v-model:open="isSupplyContractSelectionModalOpen" title="Выбор договора поставки">
		<template #body>
			<div class="flex flex-col gap-3">
				<p class="text-sm text-gray-600">
					Выберите договор с данным покупателем, по которому нужно создать новую спецификацию.
				</p>
				<USelect
					:disabled="isSupplyContractActionBusy"
					:items="supplyContractSelectionItems"
					:model-value="selectedSupplyContractEntityId"
					placeholder="Выберите договор"
					@update:model-value="handleSupplyContractSelectionChange"
				/>
				<div class="flex flex-col gap-2 sm:flex-row">
					<UButton
						label="Выбор"
						color="primary"
						class="w-full justify-center"
						:loading="isSupplyContractActionBusy"
						:disabled="isSupplyContractActionBusy || !selectedSupplyContractEntityId"
						@click="handleCreateSpecificationForSelectedContract"
					/>
					<UButton
						label="Отмена"
						color="neutral"
						variant="subtle"
						class="w-full justify-center"
						:disabled="isSupplyContractActionBusy"
						@click="handleCancelSupplyContractSelection"
					/>
				</div>
			</div>
		</template>
	</UModal>

	<CreateBillFromSalesDialogs />
	<CreateClosingDocumentDialog v-if="type === 'sales'" ref="closingDialog" @created="openClosing" />

	<UModal v-model:open="isSupplyDocTypeModalOpen" title="Выберите тип документа">
		<template #body>
			<div class="flex flex-col gap-3">
				<URadioGroup v-model="supplyDocTypeRadio" :items="supplyDocTypeItems" />
				<div class="flex flex-col gap-2 sm:flex-row">
					<UButton label="Создать" color="primary" class="w-full justify-center" :loading="isSupplyContractActionBusy" @click="handleSupplyDocTypeConfirm" />
					<UButton label="Отмена" color="neutral" variant="subtle" class="w-full justify-center" @click="isSupplyDocTypeModalOpen = false" />
				</div>
			</div>
		</template>
	</UModal>

	<ClientOnly>
		<CreateTransportDocumentDialogs />
	</ClientOnly>
</template>

<script setup lang="ts">
import type { TableColumn } from "@nuxt/ui";
import { getPaginationRowModel } from "@tanstack/vue-table";
import { normalizeDate, normalizeSpecificationNumber, formatDocumentLinkLabel } from "~/utils/normalize";
import { renderTz15DocCell } from "~/utils/tz15DocumentCell";
import { useRouter } from "vue-router";
import { useDeals } from "~/composables/useDeals";
import { useSupplyContractEntity } from "~/composables/useSupplyContractEntity";
import type { Deal } from "~/types/dealState";
import type { BuyerTableItems, SellerTableItems } from "~/types/purchases";
import { usePurchasesApi } from "~/api/purchases";
import { Editor } from "~/constants/keys";
import { useBillFillState } from "~/composables/useBillFillState";
import { useCreateBillFromSales } from "~/composables/useCreateBillFromSales";
import CreateBillFromSalesDialogs from "~/components/EditorMenu/CreateBillFromSalesDialogs.vue";
import CreateClosingDocumentDialog from "~/components/EditorMenu/CreateClosingDocumentDialog.vue";
import { closingEntries, closingLocation, type ClosingType } from "~/utils/closingDocuments";
import CreateTransportDocumentDialogs from "~/components/EditorMenu/CreateTransportDocumentDialogs.vue";
import { useCreateTransportDocumentFromSales } from "~/composables/useCreateTransportDocumentFromSales";
import {
	buildTransportCellLines,
	buildTransportCellTooltip,
	buildTransportDocEntries,
} from "~/utils/transportDocumentLabels";
import { HASH_TO_TAB } from "~/utils/editorNavigation";
import type { SpecificationEntityResponse } from "~/types/supplyContractEntity";

const { type, dealFilter = 'all' } = defineProps<{
  type: 'purchases' | 'sales'
  /** all = таблица «Товары» по ТЗ (услуг в каталоге/ЛК больше нет) */
  dealFilter?: 'Товары' | 'Услуги' | 'all'
}>()

const router = useRouter()
const UButton = resolveComponent('UButton')
const purchasesApi = usePurchasesApi()
const toast = useToast()
const supplyContractType = useTypedState(Editor.SUPPLY_CONTRACT_TYPE, () => ref<'supplyContract' | 'specification'>('supplyContract'))

const selectedSupplyContractDealId = ref<number | null>(null)
const selectedSupplyContractDealNumber = ref<string>('')
const isContractCheckBusy = ref(false)
const isSupplyContractActionBusy = ref(false)
const isSupplyContractChoiceModalOpen = ref(false)
const isSupplyContractSelectionModalOpen = ref(false)
const isSupplyDocTypeModalOpen = ref(false)
const supplyDocTypeRadio = ref<'supplyContract' | 'specification'>('supplyContract')
const supplyDocTypeItems = [
	{ label: 'Договор поставки товара', value: 'supplyContract' },
	{ label: 'Спецификация к договору поставки', value: 'specification' },
]
const selectedSupplyContractEntityId = ref<number | undefined>(undefined)
const {
	contractEntity: checkedSupplyContractEntity,
	refreshStatus: refreshSupplyContractStatus,
	ensureContractEntity,
} = useSupplyContractEntity(selectedSupplyContractDealId)

const { deals, findDealByDealNumber, findDeal, getDeals, isBuyerDealsLoading, isSellerDealsLoading } = useDeals({
	role: type === 'purchases' ? 'buyer' : 'seller',
})
getDeals()
const { clearBillAwaitingFill } = useBillFillState()
const {
	startCreateBill,
} = useCreateBillFromSales()
const { openTypeSelect: openTransportDocumentTypeSelect } = useCreateTransportDocumentFromSales()
const loadDealTrigger = useTypedState(Editor.LOAD_DEAL_TRIGGER, () => ref(0))
const activeTab = useTypedState(Editor.ACTIVE_TAB, () => '0' as const)
const PAGE_SIZE = 10
const tableSorting = ref<{ id: string; desc: boolean }[]>([{ id: 'dealNumber', desc: true }])
const tablePagination = ref({ pageIndex: 0, pageSize: PAGE_SIZE })
const paginationOptions = { getPaginationRowModel: getPaginationRowModel() }

const currentPage = computed({
	get: () => tablePagination.value.pageIndex + 1,
	set: (page: number) => {
		tablePagination.value = {
			...tablePagination.value,
			pageIndex: Math.max(0, page - 1),
		}
	},
})

const sortDealsNewestFirst = (deals: Deal[]) =>
	[...deals].sort((a, b) => {
		const byDate = (b.date || '').localeCompare(a.date || '')
		if (byDate !== 0) return byDate
		return (b.dealId ?? 0) - (a.dealId ?? 0)
	})

const dealsList = computed(() => {
	const list = deals.value ?? []
	return type === 'purchases'
		? list.filter(deal => deal.role === 'buyer')
		: list.filter(deal => deal.role === 'seller')
})

/** ТЗ_15: одна таблица «Товары»; фильтр «Услуги» только для совместимости. */
const goodsDealsList = computed(() => {
	if (dealFilter === 'all') return dealsList.value
	return dealsList.value.filter(deal => deal.dealType === dealFilter)
})
const purchasesTable: Ref<BuyerTableItems[]> = ref([])
const salesTable: Ref<SellerTableItems[]> = ref([])

const tableRowCount = computed(() =>
	type === 'purchases' ? purchasesTable.value.length : salesTable.value.length,
)

const isTableLoading = computed(() => {
	if (!import.meta.client) return true
	return type === 'purchases' ? isBuyerDealsLoading.value : isSellerDealsLoading.value
})


const getDealIdByDealNumber = (dealNumber: string, role: 'buyer' | 'seller'): number | undefined => {
  return findDealByDealNumber(dealNumber, role)?.dealId
}

const openEditor = (dealId: number | undefined, role: 'buyer' | 'seller', hash: string) => {
	if (!dealId) return
	const tab = HASH_TO_TAB[hash]
	if (tab) activeTab.value = tab
	router.push({
		path: '/profile/editor',
		query: { dealId: String(dealId), role },
		hash,
	})
}

const openTransportEditor = (
	dealId: number | undefined,
	role: 'buyer' | 'seller',
	preferred?: { id?: number; type?: string } | null,
) => {
	if (!dealId) return
	const deal = findDeal(dealId)
	const snapshot = deal?.transportContract ?? null
	const docs = snapshot?.documents ?? []
	const primary =
		(preferred?.id
			? docs.find((d) => Number(d.id) === Number(preferred.id))
			: null) ||
		(preferred?.type
			? docs.find((d) => d.type === preferred.type && d.id)
			: null) ||
		docs.find((d) => d.type === 'carriage_contract' && d.id) ||
		docs.find((d) => d.id) ||
		null
	activeTab.value = '5'
	router.push({
		path: '/profile/editor',
		query: {
			dealId: String(dealId),
			role,
			...(primary?.type
				? { transportDocType: String(primary.type) }
				: preferred?.type
					? { transportDocType: String(preferred.type) }
					: { transportDocType: 'carriage_contract' }),
			...(primary?.id
				? { transportDocId: String(primary.id) }
				: preferred?.id
					? { transportDocId: String(preferred.id) }
					: {}),
		},
		hash: '#contract',
	})
}

/** Поиск ТС из Продаж/Закупок: returnTo, чтобы вернуться в таблицу (не в /profile). */
const openTransportSearch = (dealId: number | undefined) => {
	const returnTo = type === 'sales' ? '/profile/sales' : '/profile/purchases'
	router.push({
		path: '/transport-search',
		query: {
			...(dealId ? { deal: String(dealId) } : {}),
			returnTo,
		},
	})
}

const hasBill = (deal?: Deal) => Boolean(deal?.billDate || deal?.bill?.number)
const hasSupplyContract = (deal?: Deal) => Boolean(deal?.supplyContractDate)
const hasSpecification = (deal?: Deal) => Boolean(
	deal?.supplyContract.specificationEntityId || deal?.supplyContract.specificationNumber,
)

const formatBillDocLabel = (deal: Deal): string | null => {
	if (!hasBill(deal)) return null
	return formatDocumentLinkLabel(deal.bill.number, deal.billDate)
}

const formatTransportDocLabel = (deal: Deal): string | null => {
	const lines = buildTransportCellLines(deal.transportContract ?? null)
	return lines[0] ?? null
}

const formatTransportDocLabels = (deal: Deal): string[] =>
	buildTransportCellLines(deal.transportContract ?? null)

const formatTransportDocTitle = (deal: Deal): string =>
	buildTransportCellTooltip(deal.transportContract ?? null)

const formatClosingDocLabel = (deal: Deal): string | null => {
	const docs = (deal.closingDocuments ?? []) as { name?: string; number?: string; date?: string; type?: string }[]
	if (!docs.length) return null
	const first = docs[docs.length - 1]
	if (first?.name) return first.name
	if (first?.number) {
		const typeLabel = first.type === 'UPD' ? 'УПД' : (first.type || 'Документ')
		return `${typeLabel} № ${first.number}${first.date ? ` от ${normalizeDate(String(first.date).slice(0, 10))} г.` : ''}`
	}
	return null
}

const formatBillCellLabel = (deal: Deal): string => {
	if (!hasBill(deal)) {
		return type === 'sales' ? 'Создать счет' : 'Просмотр'
	}
	return formatDocumentLinkLabel(deal.bill.number, deal.billDate)
}

const formatContractCellLabel = (deal: Deal): string => {
	const items = (deal.contract ?? []) as { number?: string; date?: string }[]
	const first = items[0]
	const number = first?.number ?? ''
	const date = first?.date ?? deal.contractDate ?? ''
	return formatDocumentLinkLabel(number, date)
}

const formatAccompanyingCellLabel = (deal: Deal): string => {
	const names = (deal.closingDocuments ?? [])
		.map((document: { name?: string }) => document?.name)
		.filter(Boolean)
	if (names.length) return names.join(', ')
	return type === 'sales' ? 'Создать документ' : 'Просмотр'
}

const formatInvoiceCellLabel = (_deal: Deal): string =>
	type === 'sales' ? 'Создать счет-фактуру' : 'Просмотр'

const formatActCellLabel = (_deal: Deal): string =>
	type === 'sales' ? 'Создать акт' : 'Просмотр'

const formatOthersCellLabel = (deal: Deal): string => {
	const names = (deal.othersDocuments ?? [])
		.map((document: { name?: string }) => document?.name)
		.filter(Boolean)
	if (names.length) return names.join(', ')
	return 'Просмотр'
}

const editorHashForDocument = (
	documentType: 'order' | 'bill' | 'supplyContract' | 'accompanyingDocuments' | 'invoice' | 'othersDocument' | 'contract' | 'act',
): string => {
	const map = {
		order: '#order',
		bill: '#bill',
		supplyContract: '#supplyContract',
		accompanyingDocuments: '#accompanyingDocuments',
		invoice: '#invoice',
		othersDocument: '#othersDocument',
		contract: '#contract',
		act: '#act',
	} as const
	return map[documentType]
}

const getSupplyContractEmptyLabel = () => type === 'sales' ? 'Создать договор поставки' : 'Просмотр'

const formatSupplyContractLabel = (deal: Deal): string => {
	if (!hasSupplyContract(deal)) {
		return getSupplyContractEmptyLabel()
	}

	const contractNumber = deal.supplyContract.number || deal.sellerOrderNumber || ''
	const contractDate = deal.supplyContract.entityDate || deal.supplyContractDate || ''
	const contractLine = formatDocumentLinkLabel(contractNumber, contractDate)

	if (!hasSpecification(deal)) {
		return contractLine
	}

	const specNumber = normalizeSpecificationNumber(deal.supplyContract.specificationNumber)
	if (!specNumber) {
		return contractLine
	}

	return `${contractLine}\nСпецификация №${specNumber}`
}

const TABLE_LINK_CLASS = 'text-primary-800 hover:text-primary-900 hover:underline underline-offset-2 text-sm font-medium text-wrap cursor-pointer'
const TABLE_ACTION_CLASS = 'deals-table-action'

const isCreateActionLabel = (label: unknown) => /^Создать\b/.test(String(label ?? '').trim())

const renderTableActionButton = (label: string, onClick: () => void) => h(UButton, {
	color: 'primary',
	variant: 'outline',
	size: 'xs',
	label,
	class: `${TABLE_ACTION_CLASS} h-auto max-w-full`,
	ui: {
		base: 'items-center justify-center h-auto py-1 px-2 max-w-full text-xs whitespace-nowrap',
		label: 'deals-table-link-label whitespace-nowrap text-center leading-snug',
	},
	onClick,
})

const renderTableLink = (label: string, onClick: () => void) => h(UButton, {
	color: 'neutral',
	variant: 'link',
	size: 'sm',
	label,
	class: `${TABLE_LINK_CLASS} h-auto max-w-full px-0`,
	ui: {
		base: 'items-start h-auto px-0 py-0.5 max-w-full text-sm',
		label: 'deals-table-link-label hover:underline underline-offset-2 whitespace-normal text-left leading-snug',
	},
	onClick,
})

const renderTableCellControl = (label: unknown, onClick: () => void) => {
	const text = String(label ?? '').trim()
	if (!text) return h('span', { class: 'text-neutral-400' }, '—')
	return isCreateActionLabel(text)
		? renderTableActionButton(text, onClick)
		: renderTableLink(text, onClick)
}

const DEALS_TABLE_UI = {
	root: 'relative overflow-x-auto',
	base: 'w-full table-fixed overflow-clip',
	th: 'px-2 py-2 text-sm text-highlighted text-left rtl:text-right font-semibold whitespace-normal align-bottom [&:has([role=checkbox])]:pe-0',
	td: 'px-2 py-1.5 text-sm text-slate-800 whitespace-normal align-top [&:has([role=checkbox])]:pe-0',
}

const dealsTableUi = computed(() => ({
	...DEALS_TABLE_UI,
	base: dealFilter === 'Услуги'
		? DEALS_TABLE_UI.base
		: `${DEALS_TABLE_UI.base} deals-goods-table`,
}))

const GOODS_COL_WIDTH = {
	deal: '11%',
	party: '15%',
	status: '9%',
	bill: '15%',
	supply: '16%',
	transport: '17%',
	closing: '17%',
} as const

const colWidthMeta = (width: string) => ({
	class: { th: 'align-bottom', td: 'align-top' },
	style: {
		th: { width },
		td: { width },
	},
})

const sortByDealDate = (
	rowA: { original: { date?: string; dealNumber?: string } },
	rowB: { original: { date?: string; dealNumber?: string } },
) => {
	const byDate = String(rowA.original.date || '').localeCompare(String(rowB.original.date || ''))
	if (byDate !== 0) return byDate
	return String(rowA.original.dealNumber || '').localeCompare(String(rowB.original.dealNumber || ''), 'ru', { numeric: true })
}

const renderSortHeader = (label: string) => ({ column }: { column: { getIsSorted: () => false | 'asc' | 'desc'; toggleSorting: (desc?: boolean) => void } }) => {
	const isSorted = column.getIsSorted()
	return h(UButton, {
		color: 'neutral',
		variant: 'ghost',
		size: 'sm',
		label,
		icon: isSorted
			? isSorted === 'asc'
				? 'i-lucide-arrow-up-narrow-wide'
				: 'i-lucide-arrow-down-wide-narrow'
			: 'i-lucide-arrow-up-down',
		class: 'h-auto max-w-full px-0 py-0 text-sm font-semibold text-slate-900',
		ui: {
			base: 'h-auto items-center justify-start gap-1 px-0 py-0',
			label: 'deals-table-link-label whitespace-normal text-left leading-tight',
			leadingIcon: 'size-3.5',
		},
		onClick: () => column.toggleSorting(column.getIsSorted() === 'asc'),
	})
}

const renderDealNumberDateCell = (dealNumber: unknown, date: unknown, onClick: () => void) =>
	h('div', { class: 'flex min-w-0 flex-col items-start gap-0.5' }, [
		h(UButton, {
			color: 'neutral',
			variant: 'link',
			size: 'sm',
			label: `№ ${dealNumber}`,
			class: `${TABLE_LINK_CLASS} h-auto px-0`,
			ui: {
			base: 'h-auto px-0 py-0 text-sm',
			label: 'hover:underline underline-offset-2 whitespace-nowrap',
			},
			onClick,
		}),
		h('span', { class: 'text-sm leading-tight text-slate-600' }, normalizeDate(String(date || ''))),
	])

const renderCompanyCell = (value: unknown) =>
	h('span', { class: 'block break-words leading-snug' }, String(value ?? ''))

const renderSupplyContractButton = (label: string, onClick: () => void) => {
	if (isCreateActionLabel(label)) {
		return renderTableActionButton(label, onClick)
	}
	return h(
		UButton,
		{
			color: 'neutral',
			variant: 'link',
			size: 'sm',
			class: `${TABLE_LINK_CLASS} h-auto max-w-full px-0`,
			ui: {
			base: 'items-start cursor-pointer h-auto px-0 py-0.5 max-w-full',
			label: 'deals-table-link-label hover:underline underline-offset-2 whitespace-normal text-left leading-snug',
			},
			onClick,
		},
		() => h('span', { class: 'hover:underline underline-offset-2 whitespace-pre-line text-left leading-snug cursor-pointer' }, label),
	)
}

type SupplyContractSelectionOption = {
	id: number
	number: string
	date: string
	termsText: string
	supplierDetailsCheck: boolean
	buyerDetailsCheck: boolean
	coverLetterCheck: boolean
}

const supplyContractSelectionOptions = computed<SupplyContractSelectionOption[]>(() => {
	const dealId = selectedSupplyContractDealId.value
	if (!dealId) {
		return []
	}

	const selectedDeal = findDeal(dealId)
	if (!selectedDeal?.buyer?.companyId || !selectedDeal?.seller?.companyId) {
		return []
	}

	const byId = new Map<number, SupplyContractSelectionOption>()
	const buyerCompanyId = selectedDeal.buyer.companyId
	const sellerCompanyId = selectedDeal.seller.companyId

	for (const deal of deals.value ?? []) {
		if (deal.role !== 'seller') continue
		if (deal.buyer.companyId !== buyerCompanyId) continue
		if (deal.seller.companyId !== sellerCompanyId) continue

		const contractId = Number(deal.supplyContract.entityId)
		if (!Number.isFinite(contractId) || contractId <= 0) continue

		if (!byId.has(contractId)) {
			byId.set(contractId, {
				id: contractId,
				number: deal.supplyContract.number || deal.sellerOrderNumber || '',
				date: deal.supplyContract.entityDate || deal.supplyContractDate || deal.date,
				termsText: deal.supplyContract.supplyContractText ?? '',
				supplierDetailsCheck: Boolean(deal.supplyContract.supplierDetailsCheck),
				buyerDetailsCheck: Boolean(deal.supplyContract.buyerDetailsCheck),
				coverLetterCheck: Boolean(deal.supplyContract.coverLetterCheck),
			})
		}
	}

	const checkedContract = checkedSupplyContractEntity.value
	if (checkedContract?.id && !byId.has(checkedContract.id)) {
		byId.set(checkedContract.id, {
			id: checkedContract.id,
			number: checkedContract.number ?? '',
			date: checkedContract.date ?? '',
			termsText: checkedContract.terms_text ?? '',
			supplierDetailsCheck: Boolean(checkedContract.supplier_details_check),
			buyerDetailsCheck: Boolean(checkedContract.buyer_details_check),
			coverLetterCheck: Boolean(checkedContract.cover_letter_check),
		})
	}

	return Array.from(byId.values()).sort((a, b) => (b.date || '').localeCompare(a.date || ''))
})

const supplyContractSelectionItems = computed(() =>
	supplyContractSelectionOptions.value.map((contract) => ({
		label: `№ ${contract.number} от ${normalizeDate(contract.date)}`,
		value: contract.id,
	})),
)

watch(goodsDealsList, () => {
	tablePagination.value = { pageIndex: 0, pageSize: PAGE_SIZE }
  purchasesTable.value = sortDealsNewestFirst(goodsDealsList.value).map(deal => ({
    dealNumber: deal.buyerOrderNumber || '',
    date: deal.date,
    sellerCompany: deal.seller.companyName || '',
    status: deal.status,
    bill: formatBillDocLabel(deal),
    supplyContract: formatSupplyContractLabel(deal),
    transportContract: formatTransportDocLabel(deal),
    closingDocuments: formatClosingDocLabel(deal),
    contract: formatContractCellLabel(deal),
    act: formatActCellLabel(deal),
    accompanyingDocuments: formatAccompanyingCellLabel(deal),
    invoice: formatInvoiceCellLabel(deal),
    othersDocument: formatOthersCellLabel(deal),
  }))
}, { immediate: true, deep: true })

const columnsPurchasesGoodsDeals: TableColumn<any>[] = [
  {
    accessorKey: 'dealNumber',
    header: renderSortHeader('Заказ'),
    sortingFn: sortByDealDate,
    meta: colWidthMeta(GOODS_COL_WIDTH.deal),
    cell: ({ row }) => {
      const dealNumber = String(row.original.dealNumber ?? '')
      const dealId = getDealIdByDealNumber(dealNumber, 'buyer')
      return renderDealNumberDateCell(dealNumber, row.original.date, () => {
        if (dealId != null) {
          router.push({
            path: '/profile/editor',
            query: { dealId: String(dealId), role: 'buyer' },
            hash: '#order'
          })
        }
      })
    }
  },
  {
    accessorKey: 'sellerCompany',
    header: renderSortHeader('Поставщик'),
    meta: colWidthMeta(GOODS_COL_WIDTH.party),
    cell: ({ row }) => renderCompanyCell(row.getValue('sellerCompany'))
  },
  {
    accessorKey: 'status',
    header: renderSortHeader('Состояние'),
    meta: colWidthMeta(GOODS_COL_WIDTH.status),
    cell: ({ row }) => {
      const status = row.getValue('status') as string
      const color = {
        Активная: 'text-emerald-600',
        Завершенная: 'text-slate-600'
      }
      return h('span',
        {
          class: `font-semibold ${color[status as keyof typeof color]}`
        },
        status
      )
    }
  },
  {
    accessorKey: 'bill',
    header: 'Счет',
    meta: colWidthMeta(GOODS_COL_WIDTH.bill),
    cell: ({ row }) => {
      const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
      const deal = dealId ? findDeal(dealId) : undefined
      const label = row.getValue('bill') as string | null
      return renderTz15Cell(
        label,
        () => {
          if (hasBill(deal)) {
            clearBillAwaitingFill(dealId)
            openEditor(dealId, 'buyer', '#bill')
          } else {
            toast.add({ title: 'Счет пока не создан', color: 'warning', icon: 'i-lucide-file-x' })
          }
        },
        () => {},
        undefined,
      )
    }
  },
  {
    accessorKey: 'supplyContract',
    header: 'Договор поставки',
    meta: colWidthMeta(GOODS_COL_WIDTH.supply),
    cell: ({ row }) => {
			const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
			const deal = dealId ? findDeal(dealId) : undefined
			const label = row.getValue('supplyContract') as string
      return renderSupplyContractButton(label, () => {
				if (hasSupplyContract(deal)) {
					openEditor(dealId, 'buyer', '#supplyContract')
				} else {
					toast.add({ title: 'Договор поставки пока не создан', color: 'warning', icon: 'i-lucide-file-x' })
				}
			})
    }
  },
  {
    accessorKey: 'transportContract',
    header: 'Договор перевозки',
    meta: colWidthMeta(GOODS_COL_WIDTH.transport),
    cell: ({ row }) => {
      const dealNumber = String(row.getValue('dealNumber'))
      const dealId = getDealIdByDealNumber(dealNumber, 'buyer')
      const deal = dealId ? findDeal(dealId) : undefined
      const entries = deal
				? buildTransportDocEntries(deal.transportContract ?? null)
				: []
      const title = deal ? formatTransportDocTitle(deal) : ''
			const docLines = entries.map((entry) => ({
				label: entry.label,
				onClick: () =>
					openTransportEditor(dealId, 'buyer', {
						id: entry.id,
						type: entry.type,
					}),
			}))
      return renderTz15Cell(
        null,
        () => openTransportEditor(dealId, 'buyer'),
        () => {},
        [
					{
						label: 'Найти транспорт',
						tone: 'muted',
						onClick: () => openTransportSearch(dealId),
					},
					...docLines,
				],
        undefined,
				undefined,
				title,
      )
    }
  },
  {
    accessorKey: 'closingDocuments',
    header: 'Закрывающие документы',
    meta: colWidthMeta(GOODS_COL_WIDTH.closing),
    cell: ({ row }) => {
      const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
      return renderClosingCell(dealId)
    }
  },
]
////////////////////////////////////////////////////////////

const pickColumnsByAccessor = (
	columns: TableColumn<any>[],
	keys: string[],
): TableColumn<any>[] => {
	const byKey = new Map(
		columns
			.map((column) => {
				const key = (column as { accessorKey?: string }).accessorKey
				return key ? ([key, column] as const) : null
			})
			.filter((entry): entry is readonly [string, TableColumn<any>] => Boolean(entry)),
	)
	return keys.flatMap((key) => {
		const column = byKey.get(key)
		return column ? [column] : []
	})
}

const purchasesContractColumn: TableColumn<any> = {
	accessorKey: 'contract',
	header: 'Договор',
	cell: ({ row }) => {
		const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
		const deal = dealId ? findDeal(dealId) : undefined
		const label = String(row.getValue('contract') ?? '')
		if (!label) {
			return h('span', { class: 'text-neutral-400' }, '—')
		}
		return renderTableCellControl(label, () => {
			if (deal?.contractDate || label !== '—') {
				openEditor(dealId, 'buyer', '#contract')
			}
		})
	},
}

const purchasesActColumn: TableColumn<any> = {
	accessorKey: 'act',
	header: 'Акт',
	cell: ({ row }) => {
		const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
		return renderTableCellControl(row.getValue('act'), () => openEditor(dealId, 'buyer', '#act'))
	},
}

const purchasesInvoiceColumnLegacy: TableColumn<any> = {
	accessorKey: 'invoice',
	header: 'Счет-фактура',
	cell: ({ row }) => {
		const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
		return renderTableCellControl(row.getValue('invoice'), () => openEditor(dealId, 'buyer', '#invoice'))
	},
}

const purchasesOthersColumnLegacy: TableColumn<any> = {
	accessorKey: 'othersDocument',
	header: 'Другие документы',
	cell: ({ row }) => {
		const dealId = getDealIdByDealNumber(row.getValue('dealNumber'), 'buyer')
		return renderTableCellControl(row.getValue('othersDocument'), () => openEditor(dealId, 'buyer', '#othersDocument'))
	},
}

const columnsPurchasesServicesDeals: TableColumn<any>[] = [
	...pickColumnsByAccessor(columnsPurchasesGoodsDeals, [
		'dealNumber',
		'sellerCompany',
		'status',
		'bill',
	]),
	purchasesContractColumn,
	purchasesActColumn,
	purchasesInvoiceColumnLegacy,
	purchasesOthersColumnLegacy,
]

//sales
const editSalesDocument = async (
	documentType: 'order' | 'bill' | 'supplyContract' | 'accompanyingDocuments' | 'invoice' | 'othersDocument' | 'contract' | 'act',
	dealNumber: string,
) => {
	const dealId = getDealIdByDealNumber(dealNumber, 'seller')

	if (!dealId) return

	const hash = editorHashForDocument(documentType)

	if (documentType === 'bill') {
		await startCreateBill(dealNumber)
		return
	}

	if (documentType === 'order') {
		await router.push({
			path: '/profile/editor',
			query: { dealId: dealId.toString(), role: 'seller' },
			hash,
		})
		return
	}

	if (documentType === 'supplyContract') {
		selectedSupplyContractDealId.value = dealId
		const created = await ensureContractEntity()
		if (!created) {
			return
		}

		activeTab.value = '2'
		await router.push({
			path: '/profile/editor',
			query: { dealId: dealId.toString(), role: 'seller' },
			hash,
		})
		loadDealTrigger.value++
		return
	}

	await router.push({
		path: '/profile/editor',
		query: { dealId: dealId.toString(), role: 'seller' },
		hash,
	})
}

const handleSupplyContractCreateClick = async (dealNumber: string) => {
	if (isContractCheckBusy.value || isSupplyContractActionBusy.value) {
		return
	}

	const dealId = getDealIdByDealNumber(dealNumber, 'seller')
	if (!dealId) {
		toast.add({
			title: 'Ошибка',
			description: 'Не удалось определить сделку',
			color: 'error',
		})
		return
	}

	selectedSupplyContractDealId.value = dealId
	selectedSupplyContractDealNumber.value = dealNumber
	isContractCheckBusy.value = true

	try {
		const checkOk = await refreshSupplyContractStatus()
		if (!checkOk) {
			return
		}

		if (checkedSupplyContractEntity.value?.id) {
			selectedSupplyContractEntityId.value = checkedSupplyContractEntity.value.id
			isSupplyContractChoiceModalOpen.value = true
			return
		}

		supplyContractType.value = 'supplyContract'
		await editSalesDocument('supplyContract', dealNumber)
	} finally {
		isContractCheckBusy.value = false
	}
}

const handleSupplyContractSelectionChange = (value: unknown) => {
	const numericValue = Number(value)
	selectedSupplyContractEntityId.value =
		Number.isFinite(numericValue) && numericValue > 0 ? numericValue : undefined
}

const handleOpenSupplyContractSelection = () => {
	if (!supplyContractSelectionOptions.value.length) {
		toast.add({
			title: 'Договоры не найдены',
			description: 'Не удалось получить список договоров с этим покупателем',
			color: 'warning',
		})
		return
	}

	selectedSupplyContractEntityId.value = supplyContractSelectionOptions.value[0]?.id
	isSupplyContractChoiceModalOpen.value = false
	isSupplyContractSelectionModalOpen.value = true
}

const handleCancelSupplyContractSelection = () => {
	if (isSupplyContractActionBusy.value) {
		return
	}
	isSupplyContractSelectionModalOpen.value = false
}

const syncSelectedContractAndSpecificationToDeal = (
	deal: Deal,
	contract: SupplyContractSelectionOption,
	spec: SpecificationEntityResponse,
) => {
	deal.supplyContract.entityId = contract.id
	deal.supplyContract.number = contract.number
	deal.supplyContract.entityDate = contract.date
	deal.supplyContract.supplyContractText = contract.termsText
	deal.supplyContract.supplierDetailsCheck = contract.supplierDetailsCheck
	deal.supplyContract.buyerDetailsCheck = contract.buyerDetailsCheck
	deal.supplyContract.coverLetterCheck = contract.coverLetterCheck
	deal.supplyContract.specificationEntityId = spec.id
	deal.supplyContract.specificationNumber = normalizeSpecificationNumber(spec.spec_number)
	deal.supplyContract.specificationDate = spec.spec_date
	deal.supplyContractDate = contract.date
}

const handleCreateSpecificationForSelectedContract = async () => {
	const dealId = selectedSupplyContractDealId.value
	const contractId = selectedSupplyContractEntityId.value

	if (!dealId || !contractId) {
		toast.add({
			title: 'Ошибка',
			description: 'Выберите договор для создания спецификации',
			color: 'error',
		})
		return
	}

	const selectedContract = supplyContractSelectionOptions.value.find((item) => item.id === contractId)
	if (!selectedContract) {
		toast.add({
			title: 'Ошибка',
			description: 'Не удалось найти выбранный договор',
			color: 'error',
		})
		return
	}

	isSupplyContractActionBusy.value = true
	try {
		const spec = await purchasesApi.createSupplySpecification(contractId)
		if (!spec) {
			toast.add({
				title: 'Ошибка',
				description: 'Не удалось создать спецификацию',
				color: 'error',
			})
			return
		}

		await purchasesApi.bindSupplySpecificationToDeal(dealId, spec.id)

		const deal = findDeal(dealId)
		if (deal) {
			syncSelectedContractAndSpecificationToDeal(deal, selectedContract, spec)
		}

		supplyContractType.value = 'specification'
		isSupplyContractChoiceModalOpen.value = false
		isSupplyContractSelectionModalOpen.value = false
		await router.push({
			path: '/profile/editor',
			query: {
				dealId: String(dealId),
				role: 'seller',
			},
			hash: '#supplyContract',
		})
	} catch {
		toast.add({
			title: 'Ошибка',
			description: 'Не удалось создать спецификацию по выбранному договору',
			color: 'error',
		})
	} finally {
		isSupplyContractActionBusy.value = false
	}
}

const handleCreateNewSupplyContractFromChoice = async () => {
	const dealNumber = selectedSupplyContractDealNumber.value
	if (!dealNumber) {
		toast.add({
			title: 'Ошибка',
			description: 'Не удалось определить номер сделки',
			color: 'error',
		})
		return
	}

	isSupplyContractActionBusy.value = true
	try {
		supplyContractType.value = 'supplyContract'
		isSupplyContractChoiceModalOpen.value = false
		await editSalesDocument('supplyContract', dealNumber)
	} finally {
		isSupplyContractActionBusy.value = false
	}
}

const handleSupplyDocumentCreateClick = (dealNumber: string) => {
	selectedSupplyContractDealNumber.value = dealNumber
	supplyDocTypeRadio.value = 'supplyContract'
	isSupplyDocTypeModalOpen.value = true
}

const handleSupplyDocTypeConfirm = async () => {
	const dealNumber = selectedSupplyContractDealNumber.value
	if (!dealNumber) return
	isSupplyDocTypeModalOpen.value = false
	if (supplyDocTypeRadio.value === 'supplyContract') {
		await handleSupplyContractCreateClick(dealNumber)
		return
	}
	const dealId = getDealIdByDealNumber(dealNumber, 'seller')
	const deal = dealId ? findDeal(dealId) : undefined
	if (!hasSupplyContract(deal)) {
		toast.add({
			title: 'В заказе нет выбранных Договоров поставки',
			color: 'warning',
		})
		return
	}
	selectedSupplyContractDealId.value = dealId ?? null
	handleOpenSupplyContractSelection()
}

const handleTransportDocumentCreateClick = (dealNumber: string) => {
	openTransportDocumentTypeSelect(dealNumber)
}

const closingDialog = ref<InstanceType<typeof CreateClosingDocumentDialog>>()
const openClosing = (id: number, kind: ClosingType) => {
	activeTab.value = '3'
	void router.push(closingLocation(id, type === 'sales' ? 'seller' : 'buyer', kind))
}

const renderClosingCell = (id?: number) => {
	if (!id) return '—'
	return renderTz15DocCell({
		UButton,
		showCreate: type === 'sales',
		onCreate: () => closingDialog.value?.open(id),
		extraLines: closingEntries(findDeal(id)?.closingDocuments).map(doc => ({
			label: doc.name,
			onClick: () => openClosing(id, doc.type),
		})),
	})
}

const renderTz15Cell = (
	docLabel: string | null,
	onView: () => void,
	onCreate: () => void,
	extraLines?: { label: string; onClick: () => void; tone?: 'muted' | 'default' }[],
	docLabels?: string[],
	createLabel?: string,
	docTitle?: string | null,
) => renderTz15DocCell({
	UButton,
	docLabel,
	docLabels,
	docTitle,
	onView,
	onCreate,
	showCreate: type === 'sales',
	createLabel,
	extraLines,
})

const columnsSalesGoodsDeals: TableColumn<any>[] = [
  {
    accessorKey: 'dealNumber',
    header: renderSortHeader('Заказ'),
    sortingFn: sortByDealDate,
    meta: colWidthMeta(GOODS_COL_WIDTH.deal),
    cell: ({ row }) => {
      const dealNumber = String(row.original.dealNumber ?? '')
      return renderDealNumberDateCell(dealNumber, row.original.date, () => {
        editSalesDocument('order', dealNumber)
      })
    }
  },
  {
    accessorKey: 'buyerCompany',
    header: renderSortHeader('Покупатель'),
    meta: colWidthMeta(GOODS_COL_WIDTH.party),
    cell: ({ row }) => renderCompanyCell(row.getValue('buyerCompany')),
  },
  {
    accessorKey: 'status',
    header: renderSortHeader('Состояние'),
    meta: colWidthMeta(GOODS_COL_WIDTH.status),
    cell: ({ row }) => {
      const status = row.getValue('status') as string
      const color = {
        Активная: 'text-emerald-600',
        Завершенная: 'text-slate-600'
      }
      return h('span',
        {
          class: `font-semibold ${color[status as keyof typeof color]}`
        },
        status
      )
    }
  },
  {
    accessorKey: 'bill',
    header: 'Счет',
    meta: colWidthMeta(GOODS_COL_WIDTH.bill),
    cell: ({ row }) => {
			const dealNumber = String(row.getValue('dealNumber'))
			const dealId = getDealIdByDealNumber(dealNumber, 'seller')
			const label = row.getValue('bill') as string | null
      return renderTz15Cell(
        label,
        () => {
          clearBillAwaitingFill(dealId)
          openEditor(dealId, 'seller', '#bill')
        },
        () => { void startCreateBill(dealNumber) },
      )
    }
  },
  {
    accessorKey: 'supplyContract',
    header: 'Договор поставки',
    meta: colWidthMeta(GOODS_COL_WIDTH.supply),
    cell: ({ row }) => {
			const dealNumber = String(row.getValue('dealNumber'))
			const dealId = getDealIdByDealNumber(dealNumber, 'seller')
			const label = String(row.getValue('supplyContract') ?? '')
			const docLabel = label && label !== 'Создать договор поставки' ? label : null
      return renderTz15Cell(
        docLabel,
        () => openEditor(dealId, 'seller', '#supplyContract'),
        () => { void handleSupplyDocumentCreateClick(dealNumber) },
      )
    }
  },
  {
    accessorKey: 'transportContract',
    header: 'Договор перевозки',
    meta: colWidthMeta(GOODS_COL_WIDTH.transport),
    cell: ({ row }) => {
      const dealNumber = String(row.getValue('dealNumber'))
      const dealId = getDealIdByDealNumber(dealNumber, 'seller')
      const deal = dealId ? findDeal(dealId) : undefined
      const entries = deal
				? buildTransportDocEntries(deal.transportContract ?? null)
				: []
      const title = deal ? formatTransportDocTitle(deal) : ''
			const docLines = entries.map((entry) => ({
				label: entry.label,
				onClick: () =>
					openTransportEditor(dealId, 'seller', {
						id: entry.id,
						type: entry.type,
					}),
			}))
      return renderTz15Cell(
        null,
        () => openTransportEditor(dealId, 'seller'),
        () => { handleTransportDocumentCreateClick(dealNumber) },
        [
					{
						label: 'Найти транспорт',
						tone: 'muted',
						onClick: () => openTransportSearch(dealId),
					},
					...docLines,
				],
        undefined,
				'Создать док. перевозки',
				title,
      )
    }
  },
  {
    accessorKey: 'closingDocuments',
    header: 'Закрывающие документы',
    meta: colWidthMeta(GOODS_COL_WIDTH.closing),
    cell: ({ row }) => {
      const dealNumber = String(row.getValue('dealNumber'))
      const dealId = getDealIdByDealNumber(dealNumber, 'seller')
      return renderClosingCell(dealId)
    }
  },
]

const salesContractColumnLegacy: TableColumn<any> = {
    accessorKey: 'contract',
    header: 'Договор',
    cell: ({ row }) => {
			const dealNumber = String(row.getValue('dealNumber'))
			const dealId = getDealIdByDealNumber(dealNumber, 'seller')
			const deal = dealId ? findDeal(dealId) : undefined
			const label = String(row.getValue('contract') ?? '')
			if (!label) {
				return h('span', { class: 'text-neutral-400' }, '—')
			}
      return renderTableCellControl(label, () => {
						if (deal?.contractDate) {
							openEditor(dealId, 'seller', '#contract')
						}
          })
    }
  }

const salesInvoiceColumnLegacy: TableColumn<any> = {
    accessorKey: 'invoice',
    header: 'Счет-фактура',
    cell: ({ row }) => {
      return renderTableCellControl(row.getValue('invoice'), () => {
            editSalesDocument('invoice', row.getValue('dealNumber'))
          })
    }
  }

const salesOthersColumnLegacy: TableColumn<any> = {
    accessorKey: 'othersDocument',
    header: 'Другие документы',
    cell: ({ row }) => {
      return renderTableCellControl(row.getValue('othersDocument'), () => {
            editSalesDocument('othersDocument', row.getValue('dealNumber'))
          })
    }
  }

const salesBillColumnLegacy: TableColumn<any> = {
  accessorKey: 'bill',
  header: 'Счет',
  cell: ({ row }) => {
    const dealNumber = String(row.getValue('dealNumber'))
    return renderTableCellControl(row.getValue('bill') || 'Создать счет', () => {
        const label = String(row.getValue('bill') ?? '')
        if (!label) {
          void startCreateBill(dealNumber)
          return
        }
        const dealId = getDealIdByDealNumber(dealNumber, 'seller')
        clearBillAwaitingFill(dealId)
        openEditor(dealId, 'seller', '#bill')
      })
  },
}

const salesActColumn: TableColumn<any> = {
	accessorKey: 'act',
	header: 'Акт',
	cell: ({ row }) => {
		const dealNumber = String(row.getValue('dealNumber'))
		return renderTableCellControl(row.getValue('act'), () => {
				void editSalesDocument('act', dealNumber)
			})
	},
}

const columnsSalesServicesDeals: TableColumn<any>[] = [
	...pickColumnsByAccessor(columnsSalesGoodsDeals, [
		'dealNumber',
		'buyerCompany',
		'status',
	]),
	salesBillColumnLegacy,
	salesContractColumnLegacy,
	salesActColumn,
	salesInvoiceColumnLegacy,
	salesOthersColumnLegacy,
]

const activeTableColumns = computed(() => {
	if (type === 'purchases') {
		return dealFilter === 'Услуги' ? columnsPurchasesServicesDeals : columnsPurchasesGoodsDeals
	}
	return dealFilter === 'Услуги' ? columnsSalesServicesDeals : columnsSalesGoodsDeals
})

watch(goodsDealsList, () => {
	tablePagination.value = { pageIndex: 0, pageSize: PAGE_SIZE }
  salesTable.value = sortDealsNewestFirst(goodsDealsList.value).map(deal => ({
    dealNumber: deal.sellerOrderNumber || '',
    date: deal.date,
    buyerCompany: deal.buyer.companyName || '',
    status: deal.status,
    bill: formatBillDocLabel(deal),
    supplyContract: formatSupplyContractLabel(deal),
    transportContract: formatTransportDocLabel(deal),
    closingDocuments: formatClosingDocLabel(deal),
    contract: formatContractCellLabel(deal),
    act: formatActCellLabel(deal),
    accompanyingDocuments: formatAccompanyingCellLabel(deal),
    invoice: formatInvoiceCellLabel(deal),
    othersDocument: formatOthersCellLabel(deal),
  }))
}, { immediate: true, deep: true })
</script>

<style scoped>
/* Nuxt UI вешает width только на td; при table-fixed ширину колонки задаёт th. */
:deep(table.deals-goods-table th:nth-child(1)),
:deep(table.deals-goods-table td:nth-child(1)) { width: 11%; }
:deep(table.deals-goods-table th:nth-child(2)),
:deep(table.deals-goods-table td:nth-child(2)) { width: 15%; }
:deep(table.deals-goods-table th:nth-child(3)),
:deep(table.deals-goods-table td:nth-child(3)) { width: 9%; }
:deep(table.deals-goods-table th:nth-child(4)),
:deep(table.deals-goods-table td:nth-child(4)) { width: 15%; }
:deep(table.deals-goods-table th:nth-child(5)),
:deep(table.deals-goods-table td:nth-child(5)) { width: 16%; }
:deep(table.deals-goods-table th:nth-child(6)),
:deep(table.deals-goods-table td:nth-child(6)) { width: 17%; }
:deep(table.deals-goods-table th:nth-child(7)),
:deep(table.deals-goods-table td:nth-child(7)) { width: 17%; }

:deep(.deals-table-link-label) {
	overflow: visible !important;
	text-overflow: unset;
	word-break: normal;
	overflow-wrap: normal;
}
</style>