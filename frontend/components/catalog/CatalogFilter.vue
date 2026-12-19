<script setup lang="ts">
import type { ProductSearchParams, ServiceSearchParams } from '~/types/filters'
import { useProductFilters, useServiceFilters } from '~/api/filters'

type CityOption = { id: number; name: string }

const props = defineProps<{
  type: 'products' | 'services' | 'companies'
  title?: string
  locationPrefix?: string
}>()

const emit = defineEmits<{
  (e: 'search', params: ProductSearchParams | ServiceSearchParams): void
}>()

const { getProductFilters } = useProductFilters()
const { getServiceFilters } = useServiceFilters()
const { $api } = useNuxtApp()

const filtersLoading = ref(false)
const filtersError = ref<string | null>(null)

const route = useRoute()
const parseCityIds = (value: unknown) => {
  if (typeof value !== 'string' || !value) return []
  return value.split(',').map(id => parseInt(id, 10)).filter(id => !Number.isNaN(id))
}
const parseOptionalNumber = (value: unknown) => {
  if (typeof value !== 'string' || !value) return null
  const parsed = parseFloat(value)
  return Number.isFinite(parsed) ? parsed : null
}

const searchQuery = ref(typeof route.query.search === 'string' ? route.query.search : '')
const selectedCities = ref<number[]>(parseCityIds(route.query.cities))
const minPrice = ref<number | null>(parseOptionalNumber(route.query.minPrice))
const maxPrice = ref<number | null>(parseOptionalNumber(route.query.maxPrice))
const inStock = ref(route.query.inStock === 'true')

const appliedFilters = ref({
  search: searchQuery.value,
  cities: [...selectedCities.value],
  minPrice: minPrice.value,
  maxPrice: maxPrice.value,
  inStock: inStock.value
})

const PRICE_BOUND_FALLBACK_MIN = 0
const PRICE_BOUND_FALLBACK_MAX = 20_000
const catalogPriceMin = ref(PRICE_BOUND_FALLBACK_MIN)
const catalogPriceMax = ref(PRICE_BOUND_FALLBACK_MAX)

const priceBoundMin = computed(() => catalogPriceMin.value)
const priceBoundMax = computed(() => {
  const typedMax = Math.max(Number(minPrice.value) || 0, Number(maxPrice.value) || 0)
  return Math.max(catalogPriceMax.value, Math.ceil(typedMax), priceBoundMin.value)
})

const priceOpen = ref(false)
const cityOpen = ref(false)
const cityQuery = ref('')

const draftMin = ref(priceBoundMin.value)
const draftMax = ref(priceBoundMax.value)
const draftMinInput = ref('')
const draftMaxInput = ref('')

const citiesData = ref<any>(null)
const citiesLoading = ref(false)
const citiesError = ref<string | null>(null)

const nameFieldLabel = computed(() => {
  if (props.type === 'products') return 'Название товара'
  if (props.type === 'companies') return 'Название компании'
  return 'Название услуги'
})

const namePlaceholder = computed(() => {
  if (props.type === 'products') return 'Поиск по названию'
  if (props.type === 'companies') return 'Поиск по названию компании'
  return 'Поиск по названию услуги'
})

const stockLabel = computed(() => (props.type === 'products' ? 'В наличии' : 'Доступно'))

const formatPrice = (value: number) => Math.round(value).toLocaleString('ru-RU')

const parsePriceInput = (value: string) => {
  const digits = value.replace(/[^\d]/g, '')
  if (!digits) return null
  return Number(digits)
}

const flattenCities = (data: any): CityOption[] => {
  const cities: CityOption[] = []
  const seen = new Set<number>()
  for (const country of data?.countries || []) {
    for (const fd of country.federal_districts || []) {
      for (const region of fd.regions || []) {
        for (const city of region.cities || []) {
          if (typeof city?.id !== 'number' || seen.has(city.id)) continue
          seen.add(city.id)
          cities.push({ id: city.id, name: String(city.name || '') })
        }
      }
    }
  }
  return cities.sort((a, b) => a.name.localeCompare(b.name, 'ru'))
}

const cityOptions = computed(() => flattenCities(citiesData.value))

