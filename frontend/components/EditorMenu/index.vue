<template>
	<div>
		<UCard variant="subtle" class="top-26">
			<div
				v-if="activeTab === '4' || activeTab === '6' || activeTab === '7'"
				class="flex items-center gap-2"
			>
				<div v-if="$slots.toggle" class="shrink-0 print:hidden">
					<slot name="toggle" />
				</div>
				<p class="flex-1 text-center text-sm text-neutral-500">
					Раздел в разработке.
				</p>
			</div>
			<div v-else class="flex flex-col gap-5">
			<div v-if="canRespondToChanges" class="flex flex-col justify-between gap-5">
				<p class="text-sm text-neutral-500 text-center px-1">
					Слева — предложенная версия. Изменения в <strong>заказе</strong> (позиции, сумма, комментарий)
					выделяются цветом на бланке «Заказ».
				</p>
				<p
					v-if="billTypeChangeSummary || billDateChangeSummary"
					class="text-sm text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-3 py-2 text-center"
				>
					<span v-if="billTypeChangeSummary">{{ billTypeChangeSummary }}</span>
					<span v-if="billDateChangeSummary">
						<br v-if="billTypeChangeSummary" />
						{{ billDateChangeSummary }}
					</span>
					<br />
					<span class="text-xs text-amber-700">Смотрите также вкладку «Счет» — изменения выделены жёлтым.</span>
				</p>
				<p
					v-else-if="!hasOrderVisualDiff"
					class="text-sm text-neutral-600 bg-neutral-100 rounded-md px-3 py-2 text-center"
				>
					В позициях заказа отличий нет. Контрагент сохранил новую версию сделки
					(часто — правки счёта или других полей). Примите или отклоните версию.
				</p>
				<p v-if="changeReview?.diff?.items?.length" class="text-xs text-neutral-400 text-center px-1">
					<span class="inline-block w-3 h-3 bg-amber-200 border border-amber-300 align-middle mr-1" />
					изменено
					<span class="inline-block w-3 h-3 bg-green-100 border border-green-300 align-middle mx-1" />
					добавлено
					<span class="inline-block w-3 h-3 bg-red-100 border border-red-300 align-middle mx-1" />
					удалено
				</p>
				<p class="text-xs text-neutral-500 text-center px-1">
					Сканы документа (фото/PDF) — в блоке «Фото/Сканы» ниже, отдельно от согласования заказа.
				</p>
				<div class="flex w-full items-center gap-2">
					<div v-if="$slots.toggle" class="shrink-0 print:hidden">
						<slot name="toggle" />
					</div>
					<UButton
						label="Принять изменения"
						icon="i-lucide-check"
						color="success"
						variant="solid"
						class="min-w-0 flex-1 justify-center"
						:loading="changeReviewActionLoading"
						@click="confirm()"
					/>
				</div>
				<UButton
					label="Отклонить изменения"
					icon="i-lucide-x"
					color="error"
					variant="soft"
					class="w-full justify-center"
					:loading="changeReviewActionLoading"
					@click="reject()"
				/>
			</div>

			<div v-else class="flex flex-col justify-between gap-5">
				<div
					v-if="!isHiddenForBuyer || $slots.toggle"
					class="flex w-full items-center gap-2"
				>
					<div v-if="$slots.toggle" class="shrink-0 print:hidden">
						<slot name="toggle" />
					</div>
					<InsertButtons v-if="!isHiddenForBuyer" class="min-w-0 flex-1" />
				</div>

				<div v-if="!isHiddenForBuyer && isDisabled" class="flex flex-col gap-2">
					<UTooltip
						:text="tooltipEdit"
						:disabled="!tooltipEdit || isStrictExpeditionTab"
					>
						<span
							class="block w-full"
							:class="{ 'cursor-not-allowed': tooltipEdit && !isStrictExpeditionTab }"
						>
							<UButton
								:disabled="isStrictExpeditionTab ? false : !isDisabled"
								@click="editButton()"
								label="Редактировать"
								icon="i-lucide-file-pen"
								color="primary"
								size="lg"
								class="w-full justify-center"
							/>
						</span>
					</UTooltip>
				</div>

				<div v-if="!isHiddenForBuyer && !isDisabled" class="flex flex-col gap-2">
					<UButton
						label="Сохранить изменения"
						icon="i-lucide-save"
						size="xl"
						color="primary"
						class="w-full justify-center"
						@click="requestSaveChanges"
					/>
					<UButton
						label="Отменить изменения"
						size="lg"
						class="w-full justify-center"
						color="neutral"
						variant="subtle"
						:disabled="isDisabled"
						@click="cancelDocumentEdit()"
					/>
				</div>

				<OrderPricePicker v-if="activeTab === '0' && canPickPriceList" />

				<div v-if="activeTab === '0' && !isBuyerRole">
					<OrderMenu :inDevelopment />
				</div>

				<div v-if="activeTab === '1'">
					<BillMenu :hiddenForBuyer="isHiddenForBuyer" />
				</div>

				<div v-if="activeTab === '2' && !isHiddenForBuyer">
					<SupplyContractMenu />
				</div>

				<div v-if="activeTab === '3'">
					<UpdMenu section="actions" />
				</div>

				<div v-if="activeTab === '5' && !isHiddenForBuyer">
					<CarriageApplicationMenu
						v-if="String(route.query.transportDocType || '') === 'carriage_application'"
					/>
					<CarriageOrderMenu
						v-else-if="String(route.query.transportDocType || '') === 'carriage_order'"
					/>
					<ExpeditionContractMenu
						v-else-if="
							String(route.query.transportDocType || '') === 'expedition_contract' ||
							String(route.query.transportDocType || '') === 'transport_expedition'
						"
					/>
					<StrictExpeditionMenu
						v-else-if="String(route.query.transportDocType || '') === 'forwarder_assignment'"
						doc-type="forwarder_assignment"
					/>
					<StrictExpeditionMenu
						v-else-if="String(route.query.transportDocType || '') === 'forwarder_receipt'"
						doc-type="forwarder_receipt"
					/>
					<StrictExpeditionMenu
						v-else-if="String(route.query.transportDocType || '') === 'warehouse_receipt'"
						doc-type="warehouse_receipt"
					/>
					<CarriageContractMenu v-else />
				</div>

				<div class="flex flex-row justify-between gap-1 w-full">
					<UCollapsible class="gap-3">
						<UButton
							@click="(clearInput(), searchInCurrentDocument(activeTab))"
							label="Поиск"
							icon="i-lucide-search"
							color="neutral"
							variant="subtle"
							class="p-1 h-10 text-sm"
						/>

						<template #content>
							<div class="mt-4 w-79 absolute flex flex-col gap-2">
								<input
									type="text"
									name="search"
									v-model="inputValue"
									@input="searchInCurrentDocument(activeTab)"
									@keydown="handleSearchKeydown"
									placeholder="Поиск по документу…"
									class="border-emerald-500 border-2 rounded w-full leading-[1.75] px-2 text-lg"
									autocomplete="off"
									aria-label="Поиск по документу"
								/>
								<div
									v-if="matchTotal > 0"
									class="flex items-center justify-between gap-2 text-sm text-neutral-600 dark:text-neutral-400"
								>
									<div class="flex items-center gap-1">
										<UButton
											type="button"
											icon="i-lucide-chevron-up"
											size="xs"
											variant="soft"
											color="neutral"
											class="p-1 min-w-8"
											aria-label="Предыдущее вхождение"
											@click="goToPreviousMatch"
										/>
										<UButton
											type="button"
											icon="i-lucide-chevron-down"
											size="xs"
											variant="soft"
											color="neutral"
											class="p-1 min-w-8"
											aria-label="Следующее вхождение"
											@click="goToNextMatch"
										/>
									</div>
									<span class="tabular-nums font-medium" aria-live="polite">
										{{ matchCurrent }} / {{ matchTotal }}
									</span>
								</div>
								<p class="text-xs text-neutral-500 dark:text-neutral-500">
									Enter — далее, Shift+Enter — назад
								</p>
							</div>
							<div class="h-24"></div>
						</template>
					</UCollapsible>

					<UTooltip :text="tooltipPreviewExport" :disabled="!tooltipPreviewExport">
						<span class="inline-block" :class="{ 'cursor-not-allowed': tooltipPreviewExport }">
							<UButton
								label="Печать"
								@click="printCurrentDocument(activeTab)"
								icon="i-lucide-printer"
								color="neutral"
								variant="subtle"
								class="p-1 w-[97px] h-10 text-sm"
								:disabled="!isDisabled"
							/>
						</span>
					</UTooltip>
					<UTooltip :text="tooltipPreviewExport" :disabled="!tooltipPreviewExport">
						<span class="inline-block" :class="{ 'cursor-not-allowed': tooltipPreviewExport }">
							<UButton
								label="DOC"
								@click="handleDownloadCurrentDocx(activeTab)"
								icon="i-lucide-dock"
								color="neutral"
								variant="subtle"
								class="p-1 w-[81px] h-10 text-sm"
								:loading="isDocxDownloading"
								:disabled="!isDisabled || isDocxDownloading"
							/>
						</span>
					</UTooltip>
					<UTooltip :text="tooltipPreviewExport" :disabled="!tooltipPreviewExport">
						<span class="inline-block" :class="{ 'cursor-not-allowed': tooltipPreviewExport }">
							<UButton
								label="PDF"
								@click="handleDownloadCurrentPdf(activeTab)"
								icon="i-lucide-dock"
								color="neutral"
								variant="subtle"
								class="p-1 w-[77px] h-10 text-sm"
								:loading="isPdfDownloading"
								:disabled="!isDisabled || isPdfDownloading"
							/>
						</span>
					</UTooltip>
				</div>

				<div v-if="!isHiddenForBuyer && activeTab !== '3'" class="flex flex-col gap-2">
					<div class="flex gap-2">
						<UButton
							label="Удалить данные"
							icon="lucide:remove-formatting"
							color="neutral"
							variant="subtle"
							class="w-1/2"
							@click="clearCurrentForm(activeTab)"
						/>

						<UModal
							v-if="!isBuyerRole"
							v-model:open="modalIsOpen"
							title="Вы уверены, что хотите удалить сделку?"
							description="Удаление сделки приведет к удалению всех данных у вас и у контрагента"
						>
							<UButton
								label="Удалить сделку"
								icon="i-lucide-file-x"
								color="neutral"
								variant="subtle"
								class="w-1/2"
							/>

							<template #footer>
								<UButton
									label="Удалить сделку"
									icon="i-lucide-file-x"
									color="neutral"
									variant="subtle"
									class="w-1/2"
									@click="(removeCurrentDeal(), (modalIsOpen = false))"
								/>
								<UButton
									label="Отмена"
									icon="i-lucide-x"
									color="neutral"
									variant="subtle"
									class="w-1/2"
									@click="modalIsOpen = false"
								/>
							</template>
						</UModal>
					</div>
				</div>

			</div>

			<!-- Сканы видны всегда (в т.ч. при согласовании изменений заказа у контрагента) -->
			<DealDocumentScans
				v-if="activeTab === '0' || activeTab === '1' || activeTab === '2' || activeTab === '5'"
				:deal-id="dealIdForReview"
				:document-type="scansDocumentType"
				:read-only="isBuyerRole || canRespondToChanges"
				:edit-enabled="true"
			/>
			<UpdMenu v-if="activeTab === '3'" section="scans" />

			<p
				v-if="pendingReviewHint && !canRespondToChanges"
				class="px-0.5 text-[11px] font-normal leading-snug text-neutral-400 dark:text-neutral-500"
			>
				Изменения отправлены контрагенту. Ожидайте ответа.
			</p>
			</div>
		</UCard>
	</div>
	<UModal v-model:open="modalIsOpenSaveChanges" title="Данные будут изменены. Продолжить?">
		<template #body class="flex flex-row justify-between gap-2">
			<div class="flex flex-row justify-between gap-2">
			<UButton label="Отмена" icon="i-lucide-x" color="neutral" variant="subtle" class="w-1/2" @click="modalIsOpenSaveChanges = false" />
			<UButton
				label="Продолжить"
				icon="i-lucide-check"
				color="success"
				variant="subtle"
				class="w-1/2"
				@click="confirmSaveAndNotify"
			/>
			</div>
		</template>
	</UModal>
