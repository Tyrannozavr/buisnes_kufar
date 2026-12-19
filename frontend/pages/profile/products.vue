<script setup lang="ts">
import CompanyProducts from "~/components/company/CompanyProducts.vue"
import { getMyProducts } from '~/api/me/products'
import type { Product } from '~/types/product'

definePageMeta({
  layout: 'profile'
})

const toast = useToast()
const { data: products, error, refresh } = await useAsyncData(
  'profile-products',
  async () => {
    const response = await getMyProducts({ include_hidden: true, include_deleted: true })
    return response.products
  },
  { default: () => [] },
)

function replaceProduct(updated: Product) {
  products.value = products.value.map(item => item.id === updated.id ? updated : item)
}

watch(error, (failure) => {
  if (failure) toast.add({ title: 'Не удалось загрузить продукты', color: 'error' })
}, { immediate: true })
</script>

<template>
  <div class="max-w-3xl mx-auto p-4">
    <h2 class="text-lg font-medium text-gray-900 mb-4">Продукция</h2>
    <UButton v-if="error" variant="soft" @click="refresh()">Повторить загрузку</UButton>
    <CompanyProducts
      v-else
      mode="owner"
      :products="products"
      @updated="replaceProduct"
      @refresh="refresh()"
    />
  </div>
</template>