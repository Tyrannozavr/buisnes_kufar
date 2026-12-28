<script setup lang="ts">
const props = withDefaults(defineProps<{
	variant?: 'solid' | 'soft'
}>(), {
	variant: 'soft',
})

const { canExpand, open } = useDocumentFullscreen()
</script>

<template>
	<UButton
		v-if="canExpand"
		label="На весь экран"
		icon="i-lucide-maximize-2"
		aria-label="Развернуть документ на весь экран"
		color="neutral"
		:variant="props.variant"
		size="sm"
		class="print:hidden"
		:class="props.variant === 'solid' ? 'shadow-md' : ''"
		data-no-print
		@click.stop="open"
	/>
</template>