</template>

<script setup lang="ts">
import SupplyContractMenu from "./SupplyContractMenu.vue"
import CarriageContractMenu from "./CarriageContractMenu.vue"
import CarriageApplicationMenu from "./CarriageApplicationMenu.vue"
import CarriageOrderMenu from "./CarriageOrderMenu.vue"
import ExpeditionContractMenu from "./ExpeditionContractMenu.vue"
import StrictExpeditionMenu from "./StrictExpeditionMenu.vue"
import InsertButtons from "./InsertButtons.vue"
import OrderPricePicker from "./OrderPricePicker.vue"
import OrderMenu from "./OrderMenu.vue"
import BillMenu from "./BillMenu.vue"
import DealDocumentScans from "./DealDocumentScans.vue"
import UpdMenu from "./UpdMenu.vue"
import { useCarriageContractBlank } from "~/composables/useCarriageContractBlank"
import { useCarriageApplicationBlank } from "~/composables/useCarriageApplicationBlank"
import { useCarriageOrderBlank } from "~/composables/useCarriageOrderBlank"
import { useExpeditionContractBlank } from "~/composables/useExpeditionContractBlank"
import { useStrictExpeditionBlank } from "~/composables/useStrictExpeditionBlank"
import { isStrictExpeditionType } from "~/utils/strictExpeditionDefaults"
import { useDocxGenerator } from "~/composables/useDocxGenerator"
import { usePdfGenerator } from "~/composables/usePdfGenerator"
import { useSearch } from "~/composables/useSearch"
import { Editor, TemplateElement } from "~/constants/keys"
import {
	useClearState,
	useRemoveDealState
} from "~/composables/useStates"
import { useSaveDeals } from "~/composables/useSaveDeals"
import { useRoute } from "vue-router"
import {
	getCounterpartData,
	sendMessageToCounterpart
} from "~/utils/counterpart"
import type { CounterpartData } from "~/utils/counterpart"
import { useDeals } from "~/composables/useDeals"
import { canEditSellerDocuments, canSelectOrderPriceList, dealSide, isDealBuyer } from "~/permissions"
import {
	useAcceptDealChangesQuery,
	useRejectDealChangesQuery,
} from "~/queries/purchases"
import { useQuery } from "@pinia/colada"
import { QueryKeys } from "~/constants/queryKeys"
import { usePurchasesApi } from "~/api/purchases"
import { normalizeDate } from "~/utils/normalize"

