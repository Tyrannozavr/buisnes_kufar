<script setup lang="ts">
import UpdSheet from './UpdSheet.vue'
import DocumentEditOverlay from '~/components/ui/DocumentEditOverlay.vue'
import { dialogLabels } from '../../utils/updForm'
import { Editor } from '~/constants/keys'

defineProps<{ dealId: number }>()

const {
	data,
	busy,
	error,
	warning,
	dialog,
	fields,
	preview,
	pdf,
	printRequested,
	needsPrices,
	needsBill,
	canCreateBill,
	creatingBill,
	dealId,
	change,
	reloadFromServer,
	openOrder,
	startCreateBillByDealId,
	options,
	saveDialog,
} = useUpdBlank()

const isDisabled = useTypedState(Editor.IS_DISABLED, () => ref(true))
const { isFullscreen } = useDocumentFullscreen()
const sheetEditable = computed(() => Boolean(data.value?.can_edit && !busy.value && !isDisabled.value))
const sheetClass = computed(() =>
	isFullscreen.value
		? 'mx-auto'
		: 'mx-auto xl:[zoom:0.8] print:[zoom:1]',
)

const frame = ref<HTMLIFrameElement>()

function printPdf() {
	printRequested.value = false
	try {
		frame.value?.contentWindow?.print()
	}
	catch {
		useToast().add({ title: 'Используйте кнопку печати в окне просмотра PDF.', color: 'warning' })
	}
}
</script>

<template>
	<div class="flex min-w-0 flex-col gap-4" :aria-busy="!!busy">
		<div v-if="warning && data?.document" role="status" class="rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900">
			<p class="mb-2">{{ warning }} УПД уже создан.</p>
			<p class="mb-3 text-sm">После сохранения заказа или оформления счёта бланк обновится сам.</p>
			<div class="flex flex-wrap gap-2">
				<UButton v-if="needsPrices" label="Заполнить цены в заказе" color="warning" variant="soft" @click="openOrder" />
				<UButton v-if="needsBill && canCreateBill" label="Оформить счёт" color="warning" variant="soft" :loading="creatingBill" :disabled="creatingBill" @click="startCreateBillByDealId(dealId)" />
				<UButton v-if="dealId" label="Повторить" color="warning" variant="soft" :disabled="!!busy" @click="reloadFromServer" />
			</div>
		</div>
		<template v-if="data?.document">
			<div class="relative min-w-0 overflow-auto rounded-lg bg-neutral-100 px-1 py-2 dark:bg-neutral-800" lang="ru">
				<UpdSheet :doc="data.document" :editable="sheetEditable" :class="sheetClass" @change="change" />
				<DocumentEditOverlay :enabled="Boolean(data.can_edit)" />
			</div>
			<UModal v-model:open="dialog" title="ДАННЫЕ ДОКУМЕНТА" :dismissible="!busy">
				<template #body>
					<form v-if="fields" class="flex flex-col gap-4" @submit.prevent="saveDialog">
						<UFormField v-for="(label, key) in dialogLabels" :key="key" :label="label">
							<USelect v-model="fields[key]" class="w-full" :items="options(key)" placeholder="Выберите из списка" :disabled="!!busy || !options(key).length" />
						</UFormField>
						<div class="flex justify-end gap-2">
							<UButton label="Отмена" color="neutral" variant="outline" :disabled="!!busy" @click="dialog = false" />
							<UButton type="submit" label="Сохранить" :loading="!!busy" />
						</div>
					</form>
				</template>
			</UModal>
			<UModal v-model:open="preview" title="Предварительный просмотр УПД" :ui="{ content: 'max-w-6xl' }">
				<template #body>
					<iframe v-if="pdf" ref="frame" :src="pdf" title="УПД в формате PDF" class="h-[70vh] w-full" @load="printRequested && printPdf()" />
					<div class="mt-2 flex justify-end gap-2">
						<UButton :href="pdf" target="_blank" label="Открыть PDF" variant="soft" />
						<UButton label="Печать" icon="i-lucide-printer" @click="printPdf" />
					</div>
				</template>
			</UModal>
		</template>
		<p v-else-if="busy" role="status">{{ busy }}…</p>
		<div v-else-if="warning" role="status" class="rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900">
			<p class="mb-2">{{ warning }}</p>
			<p class="mb-3 text-sm">УПД уже создан. После сохранения цен и оформления счёта бланк откроется сам.</p>
			<div class="flex flex-wrap gap-2">
				<UButton v-if="needsPrices" label="Заполнить цены в заказе" color="warning" variant="soft" @click="openOrder" />
				<UButton v-if="needsBill && canCreateBill" label="Оформить счёт" color="warning" variant="soft" :loading="creatingBill" :disabled="creatingBill" @click="startCreateBillByDealId(dealId)" />
				<UButton v-if="dealId" label="Повторить" color="warning" variant="soft" :disabled="!!busy" @click="reloadFromServer" />
			</div>
		</div>
		<div v-else-if="error" role="alert">
			<p class="mb-2 text-error">{{ error }}</p>
			<UButton v-if="dealId" label="Повторить" @click="reloadFromServer" />
		</div>
	</div>
</template>
