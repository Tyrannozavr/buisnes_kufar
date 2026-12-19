import { describe, expect, it } from 'vitest'
import type { PriceRow } from '../api/me/priceLists'
import { indexOrderPrices, lineAmount, orderTotal, sellerPriceDealId } from './orderPricing'

const row: PriceRow = {
  product_id: 12, article: 'A', name: 'Товар', accounting_code: null, price: 42, excise: 5,
}
const item = { name: 'Товар', article: 'A', units: 'шт', quantity: 2, price: null, amount: null }

describe('Доступ к прайсам', () => {
  const deal = { role: 'seller', seller: { companyId: 15 }, dealId: 8 } as const
  it('разрешает выбор только компании поставщика', () => {
    expect(sellerPriceDealId(deal, 15, 'seller')).toBe(8)
    expect(sellerPriceDealId(deal, 16, 'seller')).toBeNull()
    expect(sellerPriceDealId(deal, 15, 'buyer')).toBeNull()
    expect(sellerPriceDealId(undefined, 15, 'seller')).toBeNull()
  })
  it('не доверяет одной роли в URL', () => {
    expect(sellerPriceDealId({ ...deal, role: 'buyer' }, 15, 'seller')).toBeNull()
  })
})

describe('Подбор цены в заказе', () => {
  it('без прайса не берёт цену из каталога', () => {
    expect(indexOrderPrices([])(row)).toBeNull()
  })
  it('находит карточку по id даже при редактировании названия и артикула', () => {
    const priceFor = indexOrderPrices([{ ...row, article: 'B', name: 'Другое' }])
    expect(priceFor(row)).toBe(42)
    expect(priceFor({ ...row, product_id: 14, article: 'B' })).toBeNull()
  })
  it('для старых строк допускает только однозначный артикул', () => {
    expect(indexOrderPrices([row])(item)).toBe(42)
    expect(indexOrderPrices([row, { ...row, product_id: 14 }])(item)).toBeNull()
  })
  it('поддерживает ручные строки по артикулу или имени без артикула', () => {
    const priceFor = indexOrderPrices([
      { ...row, product_id: null }, { ...row, product_id: null, article: '', price: 0 },
    ])
    expect(priceFor(row)).toBe(42)
    expect(priceFor({ ...item, article: '' })).toBe(0)
    expect(priceFor({ ...item, article: 'Z' })).toBeNull()
  })
})

describe('Расчёт заказа', () => {
  it('оставляет пустые поля, отличает ноль от отсутствующей цены', () => {
    expect(lineAmount(item)).toBeNull()
    expect(orderTotal([item])).toBeUndefined()
    expect(orderTotal([])).toBeUndefined()
    expect(orderTotal([{ ...item, price: 0 }])).toBe(0)
  })
  it('сохраняет старые цены без прайса, считает по количеству и добавляет НДС один раз', () => {
    const legacy = { ...item, price: 15, amount: 20 }
    expect(lineAmount(legacy)).toBe(30)
    expect(orderTotal([item, legacy])).toBe(30)
    expect(orderTotal([item, legacy], 20)).toBe(36)
  })
  it('при смене прайса очищает пропущенные позиции и не прибавляет акциз к цене', () => {
    const priceFor = indexOrderPrices([row])
    expect(orderTotal([{ ...item, price: priceFor(item), quantity: 1.5 }])).toBe(63)
    expect(indexOrderPrices([])({ ...item, product_id: 12 })).toBeNull()
  })
})
