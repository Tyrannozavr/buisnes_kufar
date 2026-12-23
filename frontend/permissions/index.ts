import type { Deal } from '~/types/dealState'

export type DealSide = 'buyer' | 'seller'

export interface JwtClaims {
  sub: string
  company_id: number | null
  role: string | null
}

const decodePart = (part: string) => {
  const normalized = part.replace(/-/g, '+').replace(/_/g, '/')
  const padded = normalized + '='.repeat((4 - (normalized.length % 4)) % 4)
  const json = import.meta.client ? atob(padded) : Buffer.from(padded, 'base64').toString('utf8')
  return JSON.parse(json)
}

/** Читает claims access token без запроса в API. Подпись проверяет бэкенд. */
export function readJwtClaims(token?: string | null): JwtClaims | null {
  if (!token) return null
  const parts = token.split('.')
  if (parts.length < 2) return null
  try {
    const payload = decodePart(parts[1])
    const companyId = payload.company_id == null ? null : Number(payload.company_id)
    return {
      sub: String(payload.sub ?? ''),
      company_id: Number.isFinite(companyId) ? companyId : null,
      role: payload.role ? String(payload.role) : null,
    }
  } catch {
    return null
  }
}

export function accessToken(): string | null {
  if (import.meta.client) {
    const match = document.cookie.match(/(?:^|; )access_token=([^;]+)/)
    if (match?.[1]) return decodeURIComponent(match[1])
  }
  try {
    return useCookie('access_token').value || null
  } catch {
    return null
  }
}

export function jwtCompanyId(): number {
  return readJwtClaims(accessToken())?.company_id ?? 0
}

export function jwtUserRole(): string | null {
  return readJwtClaims(accessToken())?.role ?? null
}

type DealParties = {
  buyer?: { companyId?: number }
  seller?: { companyId?: number }
  buyer_company_id?: number
  seller_company_id?: number
  role?: DealSide
}

/** Сторона сделки по company_id из JWT, а не по query.role. */
export function dealSide(deal: DealParties | Deal | null | undefined, companyId = jwtCompanyId()): DealSide | null {
  if (!deal) return null
  if (!companyId) {
    // Старый токен без company_id: роль берём только с ответа API, не из URL.
    return deal.role === 'buyer' || deal.role === 'seller' ? deal.role : null
  }
  const buyerId = deal.buyer?.companyId ?? deal.buyer_company_id
  const sellerId = deal.seller?.companyId ?? deal.seller_company_id
  if (buyerId === companyId) return 'buyer'
  if (sellerId === companyId) return 'seller'
  return null
}

export function isDealBuyer(deal: DealParties | Deal | null | undefined, companyId?: number) {
  return dealSide(deal, companyId) === 'buyer'
}

export function isDealSeller(deal: DealParties | Deal | null | undefined, companyId?: number) {
  return dealSide(deal, companyId) === 'seller'
}

export function canFillDealDocuments(deal: DealParties | Deal | null | undefined, companyId?: number) {
  return isDealSeller(deal, companyId)
}

export function canSelectOrderPriceList(deal: DealParties | Deal | null | undefined, companyId?: number) {
  return isDealSeller(deal, companyId)
}

export function canEditSellerDocuments(deal: DealParties | Deal | null | undefined, companyId?: number) {
  return isDealSeller(deal, companyId)
}
