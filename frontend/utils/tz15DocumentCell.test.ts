import { describe, expect, it } from 'vitest'
import { renderTz15DocCell } from './tz15DocumentCell'

describe('renderTz15DocCell', () => {
	it('не задаёт минимальную ширину ячейки, чтобы колонки умещались на экране', () => {
		const vnode = renderTz15DocCell({
			UButton: 'button',
			docLabel: 'УПД № 000001 от 23.12.2026 г.',
			onView: () => {},
			onCreate: () => {},
		})
		const className = String(vnode.props?.class ?? '')
		expect(className).toContain('min-w-0')
		expect(className).not.toContain('min-w-[14rem]')
	})

	it('рисует создание документа кнопкой, а существующий документ ссылкой', () => {
		const vnode = renderTz15DocCell({
			UButton: 'button',
			docLabel: 'УПД № 000001 от 23.12.2026 г.',
			onView: () => {},
			onCreate: () => {},
		})
		const children = vnode.children as Array<{ props?: { class?: string; variant?: string } }>
		expect(children[0]?.props?.variant).toBe('link')
		expect(String(children[0]?.props?.class)).toContain('text-primary-800')
		expect(String(children[0]?.props?.class)).toContain('hover:underline')
		expect(children[1]?.props?.variant).toBe('outline')
		expect(String(children[1]?.props?.class)).toContain('deals-table-action')
	})
})
