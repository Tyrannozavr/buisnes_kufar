interface Party {
	name: string
	address: string
	inn_kpp: string
}

interface Amounts {
	subtotal: number
	vat: number
	total: number
}

export interface UpdItem extends Amounts {
	article: string
	name: string
	unit_code: string
	unit: string
	quantity: number
	price: number
	excise: number
	vat_rate: number
}

export interface UpdDoc extends Amounts {
	number: string
	date: string
	status: 1 | 2
	seller: Party
	buyer: Party
	shipper: string
	consignee: string
	currency: string
	director: string
	accountant: string
	is_ip: boolean
	ogrnip: string
	contract: string
	transport: string
	transferred_by: string
	responsible: string
	items: UpdItem[]
	overrides: Record<string, string>
}

export interface UpdResponse {
	document: UpdDoc | null
	defaults: UpdDoc | null
	loading_addresses: string[]
	receiving_addresses: string[]
	officials: string[]
	can_edit: boolean
	scans: { name: string, url: string }[]
	sent_at: string | null
	warning?: string | null
}

export const currencies = [
	['643', 'RUB', 'Российский рубль'],
	['840', 'USD', 'Доллар США'],
	['978', 'EUR', 'Евро'],
	['156', 'CNY', 'Китайский юань'],
	['933', 'BYN', 'Белорусский рубль'],
].map(([value, symbol, name]) => ({ value, label: `${name}, ${value} (${symbol})`, text: `${name}, ${value}` }))

export const dialogLabels = {
	shipper: 'Грузоотправитель и его адрес',
	consignee: 'Грузополучатель и его адрес',
	currency: 'Валюта: наименование, код',
	transferred_by: 'Товар (груз) передал/услуги, результаты работ, права сдал',
	responsible: 'Ответственность за правильность оформления факта хозяйственной жизни',
}
export type DialogKey = keyof typeof dialogLabels
export type DialogData = Pick<UpdDoc, DialogKey>

export function dialogData(doc: UpdDoc): DialogData {
	const { shipper, consignee, currency, transferred_by, responsible } = doc
	return { shipper, consignee, currency, transferred_by, responsible }
}

export function applyDialog(doc: UpdDoc, fields: DialogData): UpdDoc {
	const overrides = { ...doc.overrides }
	for (const key of Object.keys(fields) as DialogKey[]) {
		if (fields[key] !== doc[key]) delete overrides[key]
	}
	return { ...doc, ...fields, overrides }
}

export function refill({ defaults, document }: UpdResponse): UpdDoc {
	if (!defaults || !document) throw new Error('Бланк УПД ещё не заполнен')
	return { ...defaults, ...dialogData(document), overrides: {} }
}

export function editText(doc: UpdDoc, key: string, original: string, value: string): UpdDoc {
	const overrides = { ...doc.overrides }
	if (value === original) delete overrides[key]
	else overrides[key] = value
	return { ...doc, overrides }
}

const money = new Intl.NumberFormat('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const quantity = new Intl.NumberFormat('ru-RU', { minimumFractionDigits: 3, maximumFractionDigits: 3 })
export function amount(value: number, units = false) {
	return (units ? quantity : money).format(value)
}

export function updDate(iso: string) {
	return new Date(iso.slice(0, 10)).toLocaleDateString('ru-RU', {
		timeZone: 'UTC', day: '2-digit', month: 'long', year: 'numeric',
	})
}

export function initials(name: string) {
	const [last, ...rest] = name.trim().split(/\s+/)
	return !rest.length || name.includes('.') ? name : `${last} ${rest.map(part => `${part[0]}.`).join('')}`
}

// Оставляем последнюю позицию, итоги и подписи на одном листе.
export function paginate(heights: number[], first: number, next: number, footer: number) {
	const pages: number[][] = [[]]
	let free = first
	heights.forEach((height, i) => {
		const required = height + (i === heights.length - 1 ? footer : 0)
		if (required > free && (pages.length === 1 || pages.at(-1)!.length)) {
			pages.push([])
			free = next
		}
		pages.at(-1)!.push(i)
		free -= required
	})
	if (!heights.length && footer > first) pages.push([])
	return pages
}
