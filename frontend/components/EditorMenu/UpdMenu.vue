<script setup lang="ts">
const props = withDefaults(defineProps<{ section?: 'actions' | 'scans' | 'all' }>(), { section: 'all' })

const {
	data,
	busy,
	error,
	file,
	openDialog,
	saveScan,
	send,
	pick,
	clearFile,
	downloadScan,
	exportFile,
} = useUpdBlank()

const picker = ref<HTMLInputElement>()
const showActions = computed(() => props.section === 'all' || props.section === 'actions')
const showScans = computed(() => props.section === 'all' || props.section === 'scans')
</script>

<template>
	<div class="flex flex-col gap-5">
		<template v-if="showActions">
		<div v-if="data?.can_edit" class="flex flex-col gap-2">
			<UButton
				label="Данные документа"
				icon="i-lucide-file-pen-line"
				color="neutral"
				variant="subtle"
				class="w-full justify-center"
				:disabled="!!busy || !data.document"
				@click="openDialog"
			/>
		</div>

		<UButton
			label="Предварительный просмотр"
			icon="i-lucide-eye"
			color="neutral"
			variant="subtle"
			class="w-full justify-center"
			:disabled="!!busy || !data?.document"
			@click="exportFile('preview')"
		/>
		</template>

		<div v-if="showScans" class="flex flex-col gap-3 text-center">
			<p>Фото/Сканы документа</p>
			<ul v-if="data?.scans?.length" class="flex flex-col gap-2 text-left">
				<li
					v-for="scan in data.scans"
					:key="scan.url"
					class="flex flex-col gap-1 rounded border border-neutral-200 p-2 text-sm dark:border-neutral-700"
				>
					<span class="truncate font-medium" :title="scan.name">{{ scan.name }}</span>
					<UButton
						label="Сохранить локально"
						icon="i-lucide-download"
						size="xs"
						color="neutral"
						variant="soft"
						:disabled="!!busy"
						@click="downloadScan(scan)"
					/>
				</li>
			</ul>
			<template v-if="data?.can_edit">
				<input
					ref="picker"
					type="file"
					class="hidden"
					accept="image/jpeg,image/png,application/pdf"
					aria-label="Фото или скан УПД"
					@change="pick"
				>
				<UButton
					label="Выберите файл"
					icon="i-lucide-folder-search"
					color="neutral"
					variant="subtle"
					size="xl"
					class="w-full justify-center"
					:disabled="!!busy"
					@click="picker?.click()"
				/>
				<p class="text-xs text-neutral-500">PDF, JPEG или PNG до 10 МБ</p>
				<div v-if="file" class="flex items-center justify-between gap-2 text-left text-sm">
					<span class="break-all">{{ file.name }}</span>
					<UButton aria-label="Убрать файл" icon="i-lucide-x" color="neutral" variant="ghost" :disabled="!!busy" @click="clearFile" />
				</div>
				<UButton
					label="Сохранить локально"
					icon="i-lucide-save"
					color="primary"
					variant="soft"
					class="w-full justify-center"
					:disabled="!!busy || !file"
					@click="saveScan"
				/>
				<UButton
					label="Отправить контрагенту"
					icon="i-lucide-send"
					color="primary"
					class="w-full justify-center"
					:disabled="!!busy || !data.document"
					@click="send"
				/>
			</template>
			<p v-if="data?.sent_at" class="text-sm">Отправлено: {{ new Date(data.sent_at).toLocaleString('ru-RU') }}</p>
			<p v-if="busy" role="status" class="text-sm">{{ busy }}…</p>
			<p v-if="error" role="alert" class="text-sm text-error">{{ error }}</p>
		</div>
	</div>
</template>
