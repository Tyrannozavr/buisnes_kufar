import { defineStore } from 'pinia'
import { usePurchasesApi } from '~/api/purchases'
import type { DocumentContextParty, DocumentContextResponse } from '~/types/documentContext'
import type { TransportDocumentItem } from '~/types/transportDocument'

/**
 * Пакет данных бланков одного заказа.
 * Редактор загружает его один раз. Счёт, договор поставки, акт, счёт-фактура
 * и перевозка читают стороны отсюда и не ходят в карточку компании заново.
 */
export const useDocumentContextStore = defineStore('documentContext', () => {
	const dealId = ref<number | null>(null)
	const seller = ref<DocumentContextParty | null>(null)
	const buyer = ref<DocumentContextParty | null>(null)
	const carriers = ref<DocumentContextParty[]>([])
	const transportDocuments = ref<TransportDocumentItem[]>([])

	const apply = (data: DocumentContextResponse) => {
		dealId.value = data.deal_id
		seller.value = data.seller
		buyer.value = data.buyer
		carriers.value = data.carriers ?? []
		transportDocuments.value = data.transport_documents ?? []
	}

	const load = async (id: number, opts?: { force?: boolean }) => {
		if (!id) return
		if (!opts?.force && dealId.value === id && seller.value) return
		const data = await usePurchasesApi().getDocumentContext(id)
		apply(data)
	}

	const partyByCompanyId = (companyId: number): DocumentContextParty | null => {
		if (!companyId) return null
		if (seller.value?.company_id === companyId) return seller.value
		if (buyer.value?.company_id === companyId) return buyer.value
		return carriers.value.find((party) => party.company_id === companyId) ?? null
	}

	/** Карточка компании в форме, которую уже понимают partyFromCompany и бланки. */
	const companyRecord = (companyId: number): Record<string, any> | null => {
		const party = partyByCompanyId(companyId)
		if (!party) return null
		return {
			...party,
			id: party.company_id,
			officials: (party.officials ?? []).map((official) => ({ ...official })),
			fill_addresses: (party.fill_addresses ?? []).map((address) => ({ ...address })),
		}
	}

	const transportDocument = (documentId: number): TransportDocumentItem | null =>
		transportDocuments.value.find((doc) => doc.id === documentId) ?? null

	const rememberTransportDocument = (doc: TransportDocumentItem) => {
		const index = transportDocuments.value.findIndex((item) => item.id === doc.id)
		if (index >= 0) {
			transportDocuments.value[index] = doc
			return
		}
		transportDocuments.value.push(doc)
	}

	/**
	 * Адреса заполнения стороны. null — пакет этого заказа ещё не загружен
	 * (вызывающий код может сходить в сеть). Пустой массив — адресов нет.
	 */
	const fillAddresses = (
		forDealId: number,
		party: 'buyer' | 'seller',
		kind: string,
	) => {
		if (dealId.value !== forDealId || !seller.value || !buyer.value) return null
		const source = party === 'buyer' ? buyer.value : seller.value
		return (source.fill_addresses ?? [])
			.filter((address) => address.kind === kind)
			.map((address) => ({
				id: address.id,
				company_id: source.company_id,
				kind: address.kind,
				address: address.address,
				is_default: address.is_default,
			}))
	}

	return {
		dealId,
		seller,
		buyer,
		carriers,
		transportDocuments,
		load,
		partyByCompanyId,
		companyRecord,
		transportDocument,
		rememberTransportDocument,
		fillAddresses,
	}
})
