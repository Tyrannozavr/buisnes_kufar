import type { UnitOfMeasurement } from '../types/unitOfMeasurement'

// Порядок разделов из ТЗ. Названия, обозначения и состав берём из реестра.
const sections = [
  { title: 'Экономические единицы', codes: ['796', '616', '625', '704', '715', '736'] },
  { title: 'Длина', codes: ['003', '004', '006', '008', '018'] },
  { title: 'Площадь', codes: ['050', '051', '055', '061', '059'] },
  { title: 'Объём', codes: ['111', '112', '110', '113'] },
  { title: 'Масса', codes: ['161', '163', '166', '168'] },
]

function normalize(value: string) {
  return value.normalize('NFKC').toLowerCase().replace(/ё/g, 'е').trim()
}

export function okeiGroups(units: UnitOfMeasurement[], query: string) {
  const term = normalize(query)
  const groups = [...sections, { title: 'Другие единицы', codes: [] as string[] }]
    .map(({ title }) => ({ title, items: [] as UnitOfMeasurement[] }))
  for (const unit of units) {
    const index = sections.findIndex(section => section.codes.includes(unit.code))
    const group = groups[index === -1 ? sections.length : index]
    if (!term || [unit.code, unit.name, unit.symbol, group.title].some(value => normalize(value).includes(term))) {
      group.items.push(unit)
    }
  }
  return groups.filter(group => group.items.length)
}