const filteredCities = computed(() => {
  const query = cityQuery.value.trim().toLocaleLowerCase('ru')
  if (!query) return cityOptions.value
  return cityOptions.value.filter(city => city.name.toLocaleLowerCase('ru').includes(query))
})

const showCitySearch = computed(() => cityOptions.value.length > 6)

const findCityName = (id: number): string | null => {
  return cityOptions.value.find(city => city.id === id)?.name || null
}

const isPriceActive = computed(() => appliedFilters.value.minPrice != null || appliedFilters.value.maxPrice != null)
const isCityActive = computed(() => appliedFilters.value.cities.length > 0)
const isStockActive = computed(() => Boolean(appliedFilters.value.inStock))

const hasActiveFilters = computed(() => isPriceActive.value || isCityActive.value || isStockActive.value)

const priceButtonLabel = computed(() => {
  const from = appliedFilters.value.minPrice
  const to = appliedFilters.value.maxPrice
  if (from == null && to == null) return 'Цена, ₽'
  if (from != null && to != null) return `${formatPrice(from)} – ${formatPrice(to)} ₽`
  if (from != null) return `От ${formatPrice(from)} ₽`
  return `До ${formatPrice(to as number)} ₽`
})

const citiesButtonLabel = computed(() => {
  if (appliedFilters.value.cities.length === 0) return 'Все города'
  if (appliedFilters.value.cities.length === 1) {
    return findCityName(appliedFilters.value.cities[0]) || '1 город'
  }
  return `Города: ${appliedFilters.value.cities.length}`
})

const selectedCityId = computed(() => (
  selectedCities.value.length === 1 ? selectedCities.value[0] : null
))

const draftRange = computed({
  get: (): number[] => [draftMin.value, draftMax.value],
  set: (value: number[]) => {
    const [from, to] = value
    draftMin.value = from
    draftMax.value = to
    draftMinInput.value = formatPrice(from)
    draftMaxInput.value = formatPrice(to)
  }
})

const priceDraftError = computed(() => {
  if (draftMin.value < 0 || draftMax.value < 0) return 'Цена не может быть отрицательной'
  if (draftMin.value > draftMax.value) return 'Минимальная цена не должна превышать максимальную'
  return ''
})

const canApplyPrice = computed(() => !priceDraftError.value)

const normalizePriceFilters = () => {
  if (minPrice.value != null && minPrice.value <= priceBoundMin.value) {
    minPrice.value = null
  }
  if (maxPrice.value != null && maxPrice.value >= catalogPriceMax.value) {
    maxPrice.value = null
  }
}

const snapshotApplied = () => {
  appliedFilters.value = {
    search: searchQuery.value,
    cities: [...selectedCities.value],
    minPrice: minPrice.value,
    maxPrice: maxPrice.value,
    inStock: inStock.value
  }
}

const toOptionalNumber = (value: unknown) => {
  if (value === null || value === undefined || value === '') return undefined
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : undefined
}

const handleSearch = () => {
  const params = {
    search: searchQuery.value,
    cities: selectedCities.value,
    minPrice: toOptionalNumber(minPrice.value),
    maxPrice: toOptionalNumber(maxPrice.value),
    inStock: inStock.value || undefined
  }

  snapshotApplied()
  emit('search', params)
}

const clearSearchQuery = () => {
  searchQuery.value = ''
}

const syncDraftInputs = () => {
  draftMinInput.value = formatPrice(draftMin.value)
  draftMaxInput.value = formatPrice(draftMax.value)
}

const resetPriceDraftToBounds = () => {
  draftMin.value = priceBoundMin.value
  draftMax.value = priceBoundMax.value
  syncDraftInputs()
}

const initPriceDraft = () => {
  draftMin.value = minPrice.value == null ? priceBoundMin.value : Math.max(priceBoundMin.value, Math.round(minPrice.value))
  draftMax.value = maxPrice.value == null ? priceBoundMax.value : Math.max(draftMin.value, Math.round(maxPrice.value))
  if (draftMax.value > priceBoundMax.value) {
    draftMax.value = priceBoundMax.value
  }
  syncDraftInputs()
}

