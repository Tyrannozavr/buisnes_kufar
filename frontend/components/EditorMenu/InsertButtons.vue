<script setup lang="ts">
import { unref } from 'vue'
import { Editor } from '~/constants/keys'
import { useDeals } from '~/composables/useDeals'
import { useBillFillState } from '~/composables/useBillFillState'
import { canFillDealDocuments } from '~/permissions'
import { useCarriageContractBlank } from '~/composables/useCarriageContractBlank'
import { useCarriageApplicationBlank } from '~/composables/useCarriageApplicationBlank'
import { useCarriageOrderBlank } from '~/composables/useCarriageOrderBlank'
import { useExpeditionContractBlank } from '~/composables/useExpeditionContractBlank'
import { useStrictExpeditionBlank } from '~/composables/useStrictExpeditionBlank'
import { isStrictExpeditionType } from '~/utils/strictExpeditionDefaults'

const toast = useToast()
const route = useRoute()
const activeTab = useTypedState(Editor.ACTIVE_TAB)
const isDisabled = useTypedState(Editor.IS_DISABLED)
const loadDealTrigger = useTypedState(Editor.LOAD_DEAL_TRIGGER, () => ref(0))
const { findDeal } = useDeals()
const { clearBillAwaitingFill } = useBillFillState()
const { fill: fillUpd, data: updData, busy: updBusy } = useUpdBlank()

const carriageContract = useCarriageContractBlank()
const carriageApplication = useCarriageApplicationBlank()
const carriageOrder = useCarriageOrderBlank()
const expeditionContract = useExpeditionContractBlank()
const strictExpedition = useStrictExpeditionBlank()

const confirmOpen = ref(false)
const filling = ref(false)

const currentDeal = computed(() => findDeal(Number(route.query.dealId)))
const canFillDeal = computed(() => Boolean(route.query.dealId && canFillDealDocuments(currentDeal.value)))
const transportDocType = computed(() => String(route.query.transportDocType || ''))

const transportBlank = computed(() => {
	if (transportDocType.value === 'carriage_application') return carriageApplication
	if (transportDocType.value === 'carriage_order') return carriageOrder
	if (transportDocType.value === 'expedition_contract' || transportDocType.value === 'transport_expedition') {
		return expeditionContract
	}
	if (isStrictExpeditionType(transportDocType.value)) return strictExpedition
	return carriageContract
})

const selectedTransportId = computed(() => {
	const fromQuery = Number(route.query.transportDocId)
	if (Number.isFinite(fromQuery) && fromQuery > 0) return fromQuery
	const id = Number(unref(transportBlank.value.documentId) || 0)
	return id > 0 ? id : 0
})

/**
 * ТЗ_15 §7.4: не проверяем заполненность полей компании/бланка.
 * Достаточно сделки и роли продавца — даже при пустых реквизитах.
 */
const isFillDisabled = computed(() => {
	if (activeTab.value === '3') return !updData.value?.can_edit || !updData.value.document || Boolean(updBusy.value)
	if (activeTab.value === '5') {
		return !selectedTransportId.value || filling.value
	}
	return !canFillDeal.value
})

const fillTooltip = computed(() => {
	if (!isFillDisabled.value) return ''
	if (activeTab.value === '3') {
		if (!updData.value?.document) return 'УПД ещё не создан'
		if (!updData.value.can_edit) return 'Заполнить данными может только поставщик'
		return ''
	}
	if (activeTab.value === '5') {
		if (!selectedTransportId.value) return 'Документ перевозки не выбран'
		return ''
	}
	if (!canFillDeal.value) return 'Заполнить данными может только поставщик'
	return ''
})

const applyTransportFill = async () => {
	filling.value = true
	try {
		const blank = transportBlank.value
		if (!unref(blank.documentId) && selectedTransportId.value) {
			await unref(blank.loadDocument)()
		}
		await unref(blank.fillFromLk)()
		if (!isStrictExpeditionType(transportDocType.value)) isDisabled.value = false
	} finally {
		filling.value = false
	}
}

const openConfirm = () => {
	if (isFillDisabled.value) return

	if (activeTab.value === '3') {
		fillUpd()
		return
	}
	if (activeTab.value === '5') {
		void applyTransportFill()
		return
	}

	// §7.4: не блокируем из‑за пустых реквизитов — подставляем что есть
	const deal = findDeal(Number(route.query.dealId))
	if (!deal) {
		toast.add({ title: 'Сделка не найдена', color: 'warning' })
		return
	}

	confirmOpen.value = true
}

const applyFill = () => {
	confirmOpen.value = false

	if (activeTab.value === '1') {
		clearBillAwaitingFill()
	}

	loadDealTrigger.value++
	// После подстановки данных — режим редактирования, чтобы можно было сохранить
	isDisabled.value = false

	toast.add({
		title: 'Данные подставлены',
		description:
			activeTab.value === '1'
				? 'Счёт заполнен данными текущей сделки'
				: activeTab.value === '2'
					? 'Договор поставки заполнен данными текущей сделки'
					: 'Заказ заполнен данными текущей сделки',
		color: 'success',
	})
}
</script>

<template>
	<div class="flex w-full flex-col gap-2">
		<UTooltip :text="fillTooltip" :disabled="!fillTooltip">
			<span
				class="block w-full"
				:class="{ 'cursor-not-allowed': Boolean(fillTooltip) }"
			>
				<UButton
					label="Заполнить данными"
					icon="i-lucide-file-input"
					color="primary"
					class="w-full justify-center"
					:disabled="isFillDisabled"
					:loading="filling"
					@click="openConfirm"
				/>
			</span>
		</UTooltip>

		<UModal v-model:open="confirmOpen" title="Данные будут изменены. Продолжить?">
			<template #body>
				<p class="text-sm text-gray-600 mb-4">
					Текущие данные формы будут заменены данными этой сделки (заказ, реквизиты, товары).
					Если счёт уже заполнен теми же данными — на экране ничего не изменится.
					Кнопка нужна после «Создать счёт» (только номер и дата) или чтобы сбросить ручные правки.
				</p>
				<div class="flex gap-2">
					<UButton
						label="Отмена"
						color="neutral"
						variant="subtle"
						class="flex-1 justify-center"
						@click="confirmOpen = false"
					/>
					<UButton
						label="Продолжить"
						color="primary"
						class="flex-1 justify-center"
						@click="applyFill"
					/>
				</div>
			</template>
		</UModal>
	</div>
</template>
