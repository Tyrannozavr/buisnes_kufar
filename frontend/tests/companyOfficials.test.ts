import { describe, expect, it } from 'vitest'
import type { CompanyOfficial } from '../types/company'
import { officialPayload, registryRows, splitCompanyOfficials, upsertOfficial } from '../utils/companyOfficials'

const employee: CompanyOfficial = {
  id: 1, company_id: 7, position: 'Главный бухгалтер', full_name: 'Иванов И.И.',
  is_base: true, base_document: 'приказа', base_document_name: '№ 77',
}
const director: CompanyOfficial = { ...employee, id: 2, role: 'director', position: 'Президент' }
const accountant: CompanyOfficial = { ...employee, id: 3, role: 'accountant' }

describe('Реестр должностных лиц', () => {
  it('разделяет по ролям независимо от совпадений должности', () => {
    const other = { ...employee, id: 4, role: null }
    expect(splitCompanyOfficials([employee, director, accountant, other])).toEqual({
      director, accountant, employees: [employee, other],
    })
  })

  it.each(['director', 'accountant'] as const)('назначает %s только при создании', role => {
    const draft = { position: ' Управляющий партнёр ', full_name: ' Петрова Анна ' }
    const fields = { position: 'Управляющий партнёр', full_name: 'Петрова Анна' }
    expect(officialPayload(draft, role, true)).toEqual({ ...fields, role })
    expect(officialPayload(draft, role)).toEqual(fields)
    expect(draft.position).toBe(' Управляющий партнёр ')
  })

  it('не принимает пустую должность или ФИО', () => {
    expect(officialPayload({ ...employee, position: '   ' })).toBeNull()
    expect(officialPayload({ ...employee, full_name: '' }, 'accountant')).toBeNull()
  })

  it('сохраняет произвольную должность с основанием без присвоения роли', () => {
    const { id, company_id, ...fields } = employee
    expect(officialPayload({ ...employee, position: ' Эксперт ' })).toEqual({
      ...fields, position: 'Эксперт', base_document_number: null, base_document_date: null,
    })
  })

  it('сохраняет номер и дату отдельно от названия для всех ролей', () => {
    for (const person of [employee, accountant, director]) {
      const draft = { ...person, base_document_number: ' 001/Б ', base_document_date: '2026-02-02' }
      expect(officialPayload(draft, person.role ?? undefined)).toMatchObject({
        base_document_name: '№ 77', base_document_number: '001/Б', base_document_date: '2026-02-02',
      })
    }
  })

  it('выводит сохранённые записи по ролям и скрывает отключённые основания', () => {
    const basis = { base_document_number: '001/Б', base_document_date: '2026-02-02' }
    const rows = registryRows([{ ...employee, ...basis, is_base: false }, accountant, { ...director, ...basis }])
    expect(rows.map(row => row.id)).toEqual([director.id, accountant.id, employee.id])
    expect(rows[0]).toMatchObject({ basis: 'приказа', number: '001/Б', date: '02.02.2026' })
    expect(rows[2]).toMatchObject({ basis: null, number: null, date: null })
    expect(registryRows([])).toEqual([])
  })

  it('добавляет и меняет одну запись без потери соседних строк', () => {
    const original = [director, employee]
    const registry = upsertOfficial(original, accountant)
    const updated = { ...employee, position: 'Эксперт' }
    expect(upsertOfficial(registry, updated)).toEqual([director, updated, accountant])
    expect(original).toEqual([director, employee])
  })
})