const applyDraftMinInput = () => {
  const parsed = parsePriceInput(draftMinInput.value)
  draftMin.value = parsed == null ? priceBoundMin.value : parsed
  draftMinInput.value = formatPrice(draftMin.value)
}

const applyDraftMaxInput = () => {
  const parsed = parsePriceInput(draftMaxInput.value)
  draftMax.value = parsed == null ? priceBoundMax.value : parsed
  draftMaxInput.value = formatPrice(draftMax.value)
}

const onDraftMinInput = (value: string) => {
  draftMinInput.value = value
  const parsed = parsePriceInput(value)
  if (parsed != null) draftMin.value = parsed
}

const onDraftMaxInput = (value: string) => {
  draftMaxInput.value = value
  const parsed = parsePriceInput(value)
  if (parsed != null) draftMax.value = parsed
}

const applyPriceFilter = () => {
  applyDraftMinInput()
  applyDraftMaxInput()
  if (!canApplyPrice.value) return

  const from = draftMin.value
  const to = draftMax.value
  minPrice.value = from <= priceBoundMin.value ? null : from
  maxPrice.value = to >= priceBoundMax.value ? null : to
  priceOpen.value = false
  handleSearch()
}

const clearPriceFilter = () => {
  minPrice.value = null
  maxPrice.value = null
  priceOpen.value = false
  handleSearch()
}

const selectCity = (cityId: number | null) => {
  selectedCities.value = cityId == null ? [] : [cityId]
  cityOpen.value = false
  handleSearch()
}

const clearCityFilter = () => {
  selectedCities.value = []
  cityOpen.value = false
  handleSearch()
}

const toggleStock = () => {
  inStock.value = !inStock.value
  handleSearch()
}

const handleResetFilters = () => {
  selectedCities.value = []
  minPrice.value = null
  maxPrice.value = null
  inStock.value = false
  priceOpen.value = false
  cityOpen.value = false
  handleSearch()
}

const loadCitiesData = async () => {
  citiesLoading.value = true
  citiesError.value = null

  try {
    let endpoint = '/v1/cities-filter/'
    if (props.type === 'products') {
      endpoint += 'products'
    } else if (props.type === 'services') {
      endpoint += 'services'
    } else if (props.type === 'companies') {
      endpoint += 'companies'
    } else {
      endpoint += 'products'
    }

    citiesData.value = await $api.get(endpoint)
  } catch (e) {
    citiesError.value = 'Ошибка загрузки данных о городах'
    console.error('Error fetching cities data:', e)
  } finally {
    citiesLoading.value = false
  }
}

const loadPriceBounds = async () => {
  try {
    const data = props.type === 'services'
      ? await getServiceFilters()
      : await getProductFilters()
    const min = Number(data.min_price)
    const max = Number(data.max_price)
    if (Number.isFinite(min) && min >= 0) {
      catalogPriceMin.value = Math.floor(min)
    }
    if (Number.isFinite(max) && max > 0) {
      catalogPriceMax.value = Math.ceil(max)
    }
    if (catalogPriceMax.value < catalogPriceMin.value) {
      catalogPriceMax.value = catalogPriceMin.value
    }
  } catch (e) {
    console.error('Error fetching catalog price bounds:', e)
  }
}

watch(priceOpen, (open) => {
  if (open) {
    cityOpen.value = false
    initPriceDraft()
  }
})

watch(cityOpen, (open) => {
  if (open) {
    priceOpen.value = false
    cityQuery.value = ''
  }
})

watch([priceBoundMin, priceBoundMax], () => {
  if (!priceOpen.value) return
  if (minPrice.value == null) draftMin.value = priceBoundMin.value
  if (maxPrice.value == null) draftMax.value = priceBoundMax.value
  syncDraftInputs()
})

onMounted(async () => {
  await Promise.all([loadCitiesData(), loadPriceBounds()])
  normalizePriceFilters()
  snapshotApplied()
})
</script>

