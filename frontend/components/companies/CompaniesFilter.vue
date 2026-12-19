<script setup lang="ts">
import { useNuxtApp } from '#app'

const props = defineProps<{
  type?: 'manufacturers' | 'companies'
}>()

const emit = defineEmits<{
  (e: 'search', params: {
    search?: string
    cities?: number[]
  }): void
}>()

const { $api } = useNuxtApp()
const route = useRoute()

const parseCityIds = (value: unknown) => {
  if (typeof value !== 'string' || !value) return []
  return value.split(',').map(id => parseInt(id, 10)).filter(id => !Number.isNaN(id))
}

// Search state
const searchQuery = ref(typeof route.query.search === 'string' ? route.query.search : '')
const selectedCities = ref<number[]>(parseCityIds(route.query.cities))
const appliedFilters = ref({
  search: searchQuery.value,
  cities: [...selectedCities.value]
})
const citiesSnapshot = ref<number[]>([])

// Cities filter data
const citiesData = ref<any>(null)
const citiesLoading = ref(false)
const citiesError = ref<string | null>(null)

// Modal state
const showCitiesDialog = ref(false)
const expandedCountries = ref<number[]>([])
const expandedFederalDistricts = ref<number[]>([])
const expandedRegions = ref<number[]>([])

const sameCityIds = (a: number[], b: number[]) => {
  if (a.length !== b.length) return false
  const left = [...a].sort((x, y) => x - y)
  const right = [...b].sort((x, y) => x - y)
  return left.every((id, index) => id === right[index])
}

const snapshotApplied = () => {
  appliedFilters.value = {
    search: searchQuery.value,
    cities: [...selectedCities.value]
  }
}

const citiesButtonLabel = computed(() => {
  if (selectedCities.value.length === 0) return 'Все города'
  if (selectedCities.value.length === 1) return '1 город'
  return `Города: ${selectedCities.value.length}`
})

const isDirty = computed(() => {
  const applied = appliedFilters.value
  return (searchQuery.value || '') !== (applied.search || '') || !sameCityIds(selectedCities.value, applied.cities)
})

const hasAppliedFilters = computed(() => {
  return Boolean(appliedFilters.value.search.trim() || appliedFilters.value.cities.length)
})

const filterChips = computed(() => {
  const applied = appliedFilters.value
  const chips: { key: string; label: string }[] = []
  if (applied.search.trim()) chips.push({ key: 'search', label: applied.search.trim() })
  if (applied.cities.length === 1) chips.push({ key: 'cities', label: '1 город' })
  else if (applied.cities.length > 1) chips.push({ key: 'cities', label: `Города: ${applied.cities.length}` })
  return chips
})

const openCitiesDialog = () => {
  citiesSnapshot.value = [...selectedCities.value]
  showCitiesDialog.value = true
}

const closeCitiesDialog = () => {
  selectedCities.value = [...citiesSnapshot.value]
  showCitiesDialog.value = false
}

const clearCitiesSelection = () => {
  selectedCities.value = []
}

const applyCitiesSelection = () => {
  citiesSnapshot.value = [...selectedCities.value]
  showCitiesDialog.value = false
}

// Toggle functions
const toggleCountry = (countryId: number) => {
  const index = expandedCountries.value.indexOf(countryId)
  if (index > -1) {
    expandedCountries.value.splice(index, 1)
  } else {
    expandedCountries.value.push(countryId)
  }
}

const toggleFederalDistrict = (fdId: number) => {
  const index = expandedFederalDistricts.value.indexOf(fdId)
  if (index > -1) {
    expandedFederalDistricts.value.splice(index, 1)
  } else {
    expandedFederalDistricts.value.push(fdId)
  }
}

const toggleRegion = (regionId: number) => {
  const index = expandedRegions.value.indexOf(regionId)
  if (index > -1) {
    expandedRegions.value.splice(index, 1)
  } else {
    expandedRegions.value.push(regionId)
  }
}

// Helper functions
const findCountryById = (id: number): any => {
  return citiesData.value?.countries?.find((c: any) => c.id === id) || null
}

const findFederalDistrictById = (id: number): any => {
  for (const country of citiesData.value?.countries || []) {
    const fd = country.federal_districts.find((fd: any) => fd.id === id)
    if (fd) return fd
  }
  return null
}

const findRegionById = (id: number): any => {
  for (const country of citiesData.value?.countries || []) {
    for (const fd of country.federal_districts) {
      const region = fd.regions.find((r: any) => r.id === id)
      if (region) return region
    }
  }
  return null
}

