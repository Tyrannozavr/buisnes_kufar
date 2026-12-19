import { expect, it } from 'vitest'
import {
	amount, applyDialog, currencies, dialogData, editText, initials, paginate, refill, updDate,
	type UpdDoc, type UpdResponse,
} from '../utils/updForm'

const document: UpdDoc = {
	number: '000012', date: '2026-12-01', status: 1,
	seller: { name: 'Продавец', address: 'Москва', inn_kpp: '1/2' },
	buyer: { name: 'Покупатель', address: 'Казань', inn_kpp: '3/4' },
	shipper: 'Склад 1', consignee: 'Склад 2', currency: '840',
	director: 'Иванов Иван Иванович', accountant: '', is_ip: false, ogrnip: '',
	contract: '', transport: '', transferred_by: 'Иванов И.И.', responsible: 'Петров П.П.',
	items: [{
		article: 'A', name: 'Товар', unit_code: '796', unit: 'шт',
		quantity: 2, price: 50, excise: 5, vat_rate: 20, subtotal: 100, vat: 20, total: 125,
	}],
	subtotal: 100, vat: 20, total: 125, overrides: { currency: 'доллары', 'items.0.price': '55' },
}

it('сохраняет ручные правки отдельно от расчётных сумм, включая очистку текста', () => {
	const doc = editText(document, 'items.0.name', 'Товар', '')
	expect(doc.overrides['items.0.name']).toBe('')
	expect(doc.items[0].price).toBe(50)
	expect(doc.total).toBe(125)
	expect(editText(doc, 'items.0.price', '50,00', '50,00').overrides).not.toHaveProperty('items.0.price')
	expect(document.overrides['items.0.price']).toBe('55')
})

it('использует исходную подпись как ключ для правки статического текста', () => {
	const label = 'Всего к оплате (9)'
	expect(editText(document, label, label, 'Итого').overrides[label]).toBe('Итого')
})

it('не меняет документ до сохранения диалога, сбрасывает только правки изменённых полей', () => {
	const fields = dialogData(document)
	fields.currency = '933'
	expect(document.currency).toBe('840')
	expect(applyDialog(document, fields)).toMatchObject({ currency: '933', overrides: { 'items.0.price': '55' } })
	expect(applyDialog(document, fields).overrides.currency).toBeUndefined()
	expect(applyDialog(document, dialogData(document)).overrides).toEqual(document.overrides)
})

it('берёт новые данные счёта, оставляет выбор диалога и очищает ручные правки', () => {
	const defaults = { ...document, currency: '643', shipper: 'Другой', responsible: '', status: 2 as const, items: [] }
	const response: UpdResponse = {
		document, defaults, can_edit: true, sent_at: null, loading_addresses: [],
		receiving_addresses: [], officials: [], scans: [],
	}
	expect(refill(response)).toEqual({ ...defaults, ...dialogData(document), overrides: {} })
	expect(defaults.shipper).toBe('Другой')
})

it('содержит все пять валют ОКВ', () => {
	expect(currencies.map(c => c.value)).toEqual(['643', '840', '978', '156', '933'])
	expect(currencies[0].text).toBe('Российский рубль, 643')
})

it('форматирует денежные поля, количество, дату и подписи', () => {
	expect(amount(60000.05)).toBe('60 000,05')
	expect(amount(26000000, true)).toBe('26 000 000,000')
	expect(updDate(document.date).replaceAll('\u00a0', ' ')).toBe('01 декабря 2026 г.')
	expect(initials(document.director)).toBe('Иванов И.И.')
	expect(initials('Иванов И.И.')).toBe('Иванов И.И.')
})

it('переносит последнюю строку вместе с итогами и подвалом на отдельный лист', () => {
	expect(paginate([20, 20, 20, 20, 20, 20], 30, 90, 50)).toEqual([[0], [1, 2, 3, 4], [5]])
	expect(paginate([20, 20], 90, 90, 50)).toEqual([[0, 1]])
	expect(paginate([20], 60, 90, 50)).toEqual([[], [0]])
})

it('не теряет позиции при переполнении и обрабатывает пустой счёт', () => {
	expect(paginate([120, 30, 30], 60, 90, 50)).toEqual([[], [0], [1], [2]])
	expect(paginate([], 40, 90, 50)).toEqual([[], []])
	expect(paginate([], 90, 90, 50)).toEqual([[]])
})
