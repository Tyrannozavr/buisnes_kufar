export const closingTitles = {
	UPD: 'УПД (Универсальный передаточный документ)',
	GOODS_WAYBILL: 'Товарная накладная',
	INVOICE: 'Счёт-фактура',
	TRANSPORT_WAYBILL: 'Транспортная накладная',
	CMR: 'CMR',
	DRIVER_AUTHORIZATION: 'Доверенность на водителя',
	TRIP_SHEET: 'Путевой лист',
}
export type ClosingType = keyof typeof closingTitles
export type ClosingDocument = { type: ClosingType; number: string; date: string; name: string }

export const closingOptions = Object.entries(closingTitles).map(([value, label]) => ({ value, label }))

export function closingEntries(raw: unknown[] = []) {
	const latest = new Map<ClosingType, ClosingDocument>()
	for (const item of raw) {
		const doc = item as ClosingDocument | null
		if (!doc?.number || !Object.hasOwn(closingTitles, doc.type)) continue
		latest.set(doc.type, { ...doc, name: doc.name || `${closingTitles[doc.type]} № ${doc.number}` })
	}
	return [...latest.values()]
}

export function closingLocation(dealId: number, role: 'seller' | 'buyer', closingType: ClosingType) {
	return {
		path: '/profile/editor',
		query: { dealId: String(dealId), role, closingType },
		hash: '#closingDocuments',
	}
}