// Check if location is selected
const isCountrySelected = (countryId: number): boolean => {
  const country = findCountryById(countryId)
  if (!country) return false
  
  return country.federal_districts.every((fd: any) => 
    fd.regions.every((region: any) =>
      region.cities.every((city: any) => selectedCities.value.includes(city.id))
    )
  )
}

const isFederalDistrictSelected = (fdId: number): boolean => {
  const fd = findFederalDistrictById(fdId)
  if (!fd) return false
  
  return fd.regions.every((region: any) =>
    region.cities.every((city: any) => selectedCities.value.includes(city.id))
  )
}

const isRegionSelected = (regionId: number): boolean => {
  const region = findRegionById(regionId)
  if (!region) return false
  
  return region.cities.every((city: any) => selectedCities.value.includes(city.id))
}

// Toggle selection functions
const toggleCountrySelection = (countryId: number) => {
  const country = findCountryById(countryId)
  if (!country) return
  
  const countryCityIds = country.federal_districts.flatMap((fd: any) => 
    fd.regions.flatMap((region: any) => region.cities.map((city: any) => city.id))
  )
  const allSelected = countryCityIds.every(id => selectedCities.value.includes(id))
  
  if (allSelected) {
    selectedCities.value = selectedCities.value.filter(id => !countryCityIds.includes(id))
  } else {
    const newSelections = countryCityIds.filter(id => !selectedCities.value.includes(id))
    selectedCities.value = [...selectedCities.value, ...newSelections]
  }
}

const toggleFederalDistrictSelection = (fdId: number) => {
  const fd = findFederalDistrictById(fdId)
  if (!fd) return
  
  const fdCityIds = fd.regions.flatMap((region: any) => region.cities.map((city: any) => city.id))
  const allSelected = fdCityIds.every(id => selectedCities.value.includes(id))
  
  if (allSelected) {
    selectedCities.value = selectedCities.value.filter(id => !fdCityIds.includes(id))
  } else {
    const newSelections = fdCityIds.filter(id => !selectedCities.value.includes(id))
    selectedCities.value = [...selectedCities.value, ...newSelections]
  }
}

const toggleRegionSelection = (regionId: number) => {
  const region = findRegionById(regionId)
  if (!region) return
  
  const regionCityIds = region.cities.map((city: any) => city.id)
  const allSelected = regionCityIds.every(id => selectedCities.value.includes(id))
  
  if (allSelected) {
    selectedCities.value = selectedCities.value.filter(id => !regionCityIds.includes(id))
  } else {
    const newSelections = regionCityIds.filter(id => !selectedCities.value.includes(id))
    selectedCities.value = [...selectedCities.value, ...newSelections]
  }
}

const toggleCitySelection = (cityId: number) => {
  const index = selectedCities.value.indexOf(cityId)
  if (index > -1) {
    selectedCities.value.splice(index, 1)
  } else {
    selectedCities.value.push(cityId)
  }
}

// Stats functions
const getCountryStats = (country: any): string => {
  const totalProducts = country.federal_districts.reduce((sum: number, fd: any) => {
    return sum + getFederalDistrictProductsCount(fd)
  }, 0)
  return `${totalProducts} компаний`
}

const getFederalDistrictStats = (fd: any): string => {
  const totalProducts = getFederalDistrictProductsCount(fd)
  return `${totalProducts} компаний`
}

const getRegionStats = (region: any): string => {
  const totalProducts = region.cities.reduce((sum: number, city: any) => {
    return sum + (city.products_count || 0)
  }, 0)
  return `${totalProducts} компаний`
}

const getCityStats = (city: any): string => {
  const totalProducts = city.products_count || 0
  return `${totalProducts} компаний`
}

const getFederalDistrictProductsCount = (fd: any): number => {
  return fd.regions.reduce((sum: number, region: any) => {
    return sum + region.cities.reduce((regionSum: number, city: any) => {
      return regionSum + (city.products_count || 0)
    }, 0)
  }, 0)
}

// Load cities data
const loadCitiesData = async () => {
  citiesLoading.value = true
  citiesError.value = null
  
  try {
    const response = await $api.get('/v1/cities-filter/companies')
    citiesData.value = response
  } catch (error) {
    console.error('Error loading cities data:', error)
    citiesError.value = 'Ошибка загрузки данных'
  } finally {
    citiesLoading.value = false
  }
}

