<template>
  <div class="max-w-full">
    <div class="bg-white shadow rounded-lg p-3 sm:p-4">
      <h2 class="text-lg font-medium text-gray-900 mb-2">Закупки</h2>
      <p class="text-sm text-gray-500 mb-3">Таблица «Товары»</p>
      <GoodsColumns :type="'purchases'" deal-filter="all" />
    </div>
  </div>
</template>

<script setup lang="ts">
import GoodsColumns from '~/components/tables/GoodsColumns.vue'

definePageMeta({
  layout: 'profile',
  ssr: false,
})
</script>
