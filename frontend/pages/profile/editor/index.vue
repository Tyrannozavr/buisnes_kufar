<template>
	<div>
		<div
			v-if="!isEditorReady"
			class="flex min-h-[50vh] flex-col items-center justify-center gap-3 text-neutral-500"
		>
			<UIcon
				v-if="dealLoadPending || !clientReady"
				name="i-lucide-loader-circle"
				class="size-10 animate-spin text-emerald-600"
			/>
			<p v-if="dealLoadPending || !clientReady">Загрузка сделки…</p>
			<p v-else-if="dealLoadFailed" class="text-center text-amber-700">
				Не удалось загрузить сделку. Проверьте ссылку или обновите страницу.
			</p>
		</div>

		<template v-else>
		<DocumentFullscreenShell v-slot="{ isFullscreen: documentFullscreen }">
		<nav
			v-show="!documentFullscreen"
			class="mb-3 flex w-full flex-wrap gap-1 rounded-lg bg-elevated p-1 print:hidden"
			aria-label="Документы сделки"
		>
			<button
				v-for="item in items"
				:key="item.value"
				type="button"
				:disabled="item.disabled"
				:title="item.disabled && item.disabledReason ? item.disabledReason : undefined"
				:aria-current="activeTab === item.value ? 'page' : undefined"
				class="editor-doc-tab"
				@click="onTabClick(item)"
			>
				{{ item.label }}
			</button>
		</nav>

		<div class="flex gap-2" :class="documentFullscreen ? 'min-h-0 flex-1' : ''">
			<div
				ref="editorDocPane"
				class="editor-doc-pane min-w-0 flex-1 overflow-x-auto"
				:class="documentFullscreen ? 'overflow-auto' : ''"
			>
				<div
					v-if="canExpand"
					class="mb-2 flex justify-end print:hidden"
					data-no-print
				>
					<DocumentFullscreenButton />
				</div>
				<template v-if="activeTab === '0'">
					<div id="order">
						<A4Page>
							<Order />
						</A4Page>
					</div>
				</template>

				<template v-if="activeTab === '1'">
					<div id="bill">
						<A4Page v-if="hasBill">
							<Bill />
						</A4Page>
						<div
							v-else
							class="flex min-h-[420px] w-[210mm] max-w-full flex-col items-center justify-center gap-4 rounded-lg border border-dashed border-neutral-300 bg-neutral-50 p-8 text-center"
						>
							<p class="text-neutral-600 max-w-md">
								Счёт для этой сделки ещё не создан.
							</p>
							<UButton
								v-if="!isBuyerRole"
								label="Создать счет"
								icon="i-lucide-file-plus"
								color="primary"
								size="lg"
								:loading="isCreateBillBusy"
								:disabled="isCreateBillBusy"
								@click="onCreateBillFromTab"
							/>
							<p v-else class="text-sm text-neutral-500">
								Дождитесь, пока поставщик создаст счёт.
							</p>
						</div>
					</div>
				</template>

				<template v-if="activeTab === '2'">
					<A4Page>
						<SupplyContract />
					</A4Page>
				</template>

				<section v-if="activeTab === '3'" id="closingDocuments" class="space-y-4">
					<p v-if="!selectedClosing" class="text-muted">Закрывающий документ ещё не создан.</p>
					<UpdEditor v-else-if="selectedClosing.type === 'UPD'"
						:key="`${dealId}:${selectedClosing.number}`" :deal-id="dealId" />
					<div v-else class="rounded-lg border border-default p-6">
						<h2 class="font-medium">{{ selectedClosing.name }}</h2>
						<p v-if="!isBuyerRole" class="mt-2 text-muted">Бланк этого документа пока недоступен.</p>
					</div>
				</section>

				<template v-if="activeTab === '4'">
					<A4Page>
						<div class="flex min-h-[320px] flex-col items-center justify-center gap-3 p-8 text-center text-neutral-500">
							<p>Счёт-фактура ещё не создана.</p>
							<p class="text-sm">Раздел в разработке.</p>
						</div>
					</A4Page>
				</template>

				<template v-if="activeTab === '5'">
					<A4Page>
						<CarriageApplication
							v-if="String(route.query.transportDocType || '') === 'carriage_application'"
						/>
						<CarriageOrder
							v-else-if="String(route.query.transportDocType || '') === 'carriage_order'"
						/>
						<ExpeditionContract
							v-else-if="
								String(route.query.transportDocType || '') === 'expedition_contract' ||
								String(route.query.transportDocType || '') === 'transport_expedition'
							"
						/>
						<StrictExpeditionBlank
							v-else-if="String(route.query.transportDocType || '') === 'forwarder_assignment'"
							doc-type="forwarder_assignment"
						/>
						<StrictExpeditionBlank
							v-else-if="String(route.query.transportDocType || '') === 'forwarder_receipt'"
							doc-type="forwarder_receipt"
						/>
						<StrictExpeditionBlank
							v-else-if="String(route.query.transportDocType || '') === 'warehouse_receipt'"
							doc-type="warehouse_receipt"
						/>
						<CarriageContract v-else />
					</A4Page>
				</template>

				<template v-if="activeTab === '6'">
					<A4Page>
						<div class="flex min-h-[320px] flex-col items-center justify-center gap-3 p-8 text-center text-neutral-500">
							<p>Акт ещё не создан.</p>
							<p class="text-sm">Раздел в разработке.</p>
						</div>
					</A4Page>
				</template>

				<template v-if="activeTab === '7'">
					<A4Page>
						<div class="flex min-h-[320px] flex-col items-center justify-center gap-3 p-8 text-center text-neutral-500">
							<p>Другие документы — в разработке.</p>
						</div>
					</A4Page>
				</template>
			</div>

			<aside
				v-if="showEditorMenu"
				ref="editorMenuPanel"
				class="editor-menu-panel relative shrink-0 print:hidden"
				:class="editorMenuCollapsed ? 'w-10' : 'w-92'"
				@transitionend="onEditorMenuTransitionEnd"
			>
				<div class="sticky flex flex-col gap-2" :class="documentFullscreen ? 'top-2' : 'top-26'">
					<UTooltip
						v-if="editorMenuCollapsed"
						text="Показать панель"
					>
						<UButton
							class="print:hidden self-center size-8 justify-center p-0"
							color="neutral"
							variant="soft"
							size="sm"
							icon="i-lucide-chevron-left"
							aria-label="Показать панель"
							:aria-expanded="false"
							@click="toggleEditorMenu"
						/>
					</UTooltip>
					<div v-show="!editorMenuCollapsed">
						<EditorMenu>
							<template #toggle>
								<UTooltip text="Свернуть панель">
									<UButton
										class="print:hidden size-8 justify-center p-0"
										color="neutral"
										variant="soft"
										size="sm"
										icon="i-lucide-chevron-right"
										aria-label="Свернуть панель"
										:aria-expanded="true"
										@click="toggleEditorMenu"
									/>
								</UTooltip>
							</template>
						</EditorMenu>
					</div>
				</div>
			</aside>
		</div>

		<CreateBillFromSalesDialogs />
		</DocumentFullscreenShell>
		</template>
	</div>
