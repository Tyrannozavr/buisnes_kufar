<script setup lang="ts">
import { searchSellersSSR } from '~/api'
import CustomPagination from '~/components/ui/CustomPagination.vue'

const title = 'Продавцы'

const currentPage = ref(1)
const perPage = ref(10)

const initialResponse = await searchSellersSSR(currentPage.value, perPage.value)
const response = ref(initialResponse)

const sellers = computed(() => response.value?.data || [])
const pagination = computed(() => response.value?.pagination || {
  total: 0,
  page: 1,
  perPage: 10,
  totalPages: 1
})

const sellersPending = ref(false)
const sellersError = ref<Error | null>(null)
const currentFilters = ref<any>({})

watch(currentPage, async (newPage) => {
  sellersPending.value = true
  try {
    const newResponse = await searchSellersSSR(newPage, perPage.value, currentFilters.value)
    response.value = newResponse
  } finally {
    sellersPending.value = false
  }
})

const handleSearch = async (params: {
  search?: string
  cities?: number[]
}) => {
  sellersPending.value = true
  sellersError.value = null
  currentFilters.value = params
  currentPage.value = 1

  try {
    const newResponse = await searchSellersSSR(currentPage.value, perPage.value, params)
    response.value = newResponse
  } catch (error) {
    console.error('Search error:', error)
    sellersError.value = error as Error
  } finally {
    sellersPending.value = false
  }
}

const handlePageChange = (page: number) => {
  currentPage.value = page
}
</script>

<template>
  <div class="container mx-auto">
    <h1 class="text-2xl font-bold mb-4">{{ title }}</h1>

    <CompaniesFilter @search="handleSearch" />

    <section v-if="sellersPending" class="bg-white rounded-lg p-6 shadow-sm">
      <div class="flex justify-center py-8">
        <UIcon name="i-heroicons-arrow-path" class="animate-spin h-8 w-8 text-gray-500" />
      </div>
    </section>

    <UAlert v-else-if="sellersError" color="error" variant="soft" class="mb-4">
      Не удалось загрузить данные о продавцах. Пожалуйста, попробуйте позже.
    </UAlert>

    <section v-else-if="sellers.length === 0" class="bg-white rounded-lg p-6 shadow-sm">
      <div class="text-center py-8">
        <UIcon name="i-heroicons-building-office" class="h-12 w-12 mx-auto text-gray-400" />
        <h3 class="mt-4 text-lg font-medium text-gray-900">Продавцы не найдены</h3>
        <p class="mt-2 text-sm text-gray-500">
          На данный момент нет доступных продавцов
        </p>
      </div>
    </section>

    <section v-else>
      <CompaniesList
        :manufacturers="sellers"
        :pending="sellersPending"
        :error="sellersError"
      />

      <div class="mt-8 flex justify-center">
        <CustomPagination
          :current-page="currentPage"
          :total="pagination.total"
          :per-page="perPage"
          @update:page="handlePageChange"
        />
      </div>
    </section>
  </div>
</template>