<template>
  <div class="catalog-filter mb-6">
    <div v-if="filtersLoading" class="flex justify-center py-8">
      <UIcon name="i-lucide-loader-circle" class="h-6 w-6 animate-spin" />
    </div>

    <div v-else-if="filtersError" class="py-4 text-center text-red-500">
      {{ filtersError }}
    </div>

    <form v-else class="flex flex-col gap-3" @submit.prevent="handleSearch">
      <div class="flex items-center gap-2">
        <div class="filter-search min-w-0 flex-1">
          <UInput
            v-model="searchQuery"
            size="lg"
            icon="i-lucide-search"
            :placeholder="namePlaceholder"
            :aria-label="nameFieldLabel"
            class="w-full"
            :ui="{ root: 'w-full', base: 'h-10' }"
          >
            <template v-if="searchQuery" #trailing>
              <button
                type="button"
                class="search-clear"
                aria-label="Очистить поиск"
                @click="clearSearchQuery"
              >
                <UIcon name="i-lucide-x" class="h-4 w-4" />
              </button>
            </template>
          </UInput>
        </div>

        <UButton
          type="submit"
          color="primary"
          size="lg"
          class="h-10 shrink-0 cursor-pointer px-4 sm:px-5"
        >
          Найти
        </UButton>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div
          class="filter-chip"
          :class="{
            'is-active': isPriceActive,
            'is-open': priceOpen
          }"
        >
          <UPopover
            v-model:open="priceOpen"
            :content="{ side: 'bottom', align: 'start', sideOffset: 8, collisionPadding: 12 }"
            :ui="{ content: 'catalog-filter-popover p-0 shadow-md ring-0' }"
          >
            <button
              type="button"
              class="filter-chip-main"
              :aria-expanded="priceOpen"
              aria-haspopup="dialog"
              :aria-label="isPriceActive ? `Цена: ${priceButtonLabel}` : 'Цена, ₽'"
            >
              <span class="truncate">{{ priceButtonLabel }}</span>
              <UIcon
                v-if="!isPriceActive"
                name="i-lucide-chevron-down"
                class="filter-chip-chevron h-4 w-4 shrink-0"
                :class="{ 'is-open': priceOpen }"
              />
            </button>

            <template #content>
              <div class="price-popover" role="dialog" aria-labelledby="catalog-price-title">
                <p id="catalog-price-title" class="price-popover-title">Цена, ₽</p>

                <div class="price-fields">
                  <label class="price-field">
                    <span>От</span>
                    <input
                      :value="draftMinInput"
                      type="text"
                      inputmode="numeric"
                      autocomplete="off"
                      aria-label="Цена от"
                      @input="onDraftMinInput(($event.target as HTMLInputElement).value)"
                      @blur="applyDraftMinInput"
                      @keydown.enter.prevent="applyPriceFilter"
                    >
                  </label>
                  <label class="price-field">
                    <span>До</span>
                    <input
                      :value="draftMaxInput"
                      type="text"
                      inputmode="numeric"
                      autocomplete="off"
                      aria-label="Цена до"
                      @input="onDraftMaxInput(($event.target as HTMLInputElement).value)"
                      @blur="applyDraftMaxInput"
                      @keydown.enter.prevent="applyPriceFilter"
                    >
                  </label>
                </div>

                <USlider
                  v-model="draftRange"
                  :min="priceBoundMin"
                  :max="priceBoundMax"
                  :step="1"
                  class="price-slider"
                  aria-label="Диапазон цены"
                />

                <p v-if="priceDraftError" class="price-error" role="alert">
                  {{ priceDraftError }}
                </p>

                <div class="price-actions">
                  <button
                    type="button"
                    class="price-reset"
                    @click="resetPriceDraftToBounds"
                  >
                    Сбросить
                  </button>
                  <UButton
                    type="button"
                    color="primary"
                    size="sm"
                    class="cursor-pointer"
                    :disabled="!canApplyPrice"
                    @click="applyPriceFilter"
                  >
                    Применить
                  </UButton>
                </div>
              </div>
            </template>
          </UPopover>

          <button
            v-if="isPriceActive"
            type="button"
            class="filter-chip-clear"
            aria-label="Сбросить фильтр цены"
            @click="clearPriceFilter"
          >
            <UIcon name="i-lucide-x" class="h-3.5 w-3.5" />
          </button>
        </div>

        <div
          class="filter-chip"
          :class="{
            'is-active': isCityActive,
            'is-open': cityOpen
          }"
        >
          <UPopover
            v-model:open="cityOpen"
            :content="{ side: 'bottom', align: 'start', sideOffset: 8, collisionPadding: 12 }"
            :ui="{ content: 'catalog-filter-popover p-0 shadow-md ring-0' }"
          >
            <button
              type="button"
              class="filter-chip-main"
              :aria-expanded="cityOpen"
              aria-haspopup="listbox"
              :aria-label="`Город: ${citiesButtonLabel}`"
            >
              <span class="filter-chip-label">{{ citiesButtonLabel }}</span>
              <UIcon
                v-if="!isCityActive"
                name="i-lucide-chevron-down"
                class="filter-chip-chevron h-4 w-4 shrink-0"
                :class="{ 'is-open': cityOpen }"
              />
            </button>

            <template #content>
              <div class="city-popover">
                <div v-if="showCitySearch" class="city-search">
                  <UInput
                    v-model="cityQuery"
                    size="md"
                    icon="i-lucide-search"
                    placeholder="Найти город"
                    aria-label="Найти город"
                    class="w-full"
                    :ui="{ root: 'w-full' }"
                  />
                </div>

                <div v-if="citiesLoading" class="city-status">
                  <UIcon name="i-lucide-loader-circle" class="h-4 w-4 animate-spin" />
                </div>
                <div v-else-if="citiesError" class="city-status city-status-error">
                  {{ citiesError }}
                </div>
                <div v-else class="city-list" role="listbox" aria-label="Города">
                  <button
                    type="button"
                    class="city-option"
                    :class="{ 'is-selected': selectedCities.length === 0 }"
                    role="option"
                    :aria-selected="selectedCities.length === 0"
                    @click="selectCity(null)"
                  >
                    <UIcon
                      v-if="selectedCities.length === 0"
                      name="i-lucide-check"
                      class="h-4 w-4 shrink-0"
                    />
                    <span v-else class="city-option-spacer" />
                    <span>Все города</span>
                  </button>

                  <button
                    v-for="city in filteredCities"
                    :key="city.id"
                    type="button"
                    class="city-option"
                    :class="{ 'is-selected': selectedCityId === city.id }"
                    role="option"
                    :aria-selected="selectedCityId === city.id"
                    @click="selectCity(city.id)"
                  >
                    <UIcon
                      v-if="selectedCityId === city.id"
                      name="i-lucide-check"
                      class="h-4 w-4 shrink-0"
                    />
                    <span v-else class="city-option-spacer" />
                    <span class="truncate">{{ city.name }}</span>
                  </button>

                  <p v-if="!filteredCities.length" class="city-empty">
                    Ничего не найдено
                  </p>
                </div>
              </div>
            </template>
          </UPopover>

          <button
            v-if="isCityActive"
            type="button"
            class="filter-chip-clear"
            aria-label="Сбросить фильтр города"
            @click="clearCityFilter"
          >
            <UIcon name="i-lucide-x" class="h-3.5 w-3.5" />
          </button>
        </div>

        <button
          type="button"
          class="filter-chip filter-toggle"
          :class="{ 'is-active': isStockActive }"
          :aria-pressed="isStockActive"
          @click="toggleStock"
        >
          <UIcon
            :name="isStockActive ? 'i-lucide-check' : 'i-lucide-square'"
            class="h-4 w-4 shrink-0"
          />
          <span>{{ stockLabel }}</span>
        </button>

        <button
          v-if="hasActiveFilters"
          type="button"
          class="filter-reset"
          @click="handleResetFilters"
        >
          <UIcon name="i-lucide-rotate-ccw" class="h-4 w-4 shrink-0" />
          <span class="hidden sm:inline">Сбросить всё</span>
          <span class="sm:hidden">Сбросить</span>
        </button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.catalog-filter {
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #ffffff;
  padding: 12px;
}

