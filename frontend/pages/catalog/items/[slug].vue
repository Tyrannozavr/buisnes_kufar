<script setup lang="ts">
import type { Product, ProductItemPublic } from '~/types/product'
import { useCart } from '~/composables/useCart'
import { useCompaniesApi } from '~/api'

const route = useRoute()
const slug = computed(() => route.params.slug as string)

const { data: item, error: itemError, pending: itemPending } = await useAsyncData(
  () => `catalog-item-${slug.value}`,
  () => {
    const { $api } = useNuxtApp()
    return $api.get<Product>(`/v1/products/slug/${slug.value}`)
  },
)

const companyId = computed(() => item.value?.company_id ?? null)

const { data: company, error: companyError } = await useAsyncData(
  () => `catalog-item-company-${companyId.value ?? 'none'}`,
  async () => {
    if (!companyId.value) return null
    const { getCompanyById } = useCompaniesApi()
    return await getCompanyById(companyId.value)
  },
)

const { handleAddToCart, handleIncreaseQuantity, handleDecreaseQuantity, getQuantity } = useCart()
const quantity = computed(() => getQuantity(slug.value))

const currentImageIndex = ref(0)
watch(slug, () => { currentImageIndex.value = 0 })

const weight = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 3 })
const details = computed(() => {
  const product = item.value
  if (!product) return []
  const rows = []
  if (product.type === 'Товар') {
    if (product.net_weight != null) rows.push({ name: 'Вес нетто', value: `${weight.format(product.net_weight)} кг` })
    if (product.gross_weight != null) rows.push({ name: 'Вес брутто', value: `${weight.format(product.gross_weight)} кг` })
  }
  return [...rows, ...(product.characteristics ?? []).filter(row => row.name?.trim() && row.value?.trim())]
})

const handleAddToCartClick = () => {
	const cartProduct = toCartProduct()
	if (cartProduct) {
		handleAddToCart(cartProduct)
	}
}

const toCartProduct = (): ProductItemPublic | null => {
	if (!item.value) return null

	const raw = item.value as Product & { company_id?: number; images?: string[] }
	return {
		name: raw.name,
		logo_url: raw.images?.[0] ?? null,
		slug: raw.slug,
		description: raw.description ?? '',
		article: raw.article,
		type: raw.type as ProductItemPublic['type'],
		price: raw.price,
		unit_of_measurement: raw.unit_of_measurement ?? 'шт',
		company_id: raw.company_id ?? companyId.value ?? 0,
		company_name: company.value?.name ?? '',
		company_slug: company.value?.slug ?? undefined,
	}
}
</script>

