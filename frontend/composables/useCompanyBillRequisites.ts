import { getMyCompany } from '~/api/companyOwner'
import type { CompanyResponse } from '~/types/company'
import type { OfficialsResponse } from '~/types/dealResponse'
import type { OfficialBill } from '~/types/bill'
import type { Company as DealCompany } from '~/types/dealState'
import { useUserStore } from '~/stores/user'
import { useDocumentContextStore } from '~/stores/documentContext'
import type { DocumentContextParty } from '~/types/documentContext'
import type { CompanyFillAddress } from '~/types/fillAddress'

const OWNER_POSITION = 'owner'

const REQUISITE_FIELDS: (keyof DealCompany)[] = [
	'companyName',
	'companyType',
	'fullName',
	'legalAddress',
	'productionAddress',
	'index',
	'inn',
	'kpp',
	'ogrn',
	'phone',
	'email',
	'accountNumber',
	'correspondentBankAccount',
	'bankName',
	'bic',
	'vatRate',
]

export const formatOfficialPosition = (position: string) =>
	position === OWNER_POSITION ? 'Владелец' : position

/** CompanyResponse (ЛК) → поля стороны сделки для бланка счёта */
export const mapCompanyResponseToDealParty = (company: CompanyResponse): DealCompany => ({
	companyName: company.name,
	companyType: company.type,
	fullName: company.full_name,
	companyId: company.id,
	phone: company.phone,
	email: company.email,
	legalAddress: company.legal_address,
	productionAddress: company.production_address ?? undefined,
	index: company.index ?? undefined,
	inn: company.inn ? Number(company.inn) || undefined : undefined,
	kpp: company.kpp,
	ogrn: company.ogrn,
	accountNumber: company.current_account_number ?? undefined,
	correspondentBankAccount: company.correspondent_bank_account ?? undefined,
	bankName: company.bank_name ?? undefined,
	bic: company.bic ?? undefined,
	vatRate: company.vat_rate ?? undefined,
})

export const mapCompanyOfficialsToBill = (officials: OfficialsResponse[]): OfficialBill[] =>
	officials.slice(0, 3).map((official) => ({
		id: official.id,
		position: formatOfficialPosition(official.position),
		name: official.full_name,
		isBase: official.is_base,
		baseDocument: official.base_document ?? '',
		baseDocumentName: official.base_document_name ?? '',
	}))

/**
 * Подмешивает реквизиты из ЛК. Пустые значения из ЛК не затирают уже подставленные
 * данные сделки (чтобы «Заполнить данными» работало при частично пустом профиле — §7.4).
 */
export const mergeDealPartyRequisites = (
	current: DealCompany,
	fresh: DealCompany,
): DealCompany => {
	const merged: DealCompany = { ...current }

	for (const field of REQUISITE_FIELDS) {
		const value = fresh[field]
		if (value !== undefined && value !== null && value !== '') {
			merged[field] = value as never
		}
	}

	return merged
}

const pickDefaultFillAddress = (
	addresses: CompanyFillAddress[],
	kind: 'loading' | 'receiving',
): string | undefined => {
	const ofKind = addresses.filter((a) => a.kind === kind)
	const preferred = ofKind.find((a) => a.is_default) ?? ofKind[0]
	return preferred?.address?.trim() || undefined
}

/**
 * Загрузка актуальных реквизитов компании из ЛК для бланка счёта.
 * Адреса из «Данные заполнения» подставляются в productionAddress.
 */
const partyFromContext = (
	cached: DocumentContextParty,
	fillKind: 'loading' | 'receiving',
): { party: DealCompany; officials: OfficialBill[] } => {
	const company = {
		id: cached.company_id,
		name: cached.name,
		type: cached.type,
		full_name: cached.full_name,
		phone: cached.phone,
		email: cached.email,
		legal_address: cached.legal_address,
		production_address: cached.production_address,
		index: cached.index,
		inn: cached.inn,
		kpp: cached.kpp,
		ogrn: cached.ogrn,
		current_account_number: cached.current_account_number,
		correspondent_bank_account: cached.correspondent_bank_account,
		bank_name: cached.bank_name,
		bic: cached.bic,
		vat_rate: cached.vat_rate,
		officials: cached.officials,
	} as CompanyResponse
	const party = mapCompanyResponseToDealParty(company)
	const addresses = (cached.fill_addresses ?? []) as CompanyFillAddress[]
	const fillAddr = pickDefaultFillAddress(addresses, fillKind)
	if (fillAddr) party.productionAddress = fillAddr
	return {
		party,
		officials: mapCompanyOfficialsToBill((cached.officials ?? []) as OfficialsResponse[]),
	}
}

export function useCompanyBillRequisites(companyId?: MaybeRef<number | undefined>) {
	const userStore = useUserStore()
	const documentContext = useDocumentContextStore()

	const loadBillRequisites = async (
		forCompanyId?: number,
		opts?: { fillKind?: 'loading' | 'receiving' },
	): Promise<{ party: DealCompany; officials: OfficialBill[] } | null> => {
		const targetId = forCompanyId ?? unref(companyId) ?? userStore.companyId
		if (!targetId) return null

		const fillKind = opts?.fillKind ?? 'loading'
		const cached = documentContext.partyByCompanyId(targetId)
		if (cached) return partyFromContext(cached, fillKind)

		if (targetId !== userStore.companyId) return null

		try {
			const company = await getMyCompany()
			const party = mapCompanyResponseToDealParty(company)

			try {
				const { $api } = useNuxtApp()
				const addresses = (await $api.get('/v1/company/me/fill-addresses')) as CompanyFillAddress[]
				const kind = opts?.fillKind ?? 'loading'
				const fillAddr = pickDefaultFillAddress(addresses ?? [], kind)
				if (fillAddr) {
					party.productionAddress = fillAddr
				}
			} catch {
				/* адреса заполнения опциональны */
			}

			return {
				party,
				officials: mapCompanyOfficialsToBill(company.officials ?? []),
			}
		} catch {
			return null
		}
	}

	return {
		loadBillRequisites,
		mapCompanyResponseToDealParty,
		mapCompanyOfficialsToBill,
		mergeDealPartyRequisites,
	}
}
