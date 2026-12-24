import type { Component, VNode } from 'vue'
import { h } from 'vue'

export const TZ15_CREATE_DOC_LABEL = 'Создать документ'
export const TZ15_TABLE_LINK_CLASS = 'text-primary-800 hover:text-primary-900 hover:underline underline-offset-2 cursor-pointer text-left text-sm font-medium'
export const TZ15_TABLE_ACTION_CLASS = 'deals-table-action'

type ExtraLine = {
	label: string
	onClick: () => void
	tone?: 'muted' | 'default'
}

type RenderTz15DocCellOptions = {
	UButton: Component
	docLabel?: string | null
	/** Подписи документов (обычно одна сводная строка) */
	docLabels?: string[]
	/** Полный текст для title (договор / заявка / перевозчик) */
	docTitle?: string | null
	onView?: () => void
	onCreate?: () => void
	showCreate?: boolean
	createLabel?: string
	extraLines?: ExtraLine[]
}

const DOC_LINK_UI = {
	base: 'items-start cursor-pointer h-auto py-0.5 px-0 max-w-full text-sm',
	label: 'deals-table-link-label hover:underline underline-offset-2 whitespace-normal text-left leading-snug',
}

const DOC_ACTION_UI = {
	base: 'items-center justify-center cursor-pointer h-auto py-1 px-2 max-w-full text-xs whitespace-nowrap',
	label: 'deals-table-link-label whitespace-nowrap text-center leading-snug',
}

const isActionLine = (line: ExtraLine) =>
	line.tone === 'muted' || /^(Создать|Найти)\b/.test(line.label.trim())

/** Ячейка документа ТЗ_15: существующий документ + «Создать документ» (§8.2). */
export function renderTz15DocCell(options: RenderTz15DocCellOptions): VNode {
	const {
		UButton,
		docLabel,
		docLabels,
		docTitle,
		onView,
		onCreate,
		showCreate = true,
		createLabel = TZ15_CREATE_DOC_LABEL,
		extraLines = [],
	} = options

	const children: VNode[] = []
	const labels = docLabels?.length
		? docLabels
		: docLabel
			? [docLabel]
			: []

	for (const line of extraLines) {
		if (isActionLine(line)) {
			children.push(
				h(
					UButton,
					{
						color: 'neutral',
						variant: 'outline',
						size: 'xs',
						label: line.label,
						title: line.label,
						class: `${TZ15_TABLE_ACTION_CLASS} whitespace-nowrap`,
						ui: DOC_ACTION_UI,
						onClick: line.onClick,
					},
				),
			)
			continue
		}

		children.push(
			h(
				UButton,
				{
					color: 'neutral',
					variant: 'link',
					size: 'sm',
					label: line.label,
					title: line.label,
					class: `${TZ15_TABLE_LINK_CLASS} whitespace-normal`,
					ui: DOC_LINK_UI,
					onClick: line.onClick,
				},
			),
		)
	}

	for (const label of labels) {
		children.push(
			h(
				UButton,
				{
					color: 'neutral',
					variant: 'link',
					size: 'sm',
					label,
					title: docTitle || label,
					class: `${TZ15_TABLE_LINK_CLASS} whitespace-normal`,
					ui: DOC_LINK_UI,
					onClick: onView,
				},
			),
		)
	}

	if (showCreate && onCreate) {
		children.push(
			h(
				UButton,
				{
					color: 'primary',
					variant: 'outline',
					size: 'xs',
					label: createLabel,
					title: createLabel,
					class: `${TZ15_TABLE_ACTION_CLASS} whitespace-nowrap`,
					ui: DOC_ACTION_UI,
					onClick: onCreate,
				},
			),
		)
	}

	return h(
		'div',
		{ class: 'flex min-w-0 max-w-full flex-col items-start gap-1' },
		children,
	)
}
