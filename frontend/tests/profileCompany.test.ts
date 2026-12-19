import { expect, it, vi } from 'vitest'
import { shareProfileLoad } from '../utils/profileCompany'
import type { CompanyResponse } from '../types/company'

it('меню и форма делят только незавершённую загрузку профиля', async () => {
  const load = vi.fn(async () => ({ id: 1 } as CompanyResponse))
  load.mockRejectedValueOnce(new Error('offline'))
  const shared = shareProfileLoad(load)
  await expect(Promise.all([shared(), shared()])).rejects.toThrow('offline')
  expect(load).toHaveBeenCalledTimes(1)
  const [menu, profile] = await Promise.all([shared(), shared()])
  expect(menu).toBe(profile)
  expect(load).toHaveBeenCalledTimes(2)
  await shared()
  expect(load).toHaveBeenCalledTimes(3)
})
