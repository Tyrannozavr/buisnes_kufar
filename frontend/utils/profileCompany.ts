import type { InjectionKey } from 'vue'
import type { CompanyResponse } from '../types/company'

type LoadCompany = () => Promise<CompanyResponse>

export const profileCompanyKey: InjectionKey<LoadCompany> = Symbol('profileCompany')

// Меню и форма монтируются одновременно. Не кешируем реквизиты после ответа.
export function shareProfileLoad(load: LoadCompany): LoadCompany {
  let pending: Promise<CompanyResponse> | undefined
  return () => {
    pending ??= load().finally(() => { pending = undefined })
    return pending
  }
}