const modalIsOpen = ref(false)
const route = useRoute()
const router = useRouter()
const activeTab = useTypedState(Editor.ACTIVE_TAB)
const orderElement = useTypedState(TemplateElement.ORDER)
const billElement = useTypedState(TemplateElement.BILL)
const supplyContractPreviewElement = useTypedState(Editor.SUPPLY_CONTRACT_PREVIEW_ELEMENT)
const isDisabled = useTypedState(Editor.IS_DISABLED, () => ref(true))
const billType = useTypedState(Editor.BILL_TYPE)
const loadDealTrigger = useTypedState(Editor.LOAD_DEAL_TRIGGER, () => ref(0))
const openSaveChanges = useTypedState(Editor.OPEN_SAVE_CHANGES, () => ref(0))
const documentEditRequest = useTypedState(Editor.DOCUMENT_EDIT_REQUEST, () => ref(0))
const {
	save: saveUpd,
	revert: revertUpd,
	exportFile: exportUpdFile,
} = useUpdBlank()
const orderChangeDiff = useTypedState(Editor.ORDER_CHANGE_DIFF, () => ref(null))
const { createNewDealVersion, refreshDealFromServer, findDeal } = useDeals()
const currentDeal = computed(() => findDeal(Number(route.query.dealId)))
const canPickPriceList = computed(() => canSelectOrderPriceList(currentDeal.value))