</template>

<script setup lang="ts">
import Bill from '~/components/templates/Bill/Bill.vue'
import SupplyContract from '~/components/templates/SupplyContract/SupplyContract.vue'
import CarriageContract from '~/components/templates/CarriageContract/CarriageContract.vue'
import CarriageApplication from '~/components/templates/CarriageApplication/CarriageApplication.vue'
import CarriageOrder from '~/components/templates/CarriageOrder/CarriageOrder.vue'
import ExpeditionContract from '~/components/templates/ExpeditionContract/ExpeditionContract.vue'
import StrictExpeditionBlank from '~/components/templates/StrictExpedition/StrictExpeditionBlank.vue'
import Order from '~/components/templates/Order.vue'
import UpdEditor from '~/components/upd/UpdEditor.vue'
import { closingEntries } from '~/utils/closingDocuments'
import EditorMenu from '~/components/EditorMenu/index.vue'
import CreateBillFromSalesDialogs from '~/components/EditorMenu/CreateBillFromSalesDialogs.vue'
import { Editor } from '~/constants/keys'
import A4Page from '~/components/ui/A4-page.vue'
import DocumentFullscreenShell from '~/components/ui/DocumentFullscreenShell.vue'
import DocumentFullscreenButton from '~/components/ui/DocumentFullscreenButton.vue'
import { useDeals } from '~/composables/useDeals'
import { useDocumentContextStore } from '~/stores/documentContext'
import { useCreateBillFromSales } from '~/composables/useCreateBillFromSales'
import { dealSide, isDealBuyer } from '~/permissions'
import { useRouter } from 'vue-router'
import {
	HASH_TO_TAB,
	TAB_TO_HASH,
	tabFromRoute,
	type EditorTabId,
} from '~/utils/editorNavigation'

definePageMeta({
	layout: 'profile',
})

const route = useRoute()
const router = useRouter()

const parseDealId = (): number => {
	const raw = route.query.dealId
	const id = Number(Array.isArray(raw) ? raw[0] : raw)
	return Number.isFinite(id) && id > 0 ? id : 0
}

