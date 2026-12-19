import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { useCountriesStore } from '../stores/countries'

describe('Справочник стран', () => {
  it('объединяет параллельные запросы и переиспользует даже пустой ответ', async () => {
    const store = useCountriesStore(createPinia())
    const fetchItems = vi.fn(async () => [])
    await Promise.all([store.load(fetchItems), store.load(fetchItems)])
    await store.load(fetchItems)
    expect(fetchItems).toHaveBeenCalledTimes(1)
    await useCountriesStore(createPinia()).load(fetchItems)
    expect(fetchItems).toHaveBeenCalledTimes(2)
  })

  it('после ошибки допускает повторную загрузку', async () => {
    const store = useCountriesStore(createPinia())
    await expect(store.load(async () => { throw new Error('offline') })).rejects.toThrow('offline')
    expect(store.items).toBeNull()
    await expect(store.load(async () => [])).resolves.toEqual([])
  })
})