const transportDocType = computed(() => String(route.query.transportDocType || ""))

const scansDocumentType = computed(() => {
	if (activeTab.value === "0") return "order" as const
	if (activeTab.value === "2") return "supply_contract" as const
	if (activeTab.value === "5") {
		if (transportDocType.value === "carriage_application") {
			return "carriage_application" as const
		}
		if (transportDocType.value === "carriage_order") {
			return "carriage_order" as const
		}
		if (
			transportDocType.value === "expedition_contract" ||
			transportDocType.value === "transport_expedition"
		) {
			return "expedition_contract" as const
		}
		if (isStrictExpeditionType(transportDocType.value)) {
			return transportDocType.value
		}
		return "contract" as const
	}
	const selected = billType.value as { value?: string } | null | undefined
	const sub = selected?.value ?? "bill"
	if (sub === "bill-contract") return "bill_contract" as const
	if (sub === "bill-offer") return "bill_offer" as const
	return "bill" as const
})

const isCarriageApplicationTab = computed(
	() => activeTab.value === "5" && transportDocType.value === "carriage_application",
)
const isCarriageOrderTab = computed(
	() => activeTab.value === "5" && transportDocType.value === "carriage_order",
)
const isExpeditionContractTab = computed(
	() =>
		activeTab.value === "5" &&
		(transportDocType.value === "expedition_contract" ||
			transportDocType.value === "transport_expedition"),
)
const isStrictExpeditionTab = computed(
	() => activeTab.value === "5" && isStrictExpeditionType(transportDocType.value),
)

const {
	saveDocument: saveCarriageContract,
	resetBlank: resetCarriageContract,
} = useCarriageContractBlank()

const {
	saveDocument: saveCarriageApplication,
	resetBlank: resetCarriageApplication,
} = useCarriageApplicationBlank()

const {
	saveDocument: saveCarriageOrder,
	resetBlank: resetCarriageOrder,
} = useCarriageOrderBlank()

const {
	saveDocument: saveExpeditionContract,
	resetBlank: resetExpeditionContract,
} = useExpeditionContractBlank()

const {
	saveDocument: saveStrictExpedition,
	resetBlank: resetStrictExpedition,
	openDialog: openStrictExpeditionDialog,
} = useStrictExpeditionBlank()

const inDevelopment = () => {
	const toast = useToast()
	toast.add({
		title: "Кнопка находится в разработке...",
		icon: "i-lucide-git-compare"
	})
}

/** §3.3: покупатель редактирует только заказ; счёт/договор — просмотр */
const isBuyerRole = computed(() => isDealBuyer(currentDeal.value))

