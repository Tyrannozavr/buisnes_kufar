<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import UpdSheet from './UpdSheet.vue'
import {
	applyDialog, currencies, dialogData, dialogLabels, refill,
	type DialogData, type DialogKey, type UpdDoc, type UpdResponse,
} from '../../utils/updForm'

const props = defineProps<{ dealId: number }>()
const { $api } = useNuxtApp()
const toast = useToast()
const data = shallowRef<UpdResponse>()
const saved = shallowRef<UpdDoc>()
const dirty = computed(() => data.value?.document !== saved.value)
const busy = ref('')
const error = ref('')
const dialog = ref(false)
const fields = ref<DialogData>()
const file = shallowRef<File>()
const picker = ref<HTMLInputElement>()
const preview = ref(false)
const pdf = ref('')
const frame = ref<HTMLIFrameElement>()
const printRequested = ref(false)
const endpoint = computed(() => `/v1/upd/${props.dealId}`)
let controller: AbortController

function accept(response: UpdResponse) {
	data.value = response
	saved.value = response.document
}

function change(document: UpdDoc) {
	if (data.value?.can_edit && !busy.value) data.value = { ...data.value, document }
}

async function run(action: string, task: (signal: AbortSignal) => Promise<void>, success?: string) {
	if (busy.value) return
	const { signal } = controller
	busy.value = action
	error.value = ''
	try {
		await task(signal)
		if (success && !signal.aborted) toast.add({ title: success, color: 'success' })
	}
	catch (e) {
		if (signal.aborted) return
		const detail = (e as { data?: { detail?: unknown } })?.data?.detail
		error.value = typeof detail === 'string' ? detail : `Не удалось выполнить действие «${action}». Повторите попытку.`
		toast.add({ title: error.value, color: 'error' })
	}
	finally {
		if (!signal.aborted) busy.value = ''
	}
}

function closePdf() {
	if (pdf.value) URL.revokeObjectURL(pdf.value)
	pdf.value = ''
	printRequested.value = false
}

function load() {
	controller?.abort()
	controller = new AbortController()
	busy.value = ''
	data.value = undefined
	saved.value = undefined
	fields.value = undefined
	file.value = undefined
	dialog.value = preview.value = false
	closePdf()
	if (!props.dealId) {
		error.value = 'Выберите сделку для открытия УПД.'
		return
	}
	run('Загрузка УПД', async (signal) => {
		const result = await $api.get(endpoint.value, { signal })
		if (!signal.aborted) accept(result)
	})
}
onMounted(load)
watch(() => props.dealId, load)
onUnmounted(() => {
	controller?.abort()
	closePdf()
})
watch(preview, open => { if (!open) closePdf() })

function options(key: DialogKey) {
	if (key === 'currency') return currencies
	const { loading_addresses, receiving_addresses, officials } = data.value!
	const choices = key === 'shipper' ? loading_addresses : key === 'consignee' ? receiving_addresses : officials
	return Array.from(new Set([...choices, fields.value![key]].filter(Boolean)), value => ({ label: value, value }))
}

function fill() {
	if (Object.keys(data.value!.document.overrides).length && !window.confirm('Заполнение заменит ручные правки текста. Продолжить?')) return
	change(refill(data.value!))
}

async function persist(signal: AbortSignal, document = data.value!.document) {
	const result = await $api.put(endpoint.value, document, { signal })
	signal.throwIfAborted()
	accept(result)
}

function saveDialog() {
	const updated = applyDialog(data.value!.document, fields.value!)
	run('Сохранение данных', async (signal) => {
		await persist(signal, updated)
		dialog.value = false
	}, 'Данные УПД сохранены')
}

async function upload(signal: AbortSignal) {
	if (!file.value) return
	const body = new FormData()
	body.append('file', file.value)
	const result: UpdResponse = await $api.post(`${endpoint.value}/scans`, body, { signal })
	signal.throwIfAborted()
	if (dirty.value) data.value = { ...result, document: data.value!.document }
	else accept(result)
	file.value = undefined
}

function send() {
	run('Отправка', async (signal) => {
		if (dirty.value) await persist(signal)
		if (file.value) await upload(signal)
		signal.throwIfAborted()
		const result = await $api.post(`${endpoint.value}/send`, {}, { signal })
		if (!signal.aborted) accept(result)
	}, 'УПД отправлен контрагенту')
}

function saveScan() {
	run('Сохранение скана', upload, 'Скан сохранён')
}

function pick(event: Event) {
	const input = event.target as HTMLInputElement
	file.value = input.files?.[0]
	input.value = ''
	if (file.value && (!/\.(pdf|jpe?g|png)$/i.test(file.value.name) || file.value.size > 10 * 1024 * 1024)) {
		file.value = undefined
		toast.add({ title: 'Выберите PDF, JPEG или PNG до 10 МБ.', color: 'error' })
	}
}

function download(url: string, name: string) {
	const link = document.createElement('a')
	link.href = url
	link.download = name
	link.click()
	setTimeout(() => URL.revokeObjectURL(url), 60000)
}