const dealId = computed(() => parseDealId())
const dealLoadPending = ref(true)
const dealLoadFailed = ref(false)
/** Hash есть только в браузере: до onMounted не показываем вкладку «Заказ» по умолчанию. */
const clientReady = ref(false)
const isEditorReady = computed(
	() => clientReady.value && !dealLoadPending.value && !dealLoadFailed.value,
)

const routeHash = (): string => {
	if (import.meta.client && typeof window !== 'undefined' && window.location.hash) {
		return window.location.hash
	}
	return route.hash
}

const resolveLocationTab = (): EditorTabId => {
	// SPA: route.hash. Full reload: window.hash (на SSR hash пустой).
	if (import.meta.client && typeof window !== 'undefined') {
		const win = HASH_TO_TAB[window.location.hash]
		if (win) return win
	}
	// Документ перевозки всегда на вкладке «Договор», даже если hash ещё не подхватился.
	if (route.query.transportDocType || route.query.transportDocId) {
		return '5'
	}
	return tabFromRoute(route.hash, route.query.tab) ?? '0'
}

const activeTab = useTypedState(Editor.ACTIVE_TAB, () => resolveLocationTab())
// Клиентская гидрация: SSR не видит hash → useState мог прийти как «0».
if (import.meta.client) {
	activeTab.value = resolveLocationTab()
}

const isDisabled = useTypedState(Editor.IS_DISABLED, () => ref(true))
const { isFullscreen: documentFullscreen, canExpand } = useDocumentFullscreen()
const loadDealTrigger = useTypedState(Editor.LOAD_DEAL_TRIGGER, () => ref(0))

useTypedState(Editor.OPEN_SAVE_CHANGES, () => ref(0))
const { ensureDealLoaded, findDeal, refreshDealFromServer } = useDeals()
const documentContext = useDocumentContextStore()
const { startCreateBillByDealId, isBusy: isCreateBillBusy } = useCreateBillFromSales()

const currentTabId = () => String(activeTab.value ?? '') as EditorTabId

const loadEditorDeal = async (id: number): Promise<void> => {
	dealLoadPending.value = true
	dealLoadFailed.value = false
	if (!id) {
		dealLoadFailed.value = true
		dealLoadPending.value = false
		return
	}
	const ok = await ensureDealLoaded(id)
	if (ok) {
		const loaded = findDeal(id)
		const side = dealSide(loaded)
		if (side && route.query.role !== side) {
			await router.replace({
				query: { ...route.query, role: side },
				hash: routeHash(),
			})
		}
		try {
			await documentContext.load(id, { force: true })
		} catch (error) {
			console.error('document context:', error)
		}
	}
	dealLoadFailed.value = !ok
	dealLoadPending.value = false
	if (ok) {
		loadDealTrigger.value++
	}
}

await loadEditorDeal(parseDealId())

watch(dealId, (id) => {
	void loadEditorDeal(id)
})

/** Режим просмотра при смене сделки/вкладки. billEdit=1 — явное редактирование счёта (продавец). */
watch(
	() => [route.query.dealId, route.query.role, route.hash, route.query.billEdit],
	() => {
		if (route.query.billEdit === '1') {
			isDisabled.value = false
			loadDealTrigger.value++
			const query = { ...route.query }
			delete query.billEdit
			router.replace({ query, hash: routeHash() })
			return
		}
		isDisabled.value = true
	},
	{ immediate: true },
)

/** §3.3: покупатель редактирует только вкладку «Заказ»; счёт/договор — просмотр */
const currentDeal = computed(() => findDeal(dealId.value))
const isBuyerRole = computed(() => isDealBuyer(currentDeal.value))

watch([isDisabled, activeTab], ([disabled, tab]) => {
	if (!isBuyerRole.value || disabled) return
	if (tab !== '0') {
		isDisabled.value = true
	}
})

const closingDocs = computed(() => closingEntries(currentDeal.value?.closingDocuments))
const selectedClosing = computed(() => route.query.closingType
	? closingDocs.value.find(doc => doc.type === route.query.closingType)
	: closingDocs.value[0])
provideOrderPrices(currentDeal)
const hasBill = computed(() =>
	Boolean(currentDeal.value?.billDate || currentDeal.value?.bill?.number),
)

/** Пустая вкладка «Счет» без меню — только кнопка создания. Вкладка «Договор» (§2) — с меню. */
const showEditorMenu = computed(() => {
	if (activeTab.value === '1' && !hasBill.value) return false
	if (activeTab.value === '3') return selectedClosing.value?.type === 'UPD'
	return true
})