const tooltipEdit = computed(() => {
	if (isBuyerRole.value && activeTab.value !== "0") return ""
	if (isStrictExpeditionTab.value) {
		return "Откроет форму полей бланка (строгий бланк без жёлтых полей на А4)"
	}
	if (!isDisabled.value) return "Режим редактирования уже включён — поля формы активны"
	return ""
})

const tooltipPreviewExport = computed(() => {
	if (isHiddenForBuyer.value) return ""
	if (!isDisabled.value) {
		return "Печать и экспорт доступны в режиме просмотра. Сохраните изменения или нажмите «Отменить изменения»."
	}
	return ""
})

//DOCX / PDF — сделка: docxtpl; бланки перевозки: payload_json → python-docx (+ Gotenberg)
const {
	downloadDealGeneratedDocx,
	downloadDealGeneratedPdf,
	downloadTransportDocumentDocx,
	downloadTransportDocumentPdf,
} = useDocxGenerator()
const isDocxDownloading = ref(false)
const isPdfDownloading = ref(false)

/** Сохранить бланк перевозки перед DOC/PDF — экспорт читает payload с API. */
const persistTransportBlankBeforeExport = async (): Promise<number | null> => {
	const documentId = Number(route.query.transportDocId)
	if (!documentId || Number.isNaN(documentId)) {
		useToast().add({ title: "Документ перевозки не выбран", color: "error" })
		return null
	}
	const silent = { silent: true as const }
	const ok = isCarriageApplicationTab.value
		? await saveCarriageApplication(silent)
		: isCarriageOrderTab.value
			? await saveCarriageOrder(silent)
			: isExpeditionContractTab.value
				? await saveExpeditionContract(silent)
				: isStrictExpeditionTab.value
					? await saveStrictExpedition(silent)
					: await saveCarriageContract(silent)
	return ok ? documentId : null
}

const handleDownloadCurrentDocx = async (tab: string): Promise<void> => {
	if (isDocxDownloading.value) return
	isDocxDownloading.value = true
	try {
		if (tab === "5") {
			const documentId = await persistTransportBlankBeforeExport()
			if (!documentId) return
			const type = String(route.query.transportDocType || "carriage_contract")
			await downloadTransportDocumentDocx(
				documentId,
				`${type}-${documentId}.docx`,
			)
			return
		}
		const dealId = Number(route.query.dealId)
		if (!dealId || Number.isNaN(dealId)) {
			useToast().add({ title: "Не выбрана сделка", color: "error" })
			return
		}
		if (tab === "0") {
			await downloadDealGeneratedDocx(dealId, "order")
			return
		}
		if (tab === "1") {
			const selected = billType.value as { value?: string } | null | undefined
			const sub = selected?.value ?? "bill"
			const variant =
				sub === "bill-contract"
					? "bill-contract"
					: sub === "bill-offer"
						? "bill-offer"
						: "bill"
			await downloadDealGeneratedDocx(dealId, variant)
			return
		}
		if (tab === "2") {
			if (!(await persistDealBeforeExport())) return
			await downloadDealGeneratedDocx(dealId, "supply-contract")
			return
		}
		if (tab === "3") {
			await exportUpdFile("docx")
		}
	} catch (e) {
		console.error(e)
		useToast().add({
			title: "Не удалось скачать документ",
			color: "error",
		})
	} finally {
		isDocxDownloading.value = false
	}
}

const handleDownloadCurrentPdf = async (tab: string): Promise<void> => {
	if (isPdfDownloading.value) return
	isPdfDownloading.value = true
	try {
		if (tab === "5") {
			const documentId = await persistTransportBlankBeforeExport()
			if (!documentId) return
			const type = String(route.query.transportDocType || "carriage_contract")
			await downloadTransportDocumentPdf(
				documentId,
				`${type}-${documentId}.pdf`,
			)
			return
		}
		const dealId = Number(route.query.dealId)
		if (!dealId || Number.isNaN(dealId)) {
			useToast().add({ title: "Не выбрана сделка", color: "error" })
			return
		}
		if (tab === "0") {
			await downloadDealGeneratedPdf(dealId, "order")
			return
		}
		if (tab === "1") {
			const selected = billType.value as { value?: string } | null | undefined
			const sub = selected?.value ?? "bill"
			const variant =
				sub === "bill-contract"
					? "bill-contract"
					: sub === "bill-offer"
						? "bill-offer"
						: "bill"
			await downloadDealGeneratedPdf(dealId, variant)
			return
		}
		if (tab === "2") {
			if (!(await persistDealBeforeExport())) return
			await downloadDealGeneratedPdf(dealId, "supply-contract")
			return
		}
		if (tab === "3") {
			await exportUpdFile("pdf")
		}
	} catch (e) {
		console.error(e)
		useToast().add({
			title: "Не удалось скачать PDF (нужен Gotenberg и GOTENBERG_URL на бэкенде)",
			color: "error",
		})
	} finally {
		isPdfDownloading.value = false
	}
}

