<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useDeals } from '~/composables/useDeals'
import { dealSide } from '~/permissions'

interface BreadcrumbItem {
  label: string
  path: string
}

const props = defineProps({
  currentPageTitle: {
    type: String,
    default: ''
  }
})

const route = useRoute()
const { findDeal } = useDeals()
const breadcrumbs = ref<BreadcrumbItem[]>([])

function getLabel(path: string): string {
  const labels: Record<string, string> = {
    'profile': 'Профиль',
    'announcements': 'Объявления',
    'products': 'Продукция',
    'price-lists': 'Прайс-лист',
    'partners': 'Контрагенты',
    'counterparties': 'Контрагенты',
    'carriers': 'Перевозчики',
    'shipments': 'Перевозки',
    'shipment-requests': 'Заявки',
    'shipment-favorites': 'Избранное',
    'suppliers': 'Поставщики',
    'buyers': 'Покупатели',
    'documents': 'Документы',
    'purchases': 'Закупки',
    'sales': 'Продажи',
    'messages': 'Сообщения',
    'auth': 'Авторизация',
    'create': 'Создание',
    'editor': 'Редактор документов',
    'transport': 'Транспорт',
    'drivers': 'Водители',
    'shipments': 'Перевозки',
    'shipment-requests': 'Заявки',
    'shipment-favorites': 'Избранное',
  }

  return labels[path] || path
}

function getEditorBreadcrumbs(): BreadcrumbItem[] | null {
  if (!route.path.startsWith('/profile/editor')) return null

  const editorLabel = props.currentPageTitle || 'Редактор документов'
  const editorPath = route.path
  const role = dealSide(findDeal(Number(route.query.dealId)))

  const prefix: BreadcrumbItem[] = [
    { label: 'Главная', path: '/' },
    { label: 'Профиль', path: '/profile' },
  ]

  if (role === 'seller') {
    return [
      ...prefix,
      { label: 'Продажи', path: '/profile/sales' },
      { label: editorLabel, path: editorPath },
    ]
  }
  if (role === 'buyer') {
    return [
      ...prefix,
      { label: 'Закупки', path: '/profile/purchases' },
      { label: editorLabel, path: editorPath },
    ]
  }

  return [
    ...prefix,
    { label: editorLabel, path: editorPath },
  ]
}

function getMessagesChatBreadcrumbs(): BreadcrumbItem[] | null {
  const match = route.path.match(/^\/profile\/messages\/(\d+)$/)
  if (!match) return null

  return [
    { label: 'Главная', path: '/' },
    { label: 'Профиль', path: '/profile' },
    { label: 'Сообщения', path: '/profile/messages' },
    { label: 'Чат', path: route.path },
  ]
}

async function updateBreadcrumbs() {
  const editorItems = getEditorBreadcrumbs()
  if (editorItems) {
    breadcrumbs.value = editorItems
    return
  }

  const messagesChatItems = getMessagesChatBreadcrumbs()
  if (messagesChatItems) {
    breadcrumbs.value = messagesChatItems
    return
  }

  const paths = route.path.split('/').filter(Boolean)
  const items: BreadcrumbItem[] = []

  // Add home item
  items.push({ label: 'Главная', path: '/' })

  // Check if we should hide the last breadcrumb
  const hideLastItem = route.meta.hideLastBreadcrumb === true
  const pathsToProcess = hideLastItem ? paths.slice(0, -1) : paths

  for (let i = 0; i < pathsToProcess.length; i++) {
    const path = pathsToProcess[i]
    const fullPath = '/' + paths.slice(0, i + 1).join('/')

    // If this is the last item and we have a custom page title, use it
    if (i === pathsToProcess.length - 1 && props.currentPageTitle) {
      items.push({ label: props.currentPageTitle, path: fullPath })
    } else {
      let label = getLabel(path ?? '')
      items.push({ label, path: fullPath })
    }
  }

  breadcrumbs.value = items
}

watch(() => route.path, updateBreadcrumbs, { immediate: true })
watch(() => route.query.dealId, updateBreadcrumbs)
watch(() => props.currentPageTitle, updateBreadcrumbs)
watch(() => route.meta, updateBreadcrumbs, { deep: true })
</script>

<template>
  <nav class="flex min-w-0" aria-label="Навигационная цепочка">
    <ol class="flex min-w-0 items-center gap-1 text-sm">
      <li
        v-for="(item, index) in breadcrumbs"
        :key="`${item.path}-${index}`"
        class="flex min-w-0 items-center gap-1"
      >
        <UIcon
          v-if="index > 0"
          name="i-heroicons-chevron-right"
          class="size-3.5 shrink-0 text-gray-300"
          aria-hidden="true"
        />
        <NuxtLink
          v-if="index < breadcrumbs.length - 1"
          :to="item.path"
          class="inline-flex shrink-0 items-center text-gray-500 transition-colors hover:text-gray-800"
          :aria-label="item.path === '/' ? 'Главная' : undefined"
        >
          <UIcon
            v-if="item.path === '/'"
            name="i-heroicons-home"
            class="size-4"
          />
          <span v-else>{{ item.label }}</span>
        </NuxtLink>
        <span
          v-else
          class="truncate font-medium text-gray-900"
          aria-current="page"
        >
          {{ item.label }}
        </span>
      </li>
    </ol>
  </nav>
</template>