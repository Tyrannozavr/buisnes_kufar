import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import {
	applyDialog, currencies, dialogData, refill,
	type DialogData, type DialogKey, type UpdDoc, type UpdResponse,
} from '~/utils/updForm'
import { Editor } from '~/constants/keys'
import { useDeals } from '~/composables/useDeals'
import { useCreateBillFromSales } from '~/composables/useCreateBillFromSales'

const data = shallowRef<UpdResponse>()
const saved = shallowRef<UpdDoc>()
const busy = ref('')
const error = ref('')
const warning = ref('')
const dialog = ref(false)
const fields = ref<DialogData>()
const file = shallowRef<File>()
const preview = ref(false)
const pdf = ref('')
const printRequested = ref(false)

let controller: AbortController | undefined
let users = 0
let loadedDealId = 0

export function useUpdBlank() {
	const { $api } = useNuxtApp()
	const toast = useToast()
	const route = useRoute()
	const router = useRouter()
	const { refreshDealFromServer } = useDeals()
	const { startCreateBillByDealId, isBusy: creatingBill } = useCreateBillFromSales()
	const loadDealTrigger = useTypedState(Editor.LOAD_DEAL_TRIGGER, () => ref(0))
	const isDisabled = useTypedState(Editor.IS_DISABLED, () => ref(true))

	const dealId = computed(() => {
		const raw = route.query.dealId
		const id = Number(Array.isArray(raw) ? raw[0] : raw)
		return Number.isFinite(id) && id > 0 ? id : 0
	})
	const endpoint = computed(() => `/v1/upd/${dealId.value}`)
	const dirty = computed(() => data.value?.document !== saved.value)
	const needsPrices = computed(() => warning.value.includes('цены'))
	const needsBill = computed(() => warning.value.includes('счёт'))
	const canCreateBill = computed(() => route.query.role !== 'buyer')

	function accept(response: UpdResponse) {
		if (!response.document) {
			data.value = undefined
			saved.value = undefined
			warning.value = response.warning || 'Сначала заполните цены всех позиций заказа.'
			return
		}
		data.value = response
		saved.value = response.document
		warning.value = response.warning || ''
	}

	function replaceDocument(document: UpdDoc) {
		if (data.value?.can_edit && !busy.value) data.value = { ...data.value, document }
	}

	function change(document: UpdDoc) {
		if (isDisabled.value) return
		replaceDocument(document)
	}

	function revert() {
		if (data.value && saved.value) data.value = { ...data.value, document: saved.value }
		isDisabled.value = true
	}

	async function run(action: string, task: (signal: AbortSignal) => Promise<void>, success?: string) {
		if (busy.value || !controller) return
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
		warning.value = ''
		closePdf()
		loadedDealId = dealId.value
		if (!dealId.value) {
			error.value = 'Выберите сделку для открытия УПД.'
			return
		}
		run('Загрузка УПД', async (signal) => {
			const result = await $api.get(endpoint.value, { signal })
			if (!signal.aborted) accept(result)
		})
	}

	async function reloadFromServer() {
		if (dealId.value) await refreshDealFromServer(dealId.value)
		load()
	}

	function openOrder() {
		void router.replace({
			query: { ...route.query, tab: 'order', pickPrice: '1' },
			hash: '#order',
		})
	}

	function reloadIfWaiting() {
		if (warning.value && !dirty.value) void reloadFromServer()
	}

	function onVisible() {
		if (document.visibilityState === 'visible') reloadIfWaiting()
	}

	function options(key: DialogKey) {
		if (key === 'currency') return currencies
		const current = data.value
		const selected = fields.value
		if (!current || !selected) return []
		const { loading_addresses, receiving_addresses, officials } = current
		const choices = key === 'shipper' ? loading_addresses : key === 'consignee' ? receiving_addresses : officials
		return Array.from(new Set([...choices, selected[key]].filter(Boolean)), value => ({ label: value, value }))
	}

	function openDialog() {
		if (!data.value?.document || !data.value.can_edit) return
		fields.value = dialogData(data.value.document)
		dialog.value = true
	}

	function fill() {
		const document = data.value?.document
		if (!document) return
		if (Object.keys(document.overrides).length && !window.confirm('Заполнение заменит ручные правки текста. Продолжить?')) return
		replaceDocument(refill(data.value!))
		isDisabled.value = false
	}

	async function persist(signal: AbortSignal, document = data.value?.document) {
		if (!document) throw new Error('Бланк УПД ещё не заполнен')
		const result = await $api.put(endpoint.value, document, { signal })
		signal.throwIfAborted()
		accept(result)
	}

	function save() {
		return run('Сохранение', persist, 'УПД сохранён').then(() => {
			if (!error.value) isDisabled.value = true
		})
	}

	function saveDialog() {
		if (!data.value?.document || !fields.value) return
		const updated = applyDialog(data.value.document, fields.value)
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

	function clearFile() {
		file.value = undefined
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

	function exportFile(action: 'pdf' | 'docx' | 'preview' | 'print') {
		const format = action === 'docx' ? 'docx' : 'pdf'
		return run(`Экспорт ${format.toUpperCase()}`, async (signal) => {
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

	onMounted(() => {
		users++
		if (users === 1) {
			load()
			document.addEventListener('visibilitychange', onVisible)
		} else if (loadedDealId !== dealId.value) {
			load()
		}
	})
	watch(dealId, (id) => {
		if (users && id !== loadedDealId) load()
	})
	watch(loadDealTrigger, reloadIfWaiting)
	watch(preview, open => { if (!open) closePdf() })
	onUnmounted(() => {
		users--
		if (users > 0) return
		controller?.abort()
		closePdf()
		document.removeEventListener('visibilitychange', onVisible)
	})

	return {
		dealId,
		data,
		busy,
		error,
		warning,
		dialog,
		fields,
		file,
		preview,
		pdf,
		printRequested,
		dirty,
		needsPrices,
		needsBill,
		canCreateBill,
		creatingBill,
		change,
		revert,
		load,
		reloadFromServer,
		openOrder,
		startCreateBillByDealId,
		options,
		openDialog,
		fill,
		save,
		saveDialog,
		saveScan,
		send,
		pick,
		clearFile,
		downloadScan,
		exportFile,
	}
}