// Print: innerHTML не содержит .value у input/textarea — без replaceTextareasAndInputs в печати пустые поля и placeholder
const { printDocument, replaceTextareasAndInputs } = usePdfGenerator()

const resolvePrintRoot = (tab: string): HTMLElement | null => {
	if (tab === "0") return orderElement.value
	if (tab === "1") return billElement.value
	if (tab === "2") return supplyContractPreviewElement.value
	if (tab === "3") return document.getElementById("closingDocuments") as HTMLElement | null
	if (tab === "5") {
		// Живой бланк §2 / §3 / §4 — не через useState(HTMLElement), а напрямую из DOM
		return (
			(document.getElementById("carriageApplication") as HTMLElement | null) ||
			(document.getElementById("carriageOrder") as HTMLElement | null) ||
			(document.getElementById("expeditionContract") as HTMLElement | null) ||
			(document.getElementById("strictExpedition-forwarder_assignment") as HTMLElement | null) ||
			(document.getElementById("strictExpedition-forwarder_receipt") as HTMLElement | null) ||
			(document.getElementById("strictExpedition-warehouse_receipt") as HTMLElement | null) ||
			(document.getElementById("carriageContract") as HTMLElement | null) ||
			supplyContractPreviewElement.value
		)
	}
	return null
}

const printCurrentDocument = (tab: string) => {
	if (!isDisabled.value) {
		useToast().add({
			title: tooltipPreviewExport.value || "Печать доступна в режиме просмотра",
			color: "warning",
		})
		return
	}
	if (tab === "3") {
		void exportUpdFile("print")
		return
	}
	const root = resolvePrintRoot(String(tab ?? ""))
	if (!root) {
		useToast().add({
			title: "Нечего печатать",
			description: "Бланк договора ещё не загружен",
			color: "warning",
		})
		return
	}
	const cloneWithText = replaceTextareasAndInputs(root)
	const isA4Document = tab === "0" || tab === "1" || tab === "5"
	printDocument(cloneWithText, {
		hidePageChrome: tab === "2" || tab === "5",
		pageMargins: isA4Document ? "10mm" : undefined,
	})
}

//Search (как Ctrl+F: вхождения, счётчик, вперёд/назад, Enter / Shift+Enter)
const {
	searchInDocument,
	goToNextMatch,
	goToPreviousMatch,
	handleSearchKeydown,
	matchTotal,
	matchCurrent,
} = useSearch()
const inputValue: Ref<string> = ref("")

const clearInput = () => {
	inputValue.value = ""
}

const searchInCurrentDocument = (tab: string) => {
	const root = resolvePrintRoot(String(tab ?? ""))
	if (!root) {
		return
	}
	searchInDocument(root, inputValue.value)
}

watch(
	() => activeTab.value,
	() => {
		if (inputValue.value.trim()) {
			searchInCurrentDocument(String(activeTab.value ?? "0"))
		}
	}
)

//Button edit
const editButton = () => {
	if (isHiddenForBuyer.value) return
	// Строгие бланки: на А4 нет жёлтых input — правим через диалог полей
	if (isStrictExpeditionTab.value) {
		isDisabled.value = true
		openStrictExpeditionDialog()
		return
	}
	isDisabled.value = !isDisabled.value
}

const cancelDocumentEdit = () => {
	if (activeTab.value === "3") {
		revertUpd()
		return
	}
	editButton()
}

const requestSaveChanges = () => {
	if (activeTab.value === "3") {
		void saveUpd()
		return
	}
	modalIsOpenSaveChanges.value = true
}

watch(documentEditRequest, (next, prev) => {
	if (next > (prev ?? 0)) editButton()
})

//Button clearForm
const { applyClearState } = useClearState()

const clearCurrentForm = (tab: string) => {
	if (tab === "5") {
		if (isCarriageApplicationTab.value) resetCarriageApplication()
		else if (isCarriageOrderTab.value) resetCarriageOrder()
		else if (isExpeditionContractTab.value) resetExpeditionContract()
		else if (isStrictExpeditionTab.value) resetStrictExpedition()
		else resetCarriageContract()
		return
	}
	applyClearState()
}

//Button removeCurrentDeal
const { removeDeal } = useRemoveDealState()

const removeCurrentDeal = () => {
		removeDeal()
}

// save button
const { startSave } = useSaveDeals()
const modalIsOpenSaveChanges = ref(false)

watch(openSaveChanges, (next, prev) => {
	if (next > (prev ?? 0) && !isDisabled.value && !isHiddenForBuyer.value) {
		modalIsOpenSaveChanges.value = true
	}
})