@media (min-width: 640px) {
  .catalog-filter {
    padding: 16px;
  }
}

.filter-search :deep(.relative.inline-flex) {
  display: flex;
  width: 100%;
}

.search-clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #64748b;
  cursor: pointer;
}

.search-clear:hover {
  color: #334155;
  background: #f8fafc;
}

.search-clear:focus-visible {
  outline: 2px solid #00be83;
  outline-offset: 1px;
}

.filter-chip {
  display: inline-flex;
  align-items: stretch;
  max-width: 100%;
  height: 36px;
  border: 1px solid #dce3ee;
  border-radius: 8px;
  background: #ffffff;
  color: #334155;
  user-select: none;
  transition:
    background-color 150ms ease,
    border-color 150ms ease,
    color 150ms ease,
    box-shadow 150ms ease;
}

.filter-chip:hover {
  background: #f8fafc;
  border-color: #b8c5d6;
}

.filter-chip.is-open {
  background: #ffffff;
  border-color: #00be83;
  box-shadow: 0 0 0 3px rgba(0, 190, 131, 0.10);
}

.filter-chip.is-active {
  background: #ecfdf5;
  border-color: #a7f3d0;
  color: #047857;
}

.filter-chip.is-active:hover {
  background: #ddf9ec;
  border-color: #6ee7b7;
}

