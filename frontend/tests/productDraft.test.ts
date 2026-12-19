import { expect, it } from 'vitest'
import type { Product } from '../types/product'
import { productDraft } from '../utils/productDraft'

it('отмена редактирования услуги не меняет исходные характеристики и изображения', () => {
  const service = {
    type: 'Услуга',
    characteristics: [{ name: 'Срок', value: '1 день' }],
    images: ['photo.jpg'],
    unit_of_measurement: 'ч',
  } as Product
  const draft = productDraft(service)
  draft.characteristics[0]!.value = '3 дня'
  draft.images.pop()
  expect(productDraft(service)).toMatchObject(service)
  expect(service.characteristics[0]!.value).toBe('1 день')
  expect(service.images).toEqual(['photo.jpg'])
})

it('новый товар не наследует черновик предыдущей карточки', () => {
  const first = productDraft()
  first.characteristics.push({ name: 'Размер', value: 'М' })
  first.images.push('blob:preview')
  expect(productDraft()).toMatchObject({
    type: 'Товар', unit_of_measurement: 'шт', characteristics: [], images: [], selectedFiles: [],
  })
})
