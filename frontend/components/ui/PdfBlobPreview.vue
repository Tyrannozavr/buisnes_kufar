<script setup lang="ts">
import { getDocument, GlobalWorkerOptions, type PDFDocumentProxy } from 'pdfjs-dist'

const props = defineProps<{ src: string }>()
const emit = defineEmits<{ ready: [], error: [message: string] }>()

if (import.meta.client) {
	GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs'
}

const host = ref<HTMLElement>()
const loading = ref(true)
const error = ref('')
const pageUrls = ref<string[]>([])

let renderId = 0
let pdfDoc: PDFDocumentProxy | null = null
let printIframe: HTMLIFrameElement | null = null
let printCleanupTimer: ReturnType<typeof setTimeout> | undefined

const PRINT_DPI = 300
const CSS_DPI = 72

async function destroyDoc() {
	if (!pdfDoc) return
	await pdfDoc.destroy()
	pdfDoc = null
}

async function render() {
	const id = ++renderId
	loading.value = true
	error.value = ''
	pageUrls.value = []
	await destroyDoc()
	if (!props.src || !import.meta.client) return
	try {
		const task = getDocument({ url: props.src })
		const doc = await Promise.race([
			task.promise,
			new Promise<never>((_, reject) => {
				setTimeout(() => reject(new Error('Не удалось открыть PDF')), 15000)
			}),
		])
		if (id !== renderId) {
			await doc.destroy()
			return
		}
		pdfDoc = doc
		const urls: string[] = []
		const width = Math.max(host.value?.clientWidth || 900, 640)
		for (let n = 1; n <= doc.numPages; n++) {
			const page = await doc.getPage(n)
			const base = page.getViewport({ scale: 1 })
			const scale = Math.min(2, width / base.width)
			const viewport = page.getViewport({ scale })
			const canvas = document.createElement('canvas')
			canvas.width = Math.ceil(viewport.width)
			canvas.height = Math.ceil(viewport.height)
			const context = canvas.getContext('2d')
			if (!context) throw new Error('Не удалось подготовить холст PDF')
			await page.render({ canvasContext: context, viewport }).promise
			urls.push(canvas.toDataURL('image/png'))
		}
		if (id !== renderId) return
		pageUrls.value = urls
		loading.value = false
		emit('ready')
	} catch (e) {
		if (id !== renderId) return
		loading.value = false
		error.value = e instanceof Error ? e.message : 'Не удалось показать PDF'
		emit('error', error.value)
	}
}

function cleanupPrintIframe() {
	if (printCleanupTimer) {
		clearTimeout(printCleanupTimer)
		printCleanupTimer = undefined
	}
	printIframe?.remove()
	printIframe = null
}

function failPrint() {
	cleanupPrintIframe()
	useToast().add({ title: 'Не удалось открыть печать', color: 'warning' })
}

function createPrintIframe() {
	cleanupPrintIframe()
	const iframe = document.createElement('iframe')
	iframe.setAttribute('aria-hidden', 'true')
	iframe.setAttribute('title', 'Печать')
	iframe.dataset.printSource = 'raster'
	iframe.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0'
	document.body.appendChild(iframe)
	printIframe = iframe
	return iframe
}

function triggerFramePrint(iframe: HTMLIFrameElement, onFail: () => void) {
	const frameWindow = iframe.contentWindow
	if (!frameWindow) {
		onFail()
		return
	}
	try {
		frameWindow.addEventListener('afterprint', cleanupPrintIframe, { once: true })
		frameWindow.focus()
		frameWindow.print()
		printCleanupTimer = setTimeout(cleanupPrintIframe, 60_000)
	} catch {
		onFail()
	}
}

async function renderPrintPages() {
	if (!props.src) throw new Error('Нет PDF')
	let doc = pdfDoc
	let owned = false
	if (!doc) {
		doc = await getDocument({ url: props.src }).promise
		owned = true
	}
	try {
		const urls: string[] = []
		const scale = PRINT_DPI / CSS_DPI
		let landscape = true
		for (let n = 1; n <= doc.numPages; n++) {
			const page = await doc.getPage(n)
			const base = page.getViewport({ scale: 1 })
			if (n === 1) landscape = base.width >= base.height
			const viewport = page.getViewport({ scale })
			const canvas = document.createElement('canvas')
			canvas.width = Math.ceil(viewport.width)
			canvas.height = Math.ceil(viewport.height)
			const context = canvas.getContext('2d')
			if (!context) throw new Error('Не удалось подготовить холст PDF')
			await page.render({ canvasContext: context, viewport }).promise
			urls.push(canvas.toDataURL('image/png'))
		}
		return { urls, landscape }
	} finally {
		if (owned) await doc.destroy()
	}
}

function printRasterPages(urls: string[], landscape: boolean) {
	const iframe = createPrintIframe()
	const doc = iframe.contentDocument
	if (!doc) {
		failPrint()
		return
	}
	const images = urls.map(src => `<img src="${src}" alt="">`).join('')
	const pageSize = landscape ? 'A4 landscape' : 'A4 portrait'
	doc.open()
	doc.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>Печать</title>
<style>
@page { size: ${pageSize}; margin: 0; }
html, body { margin: 0; background: #fff; }
img { display: block; width: 100%; height: auto; page-break-after: always; }
img:last-child { page-break-after: auto; }
</style></head><body>${images}</body></html>`)
	doc.close()
	const trigger = () => triggerFramePrint(iframe, failPrint)
	const imagesReady = [...doc.images]
	if (!imagesReady.length || imagesReady.every(img => img.complete)) {
		requestAnimationFrame(trigger)
		return
	}
	let left = imagesReady.length
	const done = () => {
		left -= 1
		if (left <= 0) trigger()
	}
	imagesReady.forEach((img) => {
		img.addEventListener('load', done, { once: true })
		img.addEventListener('error', done, { once: true })
	})
}

async function print() {
	if (!props.src || !import.meta.client) return
	try {
		const { urls, landscape } = await renderPrintPages()
		if (!urls.length) {
			failPrint()
			return
		}
		printRasterPages(urls, landscape)
	} catch {
		failPrint()
	}
}

watch(() => props.src, () => { void render() })
onMounted(() => { void render() })
onUnmounted(() => {
	renderId++
	void destroyDoc()
	cleanupPrintIframe()
})

defineExpose({ print })
</script>

<template>
	<div ref="host" class="pdf-blob-preview min-h-[40vh] overflow-auto bg-neutral-100">
		<p v-if="loading" class="p-6 text-center text-sm text-neutral-500">Загрузка PDF…</p>
		<p v-else-if="error" class="p-6 text-center text-sm text-error">{{ error }}</p>
		<div v-else class="flex flex-col items-center gap-3 p-3">
			<img
				v-for="(url, index) in pageUrls"
				:key="index"
				:src="url"
				:alt="`Страница ${index + 1}`"
				class="max-w-full bg-white shadow"
			>
		</div>
	</div>
</template>
