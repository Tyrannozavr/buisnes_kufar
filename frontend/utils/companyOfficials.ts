import type { CompanyOfficial, CompanyOfficialBase } from '../types/company'
import type { OfficialRole } from '../types/dealResponse'

export function splitCompanyOfficials(people: CompanyOfficial[]) {
  return {
    director: people.find(person => person.role === 'director'),
    accountant: people.find(person => person.role === 'accountant'),
    employees: people.filter(person => !person.role),
  }
}

export function officialPayload(draft: CompanyOfficialBase, role?: OfficialRole, creating = false): CompanyOfficialBase | null {
  const position = draft.position.trim()
  const full_name = draft.full_name.trim()
  if (!position || !full_name) return null
  const fields = { position, full_name, ...(creating && role ? { role } : {}) }
  if (draft.is_base == null) return fields
  if (!draft.is_base) return { ...fields, is_base: false }
  return {
    ...fields, is_base: true,
    base_document: draft.base_document ?? '',
    base_document_name: draft.base_document_name ?? '',
    base_document_number: draft.base_document_number?.trim() || null,
    base_document_date: draft.base_document_date || null,
  }
}

export function registryRows(people: CompanyOfficial[]) {
  const { director, accountant, employees } = splitCompanyOfficials(people)
  return [director, accountant, ...employees]
    .filter((person): person is CompanyOfficial => !!person)
    .map(person => ({
      id: person.id,
      name: person.full_name,
      position: person.position,
      basis: person.is_base ? person.base_document || person.base_document_name : null,
      number: person.is_base ? person.base_document_number : null,
      date: person.is_base ? person.base_document_date?.split('-').reverse().join('.') : null,
    }))
}

export function upsertOfficial(people: CompanyOfficial[], saved: CompanyOfficial) {
  return people.some(person => person.id === saved.id)
    ? people.map(person => person.id === saved.id ? saved : person)
    : [...people, saved]
}
