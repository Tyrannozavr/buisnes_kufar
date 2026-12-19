import { defineStore } from 'pinia'
import { shallowRef } from 'vue'
import type { LocationItem } from '../types/location'

export const useCountriesStore = defineStore('countries', () => {
  const items = shallowRef<LocationItem[] | null>(null)
  // Один запрос для всех полей адреса. Promise не попадает в состояние SSR.
  let pending: Promise<LocationItem[]> | undefined

  function load(fetchItems: () => Promise<LocationItem[]>) {
    if (items.value !== null) return Promise.resolve(items.value)
    pending ??= fetchItems()
      .then(result => {
        items.value = result
        return result
      })
      .finally(() => { pending = undefined })
    return pending
  }

  return { items, load }
})
