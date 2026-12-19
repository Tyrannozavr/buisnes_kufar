<template>
  <article class="product-card" :class="{ 'is-hidden': isHidden, 'is-deleted': isDeleted }">
    <NuxtLink :to="`/catalog/items/${product.slug}`" class="product-content">
      <div class="product-image">
        <img v-if="product.images[0]" :src="product.images[0]" :alt="product.name">
        <UIcon v-else :name="product.type === 'Услуга' ? 'i-heroicons-wrench-screwdriver' : 'i-heroicons-cube'"
          class="size-10 text-slate-400" />
        <span class="product-type">{{ product.type }}</span>
      </div>
      <div class="product-info">
        <h3 class="product-name" :title="product.name">{{ product.name }}</h3>
        <p v-if="product.article" class="truncate text-xs text-slate-500" :title="product.article">
          Арт. {{ product.article }}
        </p>
        <p v-if="!isHidden && !isDeleted" class="product-price">
          {{ product.price.toLocaleString('ru-RU') }} ₽
          <span v-if="product.unit_of_measurement" class="text-sm font-normal text-slate-500">
            / {{ product.unit_of_measurement }}
          </span>
        </p>
        <p v-else-if="isHidden" class="product-status">
          Нет в наличии
        </p>
      </div>
    </NuxtLink>
    <div class="product-actions">
      <button v-if="isDeleted || isHidden" type="button" class="border border-gray-200 text-gray-700 hover:bg-gray-100"
        @click="emit('restore', product)">
        <UIcon name="i-heroicons-eye" class="size-5 shrink-0 text-gray-400" />
        Восстановить
      </button>
      <template v-else>
        <button type="button" class="border border-gray-200 text-gray-700 hover:bg-gray-100" @click="emit('edit', product)">
          <UIcon name="i-heroicons-pencil-square" class="size-5 shrink-0 text-gray-400" />
          Редактировать
        </button>
        <button type="button" class="bg-gray-100 text-gray-700 hover:bg-gray-200" @click="emit('hide', product)">
          <UIcon name="i-heroicons-eye-slash" class="size-5 shrink-0 text-gray-400" />
          Скрыть
        </button>
      </template>
      <button v-if="!isDeleted" type="button" class="bg-rose-50 text-rose-700 hover:bg-rose-100"
        @click="emit('delete', product)">
        <UIcon name="i-heroicons-trash" class="size-5 shrink-0 text-rose-600" />
        Удалить
      </button>
    </div>
  </article>
</template>

<script setup lang="ts">
import type { Product } from '~/types/product'

defineProps<{
  product: Product
  isHidden?: boolean
  isDeleted?: boolean
}>()

const emit = defineEmits<{
  (e: 'edit', product: Product): void
  (e: 'hide', product: Product): void
  (e: 'delete', product: Product): void
  (e: 'restore', product: Product): void
}>()

</script>

<style scoped>
.product-card {
  background: white;
  border: 1px solid var(--ui-border);
  border-radius: 12px;
  box-shadow: 0 1px 3px rgb(15 23 42 / 5%);
  overflow: hidden;
  transition: box-shadow 0.2s ease;
  display: flex;
  flex-direction: column;
  height: 100%;
}

.product-card:hover, .product-card:focus-within {
  box-shadow: 0 4px 12px rgb(15 23 42 / 10%);
}

.product-image {
  position: relative;
  display: grid;
  place-items: center;
  width: 100%;
  aspect-ratio: 16 / 9;
  max-height: 10rem;
  background: var(--ui-bg-muted);
  overflow: hidden;
}

.product-image img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.product-content {
  display: flex;
  flex-direction: column;
  flex: 1;
}

.product-info {
  display: grid;
  flex: 1;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: 1fr;
  align-items: start;
  gap: 0.25rem;
  padding: 0.75rem;
}

.product-name {
  margin: 0;
  font-size: 1rem;
  color: var(--ui-text-highlighted);
  font-weight: 600;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.product-type {
  position: absolute;
  top: 0.5rem;
  right: 0.5rem;
  padding: 0.125rem 0.5rem;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  background: rgb(255 255 255 / 95%);
  color: var(--ui-text-toned);
  font-size: 0.75rem;
  font-weight: 500;
}

.product-price {
  font-size: 1.125rem;
  font-weight: 600;
  color: var(--color-emerald-700);
  margin: 0.125rem 0 0;
  overflow-wrap: anywhere;
}

.product-status {
  color: var(--ui-text-toned);
  font-weight: 500;
  margin: 0;
  font-size: 0.875rem;
}

.product-actions {
  display: grid;
  gap: 0.375rem;
  padding: 0 0.75rem 0.75rem;
}

.product-actions button {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.625rem;
  min-height: 40px;
  border-radius: 6px;
  font-size: 0.875rem;
  cursor: pointer;
  transition: background-color 150ms;
}

.product-actions button:focus-visible {
  outline: 2px solid var(--ui-primary);
}

.is-hidden,
.is-deleted {
  background: var(--ui-bg-muted);
}
</style>