// Search handler
const handleSearch = () => {
  const params: Record<string, any> = {}
  
  if (searchQuery.value) params.search = searchQuery.value
  if (selectedCities.value.length > 0) params.cities = selectedCities.value

  snapshotApplied()
  emit('search', params)
}

const handleReset = () => {
  searchQuery.value = ''
  selectedCities.value = []
  handleSearch()
}

const removeChip = (key: string) => {
  if (key === 'search') searchQuery.value = ''
  if (key === 'cities') selectedCities.value = []
  handleSearch()
}

onMounted(async () => {
  await loadCitiesData()
  snapshotApplied()
})

</script>

<template>
  <div class="mb-6 rounded-lg bg-default ring ring-default p-3 sm:p-4">
    <form class="flex flex-col gap-3" @submit.prevent="handleSearch">
      <div class="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div class="filter-control min-w-0 flex-1">
          <label class="mb-1 block text-xs text-muted">Название компании</label>
          <UInput
            v-model="searchQuery"
            icon="i-heroicons-magnifying-glass"
            placeholder="Поиск по названию"
            aria-label="Название компании"
            class="w-full"
            :ui="{ root: 'w-full' }"
          />
        </div>

        <div class="filter-control w-full shrink-0 lg:w-56">
          <label class="mb-1 block text-xs text-muted">Город</label>
          <UButton
            type="button"
            color="neutral"
            variant="outline"
            class="w-full justify-between cursor-pointer"
            :aria-label="`Город: ${citiesButtonLabel}`"
            @click="openCitiesDialog"
          >
            <span class="truncate">{{ citiesButtonLabel }}</span>
            <UIcon name="i-heroicons-chevron-down" class="w-4 h-4 shrink-0" />
          </UButton>
        </div>

        <div class="flex w-full shrink-0 gap-2 lg:w-auto">
          <UButton
            type="submit"
            color="primary"
            class="flex-1 cursor-pointer lg:min-w-24 lg:flex-none"
          >
            Найти
          </UButton>
          <UButton
            v-if="hasAppliedFilters || isDirty"
            type="button"
            color="neutral"
            variant="ghost"
            class="cursor-pointer"
            @click="handleReset"
          >
            Сбросить
          </UButton>
        </div>
      </div>

      <div v-if="filterChips.length" class="flex flex-wrap items-center gap-2">
        <span class="text-xs text-muted">Сейчас:</span>
        <button
          v-for="chip in filterChips"
          :key="chip.key"
          type="button"
          class="inline-flex cursor-pointer items-center gap-1 rounded-full bg-elevated px-2.5 py-1 text-xs hover:bg-accented"
          :aria-label="`Убрать фильтр: ${chip.label}`"
          @click="removeChip(chip.key)"
        >
          {{ chip.label }}
          <UIcon name="i-heroicons-x-mark" class="h-3.5 w-3.5" />
        </button>
      </div>
    </form>
  </div>

  <!-- Cities Modal Dialog -->
  <UModal :open="showCitiesDialog" @close="closeCitiesDialog">
    <template #content>
      <UCard>
        <template #header>
          <div class="flex items-center justify-between">
            <h3 class="text-lg font-semibold">Выберите города</h3>
            <UButton 
              color="neutral" 
              variant="ghost" 
              icon="i-heroicons-x-mark"
              class="cursor-pointer"
              @click="closeCitiesDialog"
            />
          </div>
        </template>
        
        <div class="py-4">
          <div class="cities-filter-tree border rounded-lg p-4 max-h-96 overflow-y-auto">
              <div v-if="citiesLoading" class="flex justify-center py-4">
                <UIcon name="i-heroicons-arrow-path" class="w-5 h-5 animate-spin" />
              </div>
              
              <div v-else-if="citiesError" class="text-red-500 text-sm py-2">
                {{ citiesError }}
              </div>
              
              <div v-else class="space-y-2">
                <div v-for="country in citiesData?.countries" :key="country.id" class="border rounded-lg">
                  <!-- Country Header -->
                  <div class="flex items-center gap-3 p-3 bg-gray-50 hover:bg-green-50 rounded-lg transition-colors">
                    <UCheckbox 
                      :model-value="isCountrySelected(country.id)"
                      @update:model-value="toggleCountrySelection(country.id)"
                    />
                    <div 
                      class="flex items-center gap-2 cursor-pointer flex-1"
                      @click="toggleCountry(country.id)"
                    >
                      <UIcon 
                        :name="expandedCountries.includes(country.id) ? 'i-heroicons-chevron-down' : 'i-heroicons-chevron-right'" 
                        class="w-4 h-4 text-gray-500"
                      />
                      <span class="font-medium text-sm">{{ country.name }}</span>
                      <span class="text-xs text-gray-500">({{ getCountryStats(country) }})</span>
                    </div>
                  </div>
                  
                  <!-- Federal Districts -->
                  <div v-if="expandedCountries.includes(country.id)" class="border-t">
                    <div v-for="fd in country.federal_districts.filter(fd => fd.regions.some(region => region.cities.length > 0))" :key="fd.id" class="border-b last:border-b-0">
                      <!-- Federal District Header -->
                      <div v-if="fd.id !== -1" class="flex items-center gap-3 p-2 pl-6 bg-gray-25 hover:bg-green-50 rounded-lg mx-2 my-1 transition-colors">
                        <UCheckbox 
                          :model-value="isFederalDistrictSelected(fd.id)"
                          @update:model-value="toggleFederalDistrictSelection(fd.id)"
                        />
                        <div 
                          class="flex items-center gap-2 cursor-pointer flex-1"
                          @click="toggleFederalDistrict(fd.id)"
                        >
                          <UIcon 
                            :name="expandedFederalDistricts.includes(fd.id) ? 'i-heroicons-chevron-down' : 'i-heroicons-chevron-right'" 
                            class="w-4 h-4 text-gray-500"
                          />
                          <span class="text-sm">{{ fd.name }}</span>
                          <span class="text-xs text-gray-500">({{ getFederalDistrictStats(fd) }})</span>
                        </div>
                      </div>
                      
                      <!-- Regions -->
                      <div v-if="fd.id === -1 || expandedFederalDistricts.includes(fd.id)" class="border-t">
                        <div v-for="region in fd.regions.filter(region => region.cities.length > 0)" :key="region.id" class="border-b last:border-b-0">
                          <!-- Region Header -->
                          <div class="flex items-center gap-3 p-2 pl-12 bg-white hover:bg-green-50 rounded-lg mx-2 my-1 transition-colors">
                            <UCheckbox 
                              :model-value="isRegionSelected(region.id)"
                              @update:model-value="toggleRegionSelection(region.id)"
                            />
                            <div 
                              class="flex items-center gap-2 cursor-pointer flex-1"
                              @click="toggleRegion(region.id)"
                            >
                              <UIcon 
                                :name="expandedRegions.includes(region.id) ? 'i-heroicons-chevron-down' : 'i-heroicons-chevron-right'" 
                                class="w-4 h-4 text-gray-500"
                              />
                              <span class="text-sm">{{ region.name }}</span>
                              <span class="text-xs text-gray-500">({{ getRegionStats(region) }})</span>
                            </div>
                          </div>
                          
                          <!-- Cities -->
                          <div v-if="expandedRegions.includes(region.id)" class="border-t">
                            <div v-for="city in region.cities" :key="city.id" class="border-b last:border-b-0">
                              <div class="flex items-center gap-3 p-2 pl-16 hover:bg-green-50 rounded-lg mx-2 my-1 transition-colors cursor-pointer" @click="toggleCitySelection(city.id)">
                                <UCheckbox 
                                  :model-value="selectedCities.includes(city.id)"
                                  @update:model-value="toggleCitySelection(city.id)"
                                />
                                <div class="flex items-center gap-2 flex-1">
                                  <span class="text-sm">{{ city.name }}</span>
                                  <span class="text-xs text-gray-500">({{ getCityStats(city) }})</span>
                                </div>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        
        <template #footer>
          <div class="space-y-3">
            <!-- Selected Cities Counter -->
            <div class="text-center">
              <span class="text-sm font-medium text-gray-700">
                Выбрано городов: 
                <span class="text-primary font-semibold">{{ selectedCities.length }}</span>
              </span>
            </div>
            
            <!-- Action Buttons -->
            <div class="flex justify-between">
              <UButton 
                color="neutral" 
                variant="outline"
                class="cursor-pointer"
                @click="clearCitiesSelection"
              >
                Сброс
              </UButton>
              <UButton 
                color="primary"
                class="cursor-pointer"
                @click="applyCitiesSelection"
              >
                Выбрать
              </UButton>
            </div>
          </div>
        </template>
      </UCard>
    </template>
  </UModal>
</template>

<style scoped>
.filter-control :deep(.relative.inline-flex) {
  display: flex;
  width: 100%;
}
</style>
