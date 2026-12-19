import { expect, it } from 'vitest'
import { closingEntries, closingLocation, closingOptions } from '../utils/closingDocuments'
import { tabFromRoute } from '../utils/editorNavigation'

it('направляет каждый тип в подраздел закрывающих документов', () => {
	expect(closingOptions).toHaveLength(7)
	for (const doc of closingEntries(closingOptions.map(({ value }) => ({ type: value, number: '000001' })))) {
		const location = closingLocation(123, 'seller', doc.type)
		expect(location.query).toEqual({ dealId: '123', role: 'seller', closingType: doc.type })
		expect(tabFromRoute(location.hash)).toBe('3')
	}
	expect(tabFromRoute('#accompanyingDocuments')).toBe('3')
})

it('для повторов MVP выводит последний документ каждого типа', () => {
	const docs = closingEntries([null, { type: 'UPD', number: '001-01' }, { type: 'CMR', number: '001-02' },
		{ type: 'UPD', number: '001-03', name: 'Мой УПД' }])
	expect(docs.map(doc => doc.name)).toEqual(['Мой УПД', 'CMR № 001-02'])
})