/** Сохранить сделку на сервер перед DOC/PDF — экспорт читает данные из API, не с экрана. */
const persistDealBeforeExport = async (): Promise<boolean> => {
	const dealId = Number(route.query.dealId)
	if (!dealId || Number.isNaN(dealId) || !canEditSellerDocuments(currentDeal.value)) {
		return true
	}
	try {
		await startSave()
		await createNewDealVersion(dealId)
		await refreshDealFromServer(dealId)
		loadDealTrigger.value++
		return true
	} catch (err) {
		console.error("persistDealBeforeExport:", err)
		useToast().add({
			title: "Не удалось сохранить перед экспортом",
			description: "Сначала нажмите «Сохранить изменения»",
			color: "error",
		})
		return false
	}
}


/** Актуально после refresh сделки — не снимок на момент mount (иначе POST /chats → 404). */
const counterpartData = computed(() =>
	getCounterpartData(
		Number(route.query.dealId),
		dealSide(currentDeal.value) ?? "",
	),
)

const saveDealVersion = async (): Promise<void> => {
	const dealId = Number(route.query.dealId)
	await startSave()
	await createNewDealVersion(dealId)
	const ok = await refreshDealFromServer(dealId)
	if (ok) {
		loadDealTrigger.value++
	}
	editButton()
}

const confirmSaveAndNotify = async (): Promise<void> => {
	modalIsOpenSaveChanges.value = false
	const dealId = Number(route.query.dealId)
	const role = dealSide(currentDeal.value) ?? "buyer"

	try {
		if (activeTab.value === "5") {
			const ok = isCarriageApplicationTab.value
				? await saveCarriageApplication()
				: isCarriageOrderTab.value
					? await saveCarriageOrder()
					: isExpeditionContractTab.value
						? await saveExpeditionContract()
						: isStrictExpeditionTab.value
							? await saveStrictExpedition()
							: await saveCarriageContract()
			if (!ok) return
			isDisabled.value = true
			return
		}
		await saveDealVersion()
	} catch (err) {
		console.error("Ошибка при сохранении версии сделки:", err)
		useToast().add({
			title: "Не удалось сохранить изменения сделки",
			color: "error",
		})
		return
	}

	// После refreshDealFromServer — свежий buyer/seller.companyId
	const counterpart = getCounterpartData(dealId, role)
	if (!counterpart?.companyId) {
		useToast().add({
			title: "Изменения сохранены",
			description: "Контрагент для чата не найден — уведомление не отправлено",
			color: "warning",
		})
		return
	}

	try {
		await sendMessageToCounterpart(dealId, role, counterpart)
		useToast().add({
			title: "Изменения сохранены и отправлены контрагенту",
			color: "success",
		})
		void refetchChangeReview()
	} catch (err) {
		console.error("Ошибка при отправке сообщения контрагенту:", err)
		const detail =
			(err as { data?: { detail?: string } })?.data?.detail
			|| (err as Error)?.message
			|| ""
		const noUserOnPlatform =
			/нет пользователя на платформе|No user found for company/i.test(detail)
		useToast().add({
			title: noUserOnPlatform
				? "Изменения сохранены"
				: "Изменения сохранены, но уведомление в чат не отправлено",
			description: noUserOnPlatform
				? "У контрагента нет аккаунта на платформе — уведомление в чат пропущено"
				: (detail || "Проверьте чат / перезагрузите сделку (F5) и повторите"),
			color: noUserOnPlatform ? "success" : "warning",
		})
	}
}

// cancel button — ранее переключал «последняя закупка/продажа»; §1.3 убрано

// Согласование изменений заказа — по API, не только по query confirmation=
const dealIdForReview = computed(() => Number(route.query.dealId) || 0)

const { data: changeReview, refetch: refetchChangeReview } = useQuery({
	key: () => [QueryKeys.DEAL_CHANGE_REVIEW, dealIdForReview.value],
	query: () => usePurchasesApi().getDealChangeReview(dealIdForReview.value),
	enabled: () => dealIdForReview.value > 0,
})

const canRespondToChanges = computed(() => changeReview.value?.can_respond === true)

const BILL_TYPE_LABELS: Record<string, string> = {
	bill: 'Счет на оплату',
	'bill-contract': 'Счет-договор',
	'bill-offer': 'Счет-оферта',
}

const billTypeChangeSummary = computed(() => {
	const diff = changeReview.value?.diff
	if (!diff?.bill_document_type_changed) return ''
	const before = BILL_TYPE_LABELS[diff.bill_document_type_before ?? 'bill']
		?? diff.bill_document_type_before
	const after = BILL_TYPE_LABELS[diff.bill_document_type_after ?? 'bill']
		?? diff.bill_document_type_after
	return `Изменён тип счёта: «${before}» → «${after}».`
})

