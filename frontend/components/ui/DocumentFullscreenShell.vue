<script setup lang="ts">
const { isFullscreen, close } = useDocumentFullscreenHost()
</script>

<template>
	<Teleport to="body" :disabled="!isFullscreen">
		<div
			class="editor-workspace"
			:class="isFullscreen
				? 'editor-workspace--fullscreen fixed inset-0 z-[60] flex flex-col overflow-hidden bg-neutral-100 p-2 print:static print:z-auto print:overflow-visible print:bg-transparent print:p-0 dark:bg-neutral-900'
				: ''"
			:role="isFullscreen ? 'dialog' : undefined"
			:aria-modal="isFullscreen ? true : undefined"
			:aria-label="isFullscreen ? 'Документ на весь экран' : undefined"
		>
			<div
				v-if="isFullscreen"
				class="mb-2 flex shrink-0 items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 shadow-sm print:hidden dark:bg-neutral-800"
				data-no-print
			>
				<p class="text-sm font-medium text-neutral-700 dark:text-neutral-200">Документ на весь экран</p>
				<UButton
					label="Свернуть"
					icon="i-lucide-minimize-2"
					color="neutral"
					variant="soft"
					size="sm"
					aria-label="Свернуть документ"
					@click="close"
				/>
			</div>
			<slot :is-fullscreen="isFullscreen" />
		</div>
	</Teleport>
</template>

<style scoped>
.editor-workspace--fullscreen :deep(.a4-page_container) {
	margin-left: auto;
	margin-right: auto;
}
</style>
