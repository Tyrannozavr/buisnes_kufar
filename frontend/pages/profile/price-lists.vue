<script setup lang="ts">
import { usePriceListsApi, type PriceList } from '~/api/me/priceLists'

definePageMeta({ layout: 'profile' })

const api = usePriceListsApi()
const toast = useToast()
const lists = ref<PriceList[]>([])
const newName = ref('')
const draft = ref<PriceList>()
const deleting = ref<PriceList>()
const busy = ref(false)
const failed = ref(false)

async function run(action: () => Promise<void>, message: string) {
  if (busy.value) return
  busy.value = true
  try {
    await action()
  } catch (error) {
    toast.add({ title: message, description: error instanceof Error ? error.message : undefined, color: 'error' })
  } finally {
    busy.value = false
  }
}

function load() {
  return run(async () => {
    failed.value = true
    lists.value = await api.list()
    failed.value = false
  }, 'Не удалось загрузить прайс-листы')
}
onMounted(load)

function create() {
  const name = newName.value.trim()
  if (!name) return
  return run(async () => {
    draft.value = { id: 0, name, items: await api.catalog() }
  }, 'Не удалось загрузить товары')
}

function edit(list: PriceList) {
  draft.value = { ...list, items: list.items.map(item => ({ ...item })) }
}

function save() {
  const list = draft.value
  if (!list || !list.name.trim() || !list.items.length) return
  if (list.items.some(item => !item.name.trim() || !Number.isFinite(item.price) || item.price < 0
    || !Number.isFinite(item.excise) || item.excise < 0)) {
    toast.add({ title: 'Проверьте наименования, цены и акцизы', color: 'warning' })
    return
  }
  return run(async () => {
    const saved = await api.save({
      ...list, name: list.name.trim(),
      items: list.items.map(row => ({
        ...row, name: row.name.trim(), article: row.article.trim(), accounting_code: row.accounting_code?.trim() || null,
      })),
    })
    if (list.id) lists.value = lists.value.map(row => row.id === list.id ? saved : row)
    else {
      lists.value.push(saved)
      newName.value = ''
    }
    draft.value = undefined
    toast.add({ title: 'Прайс-лист сохранён', color: 'success' })
  }, 'Не удалось сохранить прайс-лист')
}

function remove() {
  const list = deleting.value
  if (!list) return
  return run(async () => {
    await api.remove(list.id)
    lists.value = lists.value.filter(row => row.id !== list.id)
    deleting.value = undefined
  }, 'Не удалось удалить прайс-лист')
}
</script>

<template>
  <section class="rounded-lg border border-gray-200 bg-white p-4 sm:p-6 space-y-4">
    <div>
      <h2 class="text-lg font-medium text-gray-900">Реестр прайс-листов</h2>
      <p class="mt-1 text-sm text-gray-500">Используются для формирования Счетов для различных организаций</p>
    </div>
    <p v-if="busy && failed" class="text-sm text-gray-500">Загрузка…</p>
    <UButton v-else-if="failed" variant="soft" @click="load">Повторить загрузку</UButton>
    <template v-else>
      <ul v-if="lists.length" class="space-y-3">
        <li v-for="list in lists" :key="list.id"
          class="flex flex-wrap gap-2 items-center rounded-md border border-gray-100 bg-gray-50/80 p-3">
          <span class="flex-1 min-w-32 text-sm break-words">{{ list.name }}</span>
          <UButton size="sm" variant="soft" color="neutral" :disabled="busy" @click="edit(list)">Редактировать</UButton>
          <UButton size="sm" variant="ghost" color="error" :disabled="busy" @click="deleting = list">Удалить</UButton>
        </li>
      </ul>
      <p v-else class="text-sm text-gray-500">Прайс-листов пока нет.</p>
      <form class="flex flex-wrap gap-2 items-end" @submit.prevent="create">
        <UFormField label="Новый прайс-лист" class="flex-1 min-w-44">
          <UInput v-model="newName" class="w-full" placeholder="Наименование прайс-листа" :disabled="busy" />
        </UFormField>
        <UButton type="submit" :loading="busy && !draft && !deleting" :disabled="!newName.trim() || busy">Создать</UButton>
      </form>
    </template>

    <UModal :open="!!draft" title="Прайс-лист" :ui="{ content: 'sm:max-w-6xl' }"
      :dismissible="!busy" :close="!busy" @update:open="open => { if (!open && !busy) draft = undefined }">
      <template #body>
        <form v-if="draft" id="price-list-form" @submit.prevent="save">
          <fieldset :disabled="busy" class="min-w-0 space-y-4">
            <UFormField label="Наименование прайс-листа">
              <UInput v-model="draft.name" required class="w-full" />
            </UFormField>
            <div class="overflow-x-auto">
              <table class="min-w-[850px] w-full border-separate border-spacing-1.5 text-sm text-left">
                <thead>
                  <tr>
                    <th class="w-1/6">Код товара (система учета)</th>
                    <th class="w-1/6">Артикул</th>
                    <th>Наименование</th>
                    <th class="w-1/6">Цена за ед. измерения</th>
                    <th class="w-1/6">Цена акциза за ед. измерения</th>
                    <th class="w-10" />
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(item, index) in draft.items" :key="index">
                    <td><UInput v-model="item.accounting_code" aria-label="Код товара" class="w-full" /></td>
                    <td><UInput v-model="item.article" aria-label="Артикул" class="w-full" /></td>
                    <td><UInput v-model="item.name" aria-label="Наименование" required class="w-full" /></td>
                    <td><UInput v-model.number="item.price" aria-label="Цена" type="number" min="0" step="any" required class="w-full" /></td>
                    <td><UInput v-model.number="item.excise" aria-label="Акциз" type="number" min="0" step="any" required class="w-full" /></td>
                    <td>
                      <UButton icon="i-lucide-trash-2" color="error" variant="ghost" :aria-label="`Удалить строку ${index + 1}`"
                        @click="draft.items.splice(index, 1)" />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <UButton variant="soft" icon="i-lucide-plus"
              @click="draft.items.push({ product_id: null, accounting_code: null, name: '', article: '', price: 0, excise: 0 })">
              Добавить
            </UButton>
          </fieldset>
        </form>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-3">
          <UButton variant="outline" color="neutral" :disabled="busy" @click="draft = undefined">Закрыть</UButton>
          <UButton type="submit" form="price-list-form" :loading="busy" :disabled="!draft?.name.trim() || !draft.items.length">Сохранить</UButton>
        </div>
      </template>
    </UModal>

    <UModal :open="!!deleting" title="Удалить прайс-лист?" :dismissible="!busy" :close="!busy"
      @update:open="open => { if (!open && !busy) deleting = undefined }">
      <template #body><p class="break-words">{{ deleting?.name }}</p></template>
      <template #footer>
        <UButton color="error" :loading="busy" @click="remove">Удалить</UButton>
        <UButton variant="soft" color="neutral" :disabled="busy" @click="deleting = undefined">Отмена</UButton>
      </template>
    </UModal>
  </section>
</template>
