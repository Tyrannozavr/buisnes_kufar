<script setup lang="ts">
import OkeiPicker from './OkeiPicker.vue'

const model = defineModel<string>({ default: '' })

const props = withDefaults(
	defineProps<{
		disabled?: boolean
		variant?: 'form' | 'cell'
	}>(),
	{
		disabled: false,
		variant: 'form',
	},
)

const open = ref(false)

function openPicker() {
	if (props.disabled) return
	open.value = true
}

function selectUnit(symbol: string) {
	model.value = symbol
	open.value = false
}
</script>

<template>
	<div class="contents">
		<UFieldGroup v-if="variant === 'form'" class="flex w-full items-stretch">
			<UInput
				:model-value="model"
				readonly
				class="min-w-0 flex-1"
				:disabled="disabled"
				@click="openPicker"
			/>
			<UButton
				type="button"
				color="neutral"
				variant="outline"
				icon="i-heroicons-ellipsis-horizontal"
				:disabled="disabled"
				:ui="{ leadingIcon: 'size-5' }"
				aria-label="Выбрать единицу измерения по ОКЕИ"
				@click="openPicker"
			/>
		</UFieldGroup>
		<button
			v-else
			type="button"
			class="flex min-h-10 w-full items-center justify-center px-1 text-center text-sm"
			:disabled="disabled"
			aria-label="Выбрать единицу измерения по ОКЕИ"
			@click.stop="openPicker"
		>
			{{ model || '—' }}
		</button>
		<UModal
			v-model:open="open"
			title="Единицы измерения ОКЕИ"
			description="Выберите единицу измерения"
			:ui="{
				overlay: 'z-[80]',
				content: 'z-[80] sm:max-w-xl',
			}"
		>
			<template #body>
				<OkeiPicker :selected="model" @select="selectUnit" />
			</template>
		</UModal>
	</div>
</template>
