import { describe, expect, it } from 'vitest'
import { canSelectOrderPriceList, dealSide, isDealBuyer, isDealSeller, readJwtClaims } from './index'

const deal = {
  buyer: { companyId: 2 },
  seller: { companyId: 1 },
  role: 'seller' as const,
}

describe('JWT claims', () => {
  it('читает company_id и role без запроса', () => {
    const payload = Buffer.from(JSON.stringify({ sub: '7', company_id: 1, role: 'owner' })).toString('base64url')
    expect(readJwtClaims(`aaa.${payload}.sig`)).toEqual({ sub: '7', company_id: 1, role: 'owner' })
  })
})

describe('Права сделки', () => {
  it('определяет сторону по company_id из JWT', () => {
    expect(dealSide(deal, 1)).toBe('seller')
    expect(dealSide(deal, 2)).toBe('buyer')
    expect(isDealSeller(deal, 1)).toBe(true)
    expect(isDealBuyer(deal, 2)).toBe(true)
    expect(canSelectOrderPriceList(deal, 2)).toBe(false)
  })

  it('не считает чужую компанию участником', () => {
    expect(dealSide({ buyer: { companyId: 2 }, seller: { companyId: 1 }, role: 'seller' }, 9)).toBeNull()
  })
})