const editorMenuCollapsed = ref(false)
const menuCollapsedBeforeFullscreen = ref(false)
const editorDocPane = ref<HTMLElement>()
const editorMenuPanel = ref<HTMLElement>()
let editorFitObserver: ResizeObserver | undefined
let editorFitMutations: MutationObserver | undefined
let editorFitTimer: ReturnType<typeof setTimeout> | undefined

const updateEditorFit = () => {
	const pane = editorDocPane.value
	if (!pane) return
	const page = pane.querySelector('.upd-paper, .a4-page_container, .editor > .content > .page') as HTMLElement | null
	if (!page) {
		pane.style.setProperty('--editor-fit', '1')
		return
	}
	const previous = page.style.zoom
	page.style.zoom = '1'
	pane.style.setProperty('--editor-fit', '1')
	const naturalWidth = Math.max(page.getBoundingClientRect().width, page.offsetWidth, 1)
	page.style.zoom = previous
	if (pane.clientWidth <= 0) {
		pane.style.setProperty('--editor-fit', '1')
		return
	}
	const gutter = 8
	let next = Math.max(0.4, pane.clientWidth / (naturalWidth + gutter))
	pane.style.setProperty('--editor-fit', String(Number(next.toFixed(3))))
	const scroller = (page.closest('.overflow-auto, .overflow-x-auto') as HTMLElement | null) || pane
	if (scroller.scrollWidth > scroller.clientWidth + 1) {
		next = Math.max(0.4, next * (scroller.clientWidth / scroller.scrollWidth))
		pane.style.setProperty('--editor-fit', String(Number(next.toFixed(3))))
	}
}

const scheduleEditorFit = () => {
	updateEditorFit()
	if (editorFitTimer) clearTimeout(editorFitTimer)
	editorFitTimer = setTimeout(() => updateEditorFit(), 240)
}

const onEditorMenuTransitionEnd = (event: TransitionEvent) => {
	if (event.target !== editorMenuPanel.value) return
	if (event.propertyName && event.propertyName !== 'width') return
	updateEditorFit()
}

const startEditorFit = () => {
	editorFitObserver?.disconnect()
	editorFitMutations?.disconnect()
	if (!editorDocPane.value || typeof ResizeObserver === 'undefined') return
	editorFitObserver = new ResizeObserver(() => updateEditorFit())
	editorFitObserver.observe(editorDocPane.value)
	if (editorMenuPanel.value) editorFitObserver.observe(editorMenuPanel.value)
	if (editorDocPane.value.parentElement) editorFitObserver.observe(editorDocPane.value.parentElement)
	if (typeof MutationObserver !== 'undefined') {
		editorFitMutations = new MutationObserver(() => updateEditorFit())
		editorFitMutations.observe(editorDocPane.value, { childList: true, subtree: true })
	}
	scheduleEditorFit()
}
const toggleEditorMenu = () => {
	editorMenuCollapsed.value = !editorMenuCollapsed.value
	void nextTick(() => scheduleEditorFit())
}

watch(
	() => documentFullscreen.value,
	(open) => {
		if (open) {
			menuCollapsedBeforeFullscreen.value = editorMenuCollapsed.value
			editorMenuCollapsed.value = true
			return
		}
		editorMenuCollapsed.value = menuCollapsedBeforeFullscreen.value
	},
)

const billTabDisabledForBuyer = computed(() => isBuyerRole.value && !hasBill.value)

const billTabDisabledReason = computed(() => {
	if (!billTabDisabledForBuyer.value) return ''
	return 'Счёт ещё не создан. Вкладка откроется после того, как поставщик создаст счёт.'
})

