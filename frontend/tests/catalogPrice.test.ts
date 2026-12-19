import { expect, it } from 'vitest'
import { catalogPrice } from '../utils/catalogPrice'

it('показывает ориентировочную цену с копейками и без лишних нулей', () => {
  expect(catalogPrice(15)).toBe('От 15 ₽')
  expect(catalogPrice(320.5)).toBe('От 320,50 ₽')
  expect(catalogPrice(320.05)).toBe('От 320,05 ₽')
  expect(catalogPrice(1260.05)).toBe('От 1 260,05 ₽')
})
