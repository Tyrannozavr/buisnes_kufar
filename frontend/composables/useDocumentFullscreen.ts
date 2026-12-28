import { Editor } from '~/constants/keys'

const PLACEHOLDER_TABS = new Set(['4', '6', '7'])

/** Общее состояние полноэкранного бланка для всех вкладок редактора документов. */
export function useDocumentFullscreen() {
	const isFullscreen = useTypedState(Editor.DOCUMENT_FULLSCREEN, () => ref(false))
	const isDisabled = useTypedState(Editor.IS_DISABLED, () => ref(true))
	const activeTab = useTypedState(Editor.ACTIVE_TAB, () => '0' as const)

	const isPlaceholderTab = computed(() => PLACEHOLDER_TABS.has(String(activeTab.value)))
	const canUseFullscreen = computed(() => !isDisabled.value || isPlaceholderTab.value)
	const canExpand = computed(() => canUseFullscreen.value && !isFullscreen.value)

	const open = () => {
		if (!canUseFullscreen.value) return
		isFullscreen.value = true
	}

	const close = () => {
		isFullscreen.value = false
	}

	const toggle = () => {
		if (isFullscreen.value) close()
		else open()
	}

	return {
		isFullscreen,
		isDisabled,
		canExpand,
		canUseFullscreen,
		isPlaceholderTab,
		open,
		close,
		toggle,
	}
}

/** Слушатели Escape и блокировка прокрутки — вызывать один раз в оболочке редактора. */
export function useDocumentFullscreenHost() {
	const api = useDocumentFullscreen()
	const { isFullscreen, isDisabled, close } = api
	const activeTab = useTypedState(Editor.ACTIVE_TAB, () => '0' as const)
	const route = useRoute()

	const onKeydown = (event: KeyboardEvent) => {
		if (event.key !== 'Escape' || !isFullscreen.value) return
		const openDialogs = document.querySelectorAll('[role="dialog"][data-state="open"], [role="dialog"][aria-modal="true"]')
		if (openDialogs.length > 1) return
		close()
	}

	watch(
		() => isFullscreen.value,
		(open) => {
			if (!import.meta.client) return
			document.body.classList.toggle('editor-doc-fullscreen', open)
			document.body.style.overflow = open ? 'hidden' : ''
		},
	)

	watch([isDisabled, activeTab, () => route.query.dealId], () => {
		if (isDisabled.value && !PLACEHOLDER_TABS.has(String(activeTab.value))) close()
	})

	watch(activeTab, () => {
		close()
	})

	onMounted(() => {
		window.addEventListener('keydown', onKeydown)
	})

	onUnmounted(() => {
		window.removeEventListener('keydown', onKeydown)
		close()
		if (import.meta.client) {
			document.body.classList.remove('editor-doc-fullscreen')
			document.body.style.overflow = ''
		}
	})

	return api
}