<template>
  <div class="mx-auto max-w-5xl pb-10 max-md:-mt-[72px] md:pt-6">
    <!-- Loading state -->
    <div v-if="itemPending" class="max-w-6xl mx-auto">
      <p class="text-center text-gray-500">
        Загрузка информации...
      </p>
    </div>
    <!-- Error state -->
    <div v-else-if="itemError || companyError" class="max-w-6xl mx-auto">
      <p class="text-center text-red-500">
        Произошла ошибка при загрузке информации. Пожалуйста, попробуйте позже.
      </p>
    </div>

    <article v-else-if="item" class="grid gap-5 [overflow-wrap:anywhere] md:grid-cols-2 md:gap-x-10">
      <div class="min-w-0 md:contents">
        <div class="relative grid aspect-[4/3] w-full place-items-center overflow-hidden rounded-xl bg-gray-50 md:aspect-square md:min-h-full">
          <img v-if="item.images?.[currentImageIndex]" :src="item.images[currentImageIndex]" :alt="item.name"
            class="absolute inset-0 size-full object-contain" />
          <div v-else class="flex flex-col items-center gap-2 text-gray-500">
            <UIcon name="i-lucide-image" class="size-12 text-gray-300" />
            <span class="text-sm">Нет фотографии</span>
          </div>
        </div>
        <div v-if="item.images?.length > 1" class="mt-3 flex gap-3 overflow-x-auto p-1 md:col-start-1 md:row-start-2 md:mt-0">
          <button v-for="(image, index) in item.images" :key="image" type="button"
            class="size-16 shrink-0 cursor-pointer overflow-hidden rounded-lg ring-1 hover:opacity-80"
            :class="currentImageIndex === index ? 'ring-2 ring-primary' : 'ring-gray-200'"
            :aria-pressed="currentImageIndex === index" @click="currentImageIndex = index">
            <img :src="image" :alt="`Фото ${index + 1}`" class="size-full object-contain" />
          </button>
        </div>
      </div>

      <div class="flex min-w-0 flex-col gap-5 md:col-start-2 md:row-start-1">
        <div class="space-y-2">
          <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600">
            <span class="inline-flex items-center gap-1.5">
              <UIcon :name="item.type === 'Товар' ? 'i-lucide-package' : 'i-lucide-briefcase-business'" class="size-4" />
              {{ item.type }}
            </span>
            <span v-if="item.article">Артикул: {{ item.article }}</span>
          </div>
          <h1 class="text-2xl font-semibold tracking-tight sm:text-3xl">{{ item.name }}</h1>
        </div>

        <NuxtLink v-if="company" :to="`/companies/${company.slug}`"
          class="flex items-center gap-3 border-y border-gray-100 py-4 hover:text-primary-700">
          <NuxtImg v-if="company.logo_url" :src="company.logo_url" alt="" class="size-10 shrink-0 rounded-lg object-contain" />
          <span v-else class="grid size-10 shrink-0 place-items-center rounded-lg bg-gray-100 text-gray-600">
            <UIcon name="i-lucide-building-2" class="size-5" />
          </span>
          <span class="flex-1">
            <span class="block text-sm text-gray-500">Поставщик</span>
            <span class="font-medium">{{ company.name }}</span>
          </span>
          <UIcon name="i-lucide-chevron-right" class="size-4 shrink-0 text-gray-500" />
        </NuxtLink>
        <section v-if="details.length" class="max-md:order-last">
          <h2 class="mb-1 text-lg font-semibold">Характеристики</h2>
          <dl class="divide-y divide-gray-100">
            <div v-for="(row, index) in details" :key="index" class="flex justify-between gap-6 py-2">
              <dt class="text-gray-600">{{ row.name }}</dt>
              <dd class="text-right font-medium tabular-nums">{{ row.value }}</dd>
            </div>
          </dl>
        </section>

        <div class="mt-auto">
          <p class="flex flex-wrap items-baseline gap-x-2">
            <span class="text-3xl font-semibold tabular-nums">{{ catalogPrice(item.price) }}</span>
            <span v-if="item.unit_of_measurement" class="text-gray-600">/ {{ item.unit_of_measurement }}</span>
          </p>
          <p class="mt-1 text-sm text-gray-500">Итоговая стоимость — в счёте</p>
        </div>
        <div class="min-h-11">
          <ClientOnly>
            <div v-if="quantity > 0" class="flex items-center gap-3">
              <div class="flex items-center rounded-lg bg-gray-100">
                <UButton aria-label="Уменьшить количество" color="neutral" variant="ghost" icon="i-heroicons-minus"
                  class="size-11 cursor-pointer justify-center" @click="handleDecreaseQuantity(slug, quantity)" />
                <span class="min-w-8 text-center font-medium tabular-nums" aria-live="polite">{{ quantity }}</span>
                <UButton aria-label="Увеличить количество" color="neutral" variant="ghost" icon="i-heroicons-plus"
                  class="size-11 cursor-pointer justify-center" @click="handleIncreaseQuantity(slug, quantity)" />
              </div>
              <UButton to="/cart" class="h-11 flex-1 justify-center">В корзину</UButton>
            </div>
            <UButton v-else block size="lg" icon="i-heroicons-shopping-cart" class="h-11 cursor-pointer"
              @click="handleAddToCartClick">Добавить в корзину</UButton>
          </ClientOnly>
        </div>
      </div>

      <section v-if="item.description?.trim()" class="border-t border-gray-200 pt-5 md:col-span-2">
        <h2 class="mb-2 text-lg font-semibold">Описание</h2>
        <p class="whitespace-pre-line leading-relaxed text-gray-700">{{ item.description }}</p>
      </section>
    </article>
  </div>
</template>
