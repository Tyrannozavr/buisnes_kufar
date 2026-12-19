<script setup lang="ts">
import type { ProductItemPublic } from '~/types/product'
import { useCart } from '~/composables/useCart'
import QuantityControls from '~/components/ui/QuantityControls.vue'
import { useUserStore } from '~/stores/user'

const props = defineProps<{
  product: ProductItemPublic
}>()

const { handleAddToCart, handleDecreaseQuantity, getQuantity, updateQuantity } = useCart()
const quantity = computed(() => getQuantity(props.product.slug))
const userStore = useUserStore()

const shouldShowButton = computed(() =>
  userStore.isAuthenticated && props.product.company_id !== userStore.companyId,
)
</script>

<template>
  <article class="product-card">
    <NuxtLink :to="`/catalog/items/${product.slug}`" class="product-content">
      <div class="product-image">
        <img v-if="product.logo_url" :src="product.logo_url" :alt="product.name">
        <UIcon v-else :name="product.type === 'Услуга' ? 'i-heroicons-wrench-screwdriver' : 'i-heroicons-cube'"
          class="size-10 text-slate-400" />
        <span class="product-type">{{ product.type }}</span>
      </div>
      <div class="product-info">
        <h3 class="product-name" :title="product.name">{{ product.name }}</h3>
        <p v-if="product.article" class="truncate text-xs text-slate-500" :title="product.article">
          Арт. {{ product.article }}
        </p>
        <p class="product-price">
          {{ catalogPrice(product.price) }}
          <span v-if="product.unit_of_measurement" class="text-sm font-normal text-slate-500">
            / {{ product.unit_of_measurement }}
          </span>
        </p>
      </div>
    </NuxtLink>
    <div v-if="shouldShowButton" class="product-actions">
      <QuantityControls
        v-if="quantity > 0"
        :quantity="quantity"
        @update:quantity="(qty: number) => updateQuantity(product.slug, qty)"
        @remove="() => handleDecreaseQuantity(product.slug, quantity)"
      />
      <button v-else type="button" @click.stop="handleAddToCart(product)">
        <UIcon name="i-heroicons-shopping-cart" class="size-5 shrink-0 text-gray-400" />
        Добавить в корзину
      </button>
    </div>
  </article>
</template>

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

.product-actions {
  display: grid;
  justify-items: stretch;
  min-width: 0;
  padding: 0 0.75rem 0.75rem;
}

.product-actions > button {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.625rem;
  min-height: 40px;
  border: 1px solid var(--ui-border);
  border-radius: 6px;
  color: var(--ui-text);
  font-size: 0.875rem;
  cursor: pointer;
  transition: background-color 150ms;
}

.product-actions > button:hover {
  background: var(--ui-bg-muted);
}

.product-actions > button:focus-visible {
  outline: 2px solid var(--ui-primary);
}
</style>
