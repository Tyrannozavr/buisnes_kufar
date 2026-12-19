import type { PriceRow } from '../api/me/priceLists'
import type { Deal, ProductItem } from '../types/dealState'

type Identity = Pick<ProductItem, 'product_id' | 'name' | 'article'>

export function sellerPriceDealId(deal: Pick<Deal, 'role' | 'seller' | 'dealId'> | null | undefined,
  companyId: number, role: unknown) {
  return deal && role === 'seller' && deal.role === 'seller' && companyId && companyId === deal.seller.companyId
    ? deal.dealId : null
}

/** Те же приоритеты, что у PriceIndex на сервере. Не угадываем цену по дублирующемуся артикулу. */
export function indexOrderPrices(rows: PriceRow[]) {
  const byId = new Map<number, PriceRow>()
  const byArticle = new Map<string, PriceRow | null>()
  const manual = new Map<string, PriceRow>()
  for (const row of rows) {
    if (row.product_id != null) byId.set(row.product_id, row)
    if (row.article) byArticle.set(row.article, byArticle.has(row.article) ? null : row)
    else if (row.product_id == null) manual.set(row.name, row)
  }
  return (item: Identity): number | null => {
    if (item.product_id != null && byId.has(item.product_id)) return byId.get(item.product_id)!.price
    if (!item.article && item.product_id == null) return manual.get(item.name.trim())?.price ?? null
    const row = byArticle.get(item.article)
    return row && (item.product_id == null || row.product_id == null) ? row.price : null
  }
}

export function lineAmount({ price, quantity }: Pick<ProductItem, 'quantity' | 'price'>) {
  return price != null && Number.isFinite(price) && Number.isFinite(quantity) ? quantity * price : null
}

export function orderTotal(items: ProductItem[], vatRate = 0) {
  let subtotal: number | undefined
  for (const item of items) {
    const amount = lineAmount(item)
    if (amount != null) subtotal = (subtotal ?? 0) + amount
  }
  return subtotal == null ? undefined : subtotal + subtotal * vatRate / 100
}
