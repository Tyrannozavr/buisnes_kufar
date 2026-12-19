export interface PriceRow {
  product_id: number | null
  accounting_code: string | null
  article: string
  name: string
  price: number
  excise: number
}

export interface PriceList {
  id: number
  name: string
  items: PriceRow[]
}

export interface DealPriceList {
  price_list_id: number | null
  name: string | null
  items: PriceRow[]
  net_mass: number | null
  gross_mass: number | null
}

const base = '/v1/me/price-lists'
const dealPath = (id: number) => `/v1/purchases/deals/${id}/price-list`

export function usePriceListsApi() {
  const { $api } = useNuxtApp()
  return {
    list: (): Promise<PriceList[]> => $api.get(base),
    catalog: (): Promise<PriceRow[]> => $api.get(`${base}/catalog`),
    save: ({ id, name, items }: PriceList): Promise<PriceList> =>
      id ? $api.put(`${base}/${id}`, { name, items }) : $api.post(base, { name, items }),
    remove: (id: number) => $api.delete(`${base}/${id}`),
    current: (id: number): Promise<DealPriceList> => $api.get(dealPath(id)),
    select: (id: number, priceListId: number): Promise<DealPriceList> =>
      $api.put(dealPath(id), { price_list_id: priceListId }),
  }
}