function downloadScan(scan: UpdResponse['scans'][number]) {
	run('Скачивание скана', async (signal) => {
		const path = scan.url.replace(/^\/api\//, '/')
		if (!path.startsWith(`${endpoint.value}/scans/`)) throw new Error('Некорректная ссылка на скан')
		const blob = await $api.get(path, { responseType: 'blob', signal })
		signal.throwIfAborted()
		download(URL.createObjectURL(blob), scan.name)
	})
}

function printPdf() {
	printRequested.value = false
	try {
		frame.value?.contentWindow?.print()
	}
	catch {
		toast.add({ title: 'Используйте кнопку печати в окне просмотра PDF.', color: 'warning' })
	}
}

function exportFile(action: 'pdf' | 'docx' | 'preview' | 'print') {
	const format = action === 'docx' ? 'docx' : 'pdf'
	run(`Экспорт ${format.toUpperCase()}`, async (signal) => {
		if (dirty.value) await persist(signal)
		signal.throwIfAborted()
		const blob: Blob = await $api.get(`${endpoint.value}/export/${format}`, { responseType: 'blob', signal })
		signal.throwIfAborted()
		const url = URL.createObjectURL(format === 'pdf' ? blob.slice(0, blob.size, 'application/pdf') : blob)
		if (action === 'preview' || action === 'print') {
			printRequested.value = action === 'print'
			pdf.value = url
			preview.value = true
			return
		}
		download(url, `УПД-${data.value!.document.number}.${format}`)
	})
}
</script>

<template>
	<div class="flex min-w-0 flex-col gap-4 xl:flex-row" :aria-busy="!!busy">
		<template v-if="data">
			<aside class="flex w-full flex-col gap-3 xl:w-64 xl:shrink-0">
				<h2 class="text-center font-semibold">УПД № {{ data.document.number.padStart(6, '0') }}</h2>
				<p v-if="!data.can_edit" class="text-center text-sm">Только просмотр</p>
				<p v-else class="text-center text-sm" :class="dirty ? 'text-amber-700' : 'text-neutral-500'" role="status">
					{{ dirty ? 'Есть несохранённые изменения' : 'Нажмите на текст для правки' }}
				</p>
				<template v-if="data.can_edit">
					<UButton block icon="i-lucide-form" color="neutral" variant="subtle" :disabled="!!busy" @click="fields = dialogData(data.document); dialog = true">
						<span class="whitespace-normal">Редактировать данные документа</span>
					</UButton>
					<UButton block label="Сохранить документ" icon="i-lucide-save" :disabled="!!busy" @click="run('Сохранение', persist, 'УПД сохранён')" />
				</template>
				<div class="grid grid-cols-2 gap-2">
					<UButton v-for="ext in ['pdf', 'docx'] as const" :key="ext" block color="neutral" variant="subtle" icon="i-lucide-download" :label="`*.${ext.toUpperCase()}`" :disabled="!!busy" @click="exportFile(ext)" />
				</div>
				<UButton block label="Печать" icon="i-lucide-printer" color="neutral" variant="subtle" :disabled="!!busy" @click="exportFile('print')" />
				<UButton block label="Предварительный просмотр" icon="i-lucide-eye" color="neutral" variant="subtle" :disabled="!!busy" @click="exportFile('preview')" />
				<UButton v-if="data.can_edit" block label="Заполнить данными" icon="i-lucide-database" variant="soft" :disabled="!!busy" @click="fill" />
				<USeparator />
				<h3 class="text-center font-medium">Фото/Сканы документа</h3>
				<UButton v-for="scan in data.scans" :key="scan.url" icon="i-lucide-download" variant="link" class="break-all text-left" :disabled="!!busy" @click="downloadScan(scan)">{{ scan.name }}</UButton>
				<template v-if="data.can_edit">
					<input ref="picker" type="file" class="hidden" accept="image/jpeg,image/png,application/pdf" aria-label="Фото или скан УПД" @change="pick">
					<p class="text-center text-xs text-neutral-500">PDF, JPEG или PNG до 10 МБ</p>
					<UButton block label="Выберите файл" icon="i-lucide-folder-open" color="neutral" variant="subtle" :disabled="!!busy" @click="picker?.click()" />
					<div v-if="file" class="flex items-center justify-between gap-2 text-sm">
						<span class="break-all">{{ file.name }}</span>
						<UButton aria-label="Убрать файл" icon="i-lucide-x" color="neutral" variant="ghost" :disabled="!!busy" @click="file = undefined" />
					</div>
					<UButton block label="Сохранить" variant="soft" :disabled="!!busy || !file" @click="saveScan" />
					<UButton block label="Отправить контрагенту" icon="i-lucide-send" :disabled="!!busy" @click="send" />
				</template>
				<p v-if="data.sent_at" class="text-sm">Отправлено: {{ new Date(data.sent_at).toLocaleString('ru-RU') }}</p>
				<p v-if="busy" role="status" class="text-sm">{{ busy }}…</p>
				<p v-if="error" role="alert" class="text-sm text-error">{{ error }}</p>
			</aside>
			<div class="min-w-0 flex-1 overflow-auto rounded-lg bg-neutral-100 p-3 dark:bg-neutral-800" lang="ru">
				<UpdSheet :doc="data.document" :editable="data.can_edit && !busy" class="mx-auto xl:[zoom:0.8] print:[zoom:1]" @change="change" />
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
		<div v-else-if="error" role="alert">
			<p class="mb-2 text-error">{{ error }}</p>
			<UButton v-if="dealId" label="Повторить" @click="load" />
		</div>
	</div>
</template>
