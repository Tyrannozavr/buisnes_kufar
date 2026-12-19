import type { CompanyDataFormState } from '../types/company'

export function registrationFields(type: string) {
  return type === 'ИП'
    ? { name: 'ОГРНИП', innLength: 12, ogrnLength: 15, requiresKpp: false }
    : { name: 'ОГРН', innLength: 10, ogrnLength: 13, requiresKpp: true }
}

type Registration = Pick<CompanyDataFormState, 'type' | 'inn' | 'ogrn' | 'kpp' | 'registrationDate'>

export function registrationErrors(data: Registration) {
  const fields = registrationFields(data.type)
  const errors: string[] = []
  const inn = String(data.inn ?? '').trim()
  const ogrn = String(data.ogrn ?? '').trim()
  if (inn.length !== fields.innLength || !/^\d+$/.test(inn)) errors.push(`ИНН: ${fields.innLength} цифр`)
  if (ogrn.length !== fields.ogrnLength || !/^\d+$/.test(ogrn)) errors.push(`${fields.name}: ${fields.ogrnLength} цифр`)
  if (fields.requiresKpp && String(data.kpp ?? '').trim().length !== 9) errors.push('КПП: 9 символов')
  if (!data.registrationDate) errors.push(`Введите дату присвоения ${fields.name}`)
  return errors
}