const items = computed(() => [
	{
		label: 'Заказ',
		value: '0' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
	{
		label: 'Счет',
		value: '1' as EditorTabId,
		disabled: billTabDisabledForBuyer.value,
		disabledReason: billTabDisabledReason.value,
	},
	{
		label: 'Договор поставки',
		value: '2' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
	{
		label: 'Закрывающие документы',
		value: '3' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
	{
		label: 'Счет-фактура',
		value: '4' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
	{
		label: 'Договор',
		value: '5' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
	{
		label: 'Акт',
		value: '6' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
	{
		label: 'Другие документы',
		value: '7' as EditorTabId,
		disabled: false,
		disabledReason: '',
	},
])

const onTabClick = (item: { value: EditorTabId; disabled: boolean }) => {
	if (item.disabled) return
	activeTab.value = item.value
}

const onCreateBillFromTab = async () => {
	await startCreateBillByDealId(dealId.value)
}

/** Пока пишем URL — не реагировать на промежуточный hash. */
const syncingTabToRoute = ref(false)
const tabRouteSyncEnabled = ref(false)

const routeTabQuery = (): string | undefined => {
	const tab = route.query.tab
	return Array.isArray(tab) ? tab[0] : tab
}

const applyTabFromLocation = () => {
	const tab = resolveLocationTab()
	if (String(activeTab.value) !== tab) {
		activeTab.value = tab
	}
}

watch(
	() =>
		[
			route.hash,
			route.query.tab,
			route.query.transportDocType,
			route.query.transportDocId,
		] as const,
	() => {
		if (syncingTabToRoute.value) return
		applyTabFromLocation()
	},
	{ immediate: true },
)

const writeTabToRoute = async (tab: EditorTabId) => {
	const hash = TAB_TO_HASH[tab]
	const tabQuery = tab === '0' ? 'order' : tab === '1' ? 'bill' : undefined
	const nextQuery = { ...route.query } as Record<string, string>
	if (tabQuery) {
		nextQuery.tab = tabQuery
	} else {
		delete nextQuery.tab
	}
	const currentTabQuery = routeTabQuery()
	const locHash =
		import.meta.client && typeof window !== 'undefined'
			? window.location.hash
			: route.hash
	if (!hash || (locHash === hash && currentTabQuery === nextQuery.tab)) {
		return
	}
	syncingTabToRoute.value = true
	try {
		await router.replace({ query: nextQuery, hash })
		await nextTick()
	} finally {
		syncingTabToRoute.value = false
	}
}

/** До любой записи в URL — забрать вкладку из hash (побеждает stale useState). */
onBeforeMount(() => {
	activeTab.value = resolveLocationTab()
})

const isEditorPrintHotkey = (event: KeyboardEvent) => {
	if (event.repeat || event.altKey) return false
	if (!(event.ctrlKey || event.metaKey)) return false
	return event.code === 'KeyP' || event.key.toLowerCase() === 'p'
}

const onEditorPrintHotkey = (event: KeyboardEvent) => {
	if (!isEditorPrintHotkey(event)) return
	event.preventDefault()
	event.stopPropagation()
	if (!showEditorMenu.value) {
		useToast().add({
			title: 'Нечего печатать',
			description: 'Сначала откройте документ сделки',
			color: 'warning',
		})
		return
	}
	window.dispatchEvent(new Event('editor:print'))
}

onMounted(async () => {
	activeTab.value = resolveLocationTab()
	clientReady.value = true
	tabRouteSyncEnabled.value = true
	editorMenuCollapsed.value = false
	window.addEventListener('keydown', onEditorPrintHotkey, true)
	await writeTabToRoute(currentTabId())
	await nextTick()
	startEditorFit()
})

onBeforeUnmount(() => {
	window.removeEventListener('keydown', onEditorPrintHotkey, true)
	editorFitObserver?.disconnect()
	editorFitMutations?.disconnect()
	if (editorFitTimer) clearTimeout(editorFitTimer)
})

watch(
	[() => activeTab.value, () => editorMenuCollapsed.value, () => documentFullscreen.value, isEditorReady],
	async () => {
		await nextTick()
		startEditorFit()
		scheduleEditorFit()
	},
)

watch(
	() => activeTab.value,
	async (tab: EditorTabId) => {
		if (!tabRouteSyncEnabled.value) return
		await writeTabToRoute(tab)
	},
)

watch(
	() => activeTab.value,
	async (tab: EditorTabId) => {
		if (tab !== '3' || !dealId.value) return
		await refreshDealFromServer(dealId.value)
		loadDealTrigger.value++
	},
)
</script>

<style scoped>
/* Active style via aria-current: Vue patches aria reliably, but full :class string
   can desync from DOM (vnode correct, el.className stale) when switching tabs. */
.editor-doc-tab {
	border-radius: 0.375rem;
	padding: 0.375rem 0.75rem;
	font-size: 0.875rem;
	line-height: 1.25rem;
	font-weight: 500;
	color: var(--ui-text-muted);
	transition: color 0.15s ease, background-color 0.15s ease;
}
.editor-doc-tab:hover:not(:disabled):not([aria-current='page']) {
	color: var(--ui-text);
}
.editor-doc-tab:disabled {
	cursor: not-allowed;
	opacity: 0.4;
}
.editor-doc-tab[aria-current='page'] {
	background-color: var(--ui-bg-inverted);
	color: var(--ui-text-inverted);
	box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05);
}

.editor-menu-panel {
	transition: width 0.2s ease;
}
</style>