.filter-chip-main,
.filter-toggle {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  height: 100%;
  padding: 0 12px;
  border: 0;
  background: transparent;
  color: inherit;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  user-select: none;
}

.filter-toggle {
  height: 36px;
  padding: 0 12px;
}

.filter-chip-main:focus-visible,
.filter-toggle:focus-visible,
.filter-chip-clear:focus-visible,
.filter-reset:focus-visible {
  outline: 2px solid #00be83;
  outline-offset: 2px;
}

.filter-chip-label {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.filter-chip-chevron {
  transition: transform 150ms ease;
}

.filter-chip-chevron.is-open {
  transform: rotate(180deg);
}

.filter-chip-clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  margin-right: 4px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.filter-chip-clear:hover {
  background: rgba(4, 120, 87, 0.08);
}

.filter-reset {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
  height: 36px;
  padding: 0 4px;
  border: 0;
  background: transparent;
  color: #64748b;
  font-size: 14px;
  cursor: pointer;
  user-select: none;
  transition: color 150ms ease;
}

.filter-reset:hover {
  color: #334155;
}

.price-popover {
  width: min(320px, calc(100vw - 24px));
  padding: 16px;
}

.price-popover-title {
  margin: 0 0 12px;
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
}

.price-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.price-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  font-size: 13px;
  color: #64748b;
}

.price-field input {
  width: 100%;
  height: 36px;
  padding: 0 10px;
  border: 1px solid #dce3ee;
  border-radius: 8px;
  background: #ffffff;
  color: #334155;
  font-size: 14px;
}

.price-field input:focus {
  outline: none;
  border-color: #00be83;
  box-shadow: 0 0 0 3px rgba(0, 190, 131, 0.10);
}

.price-slider {
  margin: 16px 2px 0;
}

.price-error {
  margin: 10px 0 0;
  font-size: 12px;
  color: #b91c1c;
}

.price-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
}

.price-reset {
  border: 0;
  background: transparent;
  color: #64748b;
  font-size: 14px;
  cursor: pointer;
}

.price-reset:hover {
  color: #334155;
}

.city-popover {
  width: min(272px, calc(100vw - 24px));
  padding: 12px;
}

.city-search {
  margin-bottom: 8px;
}

.city-list {
  max-height: 280px;
  overflow-y: auto;
}

.city-option {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 36px;
  padding: 0 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #334155;
  font-size: 14px;
  text-align: left;
  cursor: pointer;
}

.city-option:hover,
.city-option:focus-visible {
  background: #f8fafc;
}

.city-option.is-selected {
  color: #047857;
}

.city-option-spacer {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
}

.city-empty,
.city-status {
  padding: 12px 8px;
  color: #64748b;
  font-size: 14px;
}

.city-status-error {
  color: #b91c1c;
}

@media (max-width: 639px) {
  .filter-chip-main,
  .filter-toggle,
  .filter-reset {
    min-height: 40px;
  }

  .filter-chip,
  .filter-toggle {
    height: 40px;
  }

  .filter-reset {
    margin-left: 0;
  }
}
</style>

<style>
.catalog-filter-popover {
  overflow: hidden;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #ffffff;
  animation: catalog-filter-popover-in 140ms ease;
}

@keyframes catalog-filter-popover-in {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
