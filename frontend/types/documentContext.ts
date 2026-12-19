import type { TransportDocumentItem } from '~/types/transportDocument'
import type { OfficialRole } from './dealResponse'

/** Должностное лицо в пакете бланков заказа. */
export type DocumentContextOfficial = {
	id: number
	company_id: number
	role?: OfficialRole | null
	position: string
	full_name: string
	is_base: boolean
	base_document?: string | null
	base_document_name?: string | null
	base_document_number?: string | null
	base_document_date?: string | null
}

export type DocumentContextFillAddress = {
	id: number
	kind: string
	address: string
	is_default: boolean
}

/** Реквизиты одной стороны. Те же поля читают счёт, договор поставки и перевозка. */
export type DocumentContextParty = {
	company_id: number
	name: string
	type: string
	full_name: string
	city: string
	phone: string
	email: string
	legal_address: string
	production_address?: string | null
	index?: string | null
	inn?: string | null
	kpp?: string | null
	ogrn?: string | null
	current_account_number?: string | null
	correspondent_bank_account?: string | null
	bank_name?: string | null
	bic?: string | null
	vat_rate?: number | null
	officials: DocumentContextOfficial[]
	fill_addresses: DocumentContextFillAddress[]
}

export type DocumentContextResponse = {
	deal_id: number
	seller: DocumentContextParty
	buyer: DocumentContextParty
	carriers: DocumentContextParty[]
	transport_documents: TransportDocumentItem[]
	loaded_at?: string
}
