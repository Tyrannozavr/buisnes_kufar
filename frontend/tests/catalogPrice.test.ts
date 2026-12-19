import { expect, it } from 'vitest'
import { catalogPrice } from '../utils/catalogPrice'

it('показывает ориентировочную цену с копейками и без лишних нулей', () => {
  expect(catalogPrice(15)).toBe('От 15 ₽')
  expect(catalogPrice(1260.05)).toBe('От 1 260,05 ₽')
})
