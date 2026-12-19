import { expect, it } from 'vitest'
import { okeiGroups } from '../utils/okeiRegistry'

const units = [
  { id: 1, code: '003', name: 'Миллиметр', symbol: 'мм' },
  { id: 2, code: '111', name: 'Миллилитр', symbol: 'мл' },
  { id: 3, code: '111', name: 'Кубический сантиметр', symbol: 'см³' },
  { id: 4, code: '999', name: 'Другая единица', symbol: 'ед' },
]

it('ищет по коду, названию, категории и обозначению без потери ведущих нулей', () => {
  for (const query of ['003', ' МИЛЛИМЕТР ', 'мм', 'длина']) {
    expect(okeiGroups(units, query)).toEqual([{ title: 'Длина', items: [units[0]] }])
  }
  expect(okeiGroups(units, 'см3')[0].items).toEqual([units[2]])
  expect(okeiGroups(units, 'объем')[0].items).toHaveLength(2)
})

it('не склеивает записи с одним кодом и показывает дополнительные единицы', () => {
  expect(okeiGroups(units, '111')[0].items).toEqual(units.slice(1, 3))
  expect(okeiGroups(units, '').flatMap(group => group.items)).toEqual(units)
  expect(okeiGroups(units, 'нет такой единицы')).toEqual([])
  expect(okeiGroups([], '')).toEqual([])
})