const billDateChangeSummary = computed(() => {
	const diff = changeReview.value?.diff
	if (!diff?.bill_date_changed) return ''
	const before = normalizeDate(diff.bill_date_before || '') || '—'
	const after = normalizeDate(diff.bill_date_after || '') || '—'
	return `Изменена дата счёта: «${before}» → «${after}».`
})

const hasOrderVisualDiff = computed(() => {
	const diff = changeReview.value?.diff
	if (!diff) return false
	return Boolean(
		diff.items?.length
		|| diff.comments_changed
		|| diff.total_amount_changed
		|| diff.bill_date_changed
		|| diff.bill_document_type_changed,
	)
})

const isHiddenForBuyer = computed(() => {
	if (!isBuyerRole.value) return false
	if (canRespondToChanges.value) return true
	return activeTab.value !== "0"
})

/** Предложенная версия уже в бланке (diff + Принять/Отклонить справа) — отдельная модалка «Обновить данные» не нужна. */

const pendingReviewHint = computed(
	() =>
		Boolean(changeReview.value?.has_pending_changes && changeReview.value?.is_proposer)
)

let changeReviewPollTimer: ReturnType<typeof setInterval> | null = null

watch(dealIdForReview, (id) => {
	if (id > 0) {
		void refetchChangeReview()
	}
})

const onEditorPrintRequest = () => {
	printCurrentDocument(String(activeTab.value ?? ""))
}

onMounted(() => {
	changeReviewPollTimer = setInterval(() => {
		if (dealIdForReview.value > 0) {
			void refetchChangeReview()
		}
	}, 15000)
	window.addEventListener("editor:print", onEditorPrintRequest)
})

onUnmounted(() => {
	if (changeReviewPollTimer) {
		clearInterval(changeReviewPollTimer)
	}
	window.removeEventListener("editor:print", onEditorPrintRequest)
})

/** При pending-изменениях подтягиваем latest-версию с API в форму заказа. */
const lastSyncedReviewKey = ref("")

watch(
	() => changeReview.value,
	async (review) => {
		const dealId = dealIdForReview.value
		if (!dealId || !review) return

		orderChangeDiff.value =
			review.has_pending_changes && review.diff ? review.diff : null

		const reviewKey = `${review.has_pending_changes}:${review.version}`
		if (reviewKey === lastSyncedReviewKey.value) return

		const wasPending = lastSyncedReviewKey.value.startsWith("true:")
		const shouldSync = review.has_pending_changes || wasPending
		lastSyncedReviewKey.value = reviewKey

		if (!shouldSync) return

		const ok = await refreshDealFromServer(dealId)
		if (ok) {
			loadDealTrigger.value++
		}
	},
	{ immediate: true },
)

const { acceptDealChangesAsync } = useAcceptDealChangesQuery()
const { rejectDealChangesAsync } = useRejectDealChangesQuery()
const changeReviewActionLoading = ref(false)

const confirm = async () => {
	const dealId = Number(route.query.dealId)
	const role = dealSide(currentDeal.value) ?? "buyer"
	if (!dealId) return

	changeReviewActionLoading.value = true
	try {
		await acceptDealChangesAsync(dealId)
		loadDealTrigger.value++
		await refetchChangeReview()
		const counterpart = counterpartData.value
		if (counterpart?.companyId) {
			await sendMessageToCounterpart(dealId, role, counterpart, true)
		}
		useToast().add({
			title: "Изменения приняты",
			color: "success",
		})
	} catch (err) {
		console.error("Ошибка при принятии изменений:", err)
		useToast().add({
			title: "Не удалось принять изменения",
			color: "error",
		})
	} finally {
		changeReviewActionLoading.value = false
		if (route.query.confirmation === "true") {
			const { confirmation: _removed, ...restQuery } = route.query
			router.replace({ query: restQuery })
		}
	}
}

const reject = async () => {
	const dealId = Number(route.query.dealId)
	const role = dealSide(currentDeal.value) ?? "buyer"
	if (!dealId) return

	changeReviewActionLoading.value = true
	try {
		await rejectDealChangesAsync(dealId)
		await refreshDealFromServer(dealId)
		loadDealTrigger.value++
		await refetchChangeReview()
		const counterpart = counterpartData.value
		if (counterpart?.companyId) {
			await sendMessageToCounterpart(dealId, role, counterpart, false)
		}
		useToast().add({
			title: "Изменения отклонены",
			color: "warning",
		})
	} catch (err) {
		console.error("Ошибка при отклонении изменений:", err)
		useToast().add({
			title: "Не удалось отклонить изменения",
			color: "error",
		})
	} finally {
		changeReviewActionLoading.value = false
		if (route.query.confirmation === "true") {
			const { confirmation: _removed, ...restQuery } = route.query
			router.replace({ query: restQuery })
		}
	}
}
</script>
