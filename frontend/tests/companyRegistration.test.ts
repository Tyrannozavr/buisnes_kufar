import { expect, it } from 'vitest'
import { registrationErrors, registrationFields } from '../utils/companyRegistration'

const ip = { type: 'ИП', inn: '770708389516', ogrn: '326770000000016', kpp: '', registrationDate: '2026-02-21' }

it('принимает ИП без КПП и показывает ОГРНИП', () => {
  expect(registrationFields(ip.type)).toMatchObject({ name: 'ОГРНИП', requiresKpp: false })
  expect(registrationErrors(ip)).toEqual([])
})

it('не принимает реквизиты ООО вместо ИП', () => {
  expect(registrationErrors({ ...ip, inn: '7707083895', ogrn: '1027700132197' }))
    .toEqual(['ИНН: 12 цифр', 'ОГРНИП: 15 цифр'])
})

it('при возврате к ООО снова требует КПП', () => {
  const company = { ...ip, type: 'ООО', inn: '7707083895', ogrn: '1027700132197' }
  expect(registrationFields(company.type).name).toBe('ОГРН')
  expect(registrationErrors(company)).toEqual(['КПП: 9 символов'])
  expect(registrationErrors({ ...company, kpp: '770701003' })).toEqual([])
})
