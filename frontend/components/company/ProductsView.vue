<script setup lang="ts">
import type { Product } from '~/types/product'
import ProductCard from "~/components/company/ProductCard.vue"
import { computed } from 'vue'

const props = defineProps<{
  products: Product[]
  title: string
  isHidden?: boolean
  isDeleted?: boolean
}>()

defineEmits<{
  (e: 'edit', product: Product): void
  (e: 'hide', product: Product): void
  (e: 'delete', product: Product): void
  (e: 'restore', product: Product): void
}>()

const getSectionDescription = computed(() => {
  if (props.isDeleted) {
    return 'Удаленные товары не отображаются в каталоге. Их можно восстановить или удалить навсегда.'
  }
  if (props.isHidden) {
    return 'Скрытые товары видны в каталоге с пометкой "Нет в наличии". Это полезно, когда товар временно недоступен, но вы планируете его вернуть в продажу.'
  }
  return 'Активные товары отображаются в каталоге и доступны для заказа. Здесь вы можете управлять их видимостью и редактировать информацию.'
})
</script>

<template>
  <UCard class="mb-6">
    <template #header>
      <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <div class="relative w-fit max-w-full min-w-[min(100%,max-content)] pr-3.5">
          <h3 class="text-xl font-semibold leading-tight">{{ title }}</h3>
          <UTooltip :text="getSectionDescription" :delay-duration="150">
            <button
              type="button"
              class="absolute -right-0.5 -top-1 inline-flex cursor-help items-center justify-center rounded-full p-0.5 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600"
              :aria-label="`Подсказка: ${title}`"
            >
              <UIcon name="i-heroicons-question-mark-circle" class="size-3" />
            </button>
          </UTooltip>
        </div>
        <div v-if="$slots['header-actions']" class="shrink-0">
          <slot name="header-actions" />
        </div>
      </div>
    </template>

    <div v-if="products.length > 0" class="grid grid-cols-[repeat(auto-fill,minmax(min(100%,12rem),1fr))] gap-6">
      <ProductCard
        v-for="product in products"
        :key="product.id"
        :product="product"
        :is-hidden="isHidden"
        :is-deleted="isDeleted"
        @edit="$emit('edit', product)"
        @hide="$emit('hide', product)"
        @delete="$emit('delete', product)"
        @restore="$emit('restore', product)"
      />
    </div>
    <div v-else class="py-8 text-center text-gray-500">
      <slot name="empty-state" />
    </div>
  </UCard>
</template> 