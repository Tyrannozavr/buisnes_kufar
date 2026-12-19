<template>
	<UModal :open="visible" :title="current ? 'Заменить документ?' : 'Выберите тип документа:'"
		:dismissible="!busy" :close="!busy" @update:open="!$event && cancel()">
		<template #body>
			<div class="flex flex-col gap-4">
				<template v-if="current">
					<strong>{{ current.name }}</strong>
					<p>По данному заказу данный документ уже создан. Создание нового документа приведет к удалению ранее созданного</p>
				</template>
				<URadioGroup v-else v-model="kind" :items="closingOptions" :disabled="busy" />
				<p v-if="error" role="alert" class="text-error">{{ error }}</p>
				<div class="flex flex-wrap gap-2">
					<UButton :label="current ? 'Создать новый' : 'Создать'" :loading="busy" @click="submit" />
					<UButton label="Отмена" color="neutral" variant="subtle" :disabled="busy" @click="cancel" />
				</div>
			</div>
		</template>
	</UModal>
</template>

<script setup lang="ts">
import { usePurchasesApi } from '~/api/purchases'
import { useDealsStore } from '~/stores/deals'
import { closingEntries, closingOptions, type ClosingDocument, type ClosingType } from '~/utils/closingDocuments'

const emit = defineEmits<{ created: [id: number, kind: ClosingType] }>()
const api = usePurchasesApi()
const { findDeal } = useDealsStore()
const visible = ref(false)
const busy = ref(false)
const dealId = ref(0)
const kind = ref<ClosingType>('UPD')
const current = ref<ClosingDocument>()
const error = ref('')

function open(id: number) {
	if (busy.value) return
	dealId.value = id
	kind.value = 'UPD'
	current.value = undefined
	error.value = ''
	visible.value = true
}
defineExpose({ open })

function cancel() {
	if (busy.value) return
	error.value = ''
	if (current.value) current.value = undefined
	else visible.value = false
}

async function submit() {
	if (busy.value) return
	const id = dealId.value
	const deal = findDeal(id)
	if (!deal) return
	error.value = ''
	const documents = closingEntries(deal.closingDocuments)
	const existing = documents.find(doc => doc.type === kind.value)
	if (!current.value && existing) {
		current.value = existing
		return
	}
	busy.value = true
	try {
		const created: ClosingDocument = await api.createClosingDocument(id, {
			doc_type: kind.value,
			...(current.value && { replace: true, expected_number: current.value.number }),
		})
		deal.closingDocuments = [...documents.filter(doc => doc.type !== created.type), created]
		visible.value = false
		emit('created', id, created.type)
	} catch (err) {
		const detail = (err as { data?: { detail?: { code?: string; current?: ClosingDocument } } }).data?.detail
		if (detail?.current) {
			current.value = detail.current
			deal.closingDocuments = [...documents.filter(doc => doc.type !== kind.value), detail.current]
			if (detail.code === 'stale_document') error.value = 'Документ изменился. Проверьте номер перед заменой.'
		} else {
			error.value = 'Не удалось создать документ. Обновите страницу и попробуйте снова.'
		}
	} finally {
		busy.value = false
	}
}
</script>
