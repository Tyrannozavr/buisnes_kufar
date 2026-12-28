import type { ComputedRef, InjectionKey } from 'vue'
import type { Deal } from '~/types/dealState'
import { usePriceListsApi, type DealPriceList, type PriceList } from '~/api/me/priceLists'
import { canSelectOrderPriceList } from '~/permissions'
import { indexOrderPrices, orderTotal } from '~/utils/orderPricing'

const key: InjectionKey<ReturnType<typeof createOrderPrices>> = Symbol('order-prices')

function createOrderPrices(currentDeal: ComputedRef<Deal | undefined | null>) {
  const api = usePriceListsApi()
  const sellerDealId = computed(() =>
    canSelectOrderPriceList(currentDeal.value) ? currentDeal.value!.dealId : null)
  const snapshot = shallowRef<DealPriceList>()
  const lists = shallowRef<PriceList[]>()
  const applied = shallowRef<DealPriceList>()
  const priceFor = computed(() => indexOrderPrices(snapshot.value?.items ?? []))
  const pending = ref(false)
  const pickerOpenRequest = ref(0)
  const toast = useToast()
  let generation = 0
  watch(sellerDealId, () => {
    generation++
    snapshot.value = lists.value = applied.value = undefined
    pending.value = false
    pickerOpenRequest.value = 0
  }, { flush: 'sync' })

  async function request<T>(action: (id: number) => Promise<T>, commit: (data: T) => void, message: string) {
    const id = sellerDealId.value
    if (!id || pending.value) return
    const token = generation
    pending.value = true
    try {
      const data = await action(id)
      if (generation !== token) return
      commit(data)
      return true
    } catch {
      if (generation === token) toast.add({ title: message, color: 'error' })
    } finally {
      if (generation === token) pending.value = false
    }
  }

  function load() {
    if (snapshot.value) return
    return request(api.current, data => { snapshot.value = data }, 'Не удалось загрузить прайс заказа')
  }

  function loadLists() {
    if (lists.value) return true
    return request(api.list, data => { lists.value = data }, 'Не удалось загрузить прайс-листы')
  }

  function select(priceListId: number) {
    return request(id => api.select(id, priceListId), selection => {
      snapshot.value = applied.value = selection
      const deal = currentDeal.value!
      // PUT уже изменил цены сохранённых позиций. Локальные правки бланка остаются отдельно.
      const items = deal.product.productList
      for (const item of items) item.price = priceFor.value(item)
      deal.totalAmountExclVat = orderTotal(items) ?? 0
      deal.product.amountVatRate = deal.amountWithVatRate
        ? deal.totalAmountExclVat * (deal.seller.vatRate ?? 0) / 100 : 0
    }, 'Не удалось выбрать прайс-лист')
  }
  function requestPicker() {
    if (sellerDealId.value) pickerOpenRequest.value++
  }

  return { sellerDealId, snapshot, pending, applied, priceFor, lists, pickerOpenRequest, load, loadLists, select, requestPicker }
}

export function provideOrderPrices(deal: ComputedRef<Deal | undefined | null>) {
  provide(key, createOrderPrices(deal))
}

export const useOrderPrices = () => inject(key)!
