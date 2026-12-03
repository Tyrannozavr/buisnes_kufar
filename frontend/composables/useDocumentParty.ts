import { getMyCompany } from '~/api/companyOwner'
import { useCompaniesApi } from '~/api/companies'
import { useDocumentContextStore } from '~/stores/documentContext'
import { useUserStore } from '~/stores/user'

/**
 * Реквизиты стороны для бланка.
 * Если редактор уже загрузил пакет заказа — берём его из Pinia.
 * Иначе (бланк открыт вне редактора) один раз читаем карточку компании.
 * Следующие документы (акт, счёт-фактура) должны пользоваться этим же helper.
 */
export function useDocumentParty() {
	const context = useDocumentContextStore()
	const userStore = useUserStore()
	const { getCompanyById } = useCompaniesApi()

	const companyRecord = async (
		companyId: number | null | undefined,
	): Promise<Record<string, any> | null> => {
		if (!companyId) return null
		const cached = context.companyRecord(companyId)
		if (cached) return cached
		try {
			return (await getCompanyById(companyId, false)) as Record<string, any>
		} catch {
			return null
		}
	}

	const myCompanyRecord = async (): Promise<Record<string, any> | null> => {
		if (userStore.companyId) {
			const cached = context.companyRecord(userStore.companyId)
			if (cached) return cached
		}
		try {
			return (await getMyCompany()) as unknown as Record<string, any>
		} catch {
			return null
		}
	}

	return {
		companyRecord,
		myCompanyRecord,
	}
}
