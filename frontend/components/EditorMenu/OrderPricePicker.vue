<script setup lang="ts">
const { sellerDealId, snapshot, pending, lists, pickerOpenRequest, load, loadLists, select } = useOrderPrices()
const route = useRoute()
const router = useRouter()
const open = ref(false)
const selected = ref<number>()
const missingList = computed(() => !snapshot.value?.name)

watch(sellerDealId, id => {
  open.value = false
  selected.value = undefined
  if (id && import.meta.client) load()
}, { immediate: true })

async function waitIdle() {
  if (!pending.value) return
  await new Promise<void>(resolve => {
    const stop = watch(pending, value => {
      if (!value) {
        stop()
        resolve()
      }
    })
  })
}

async function show() {
  await waitIdle()
  if (!snapshot.value && !await load()) return
  await waitIdle()
  if (!lists.value && !await loadLists()) return
  selected.value = lists.value?.find(list => list.id === snapshot.value?.price_list_id)?.id
  open.value = true
}

async function apply() {
  if (selected.value && await select(selected.value)) open.value = false
}

watch(pickerOpenRequest, (next, prev) => {
  if (next > (prev ?? 0)) void show()
})

watch(
  () => [sellerDealId.value, route.query.pickPrice] as const,
  async ([id, flag]) => {
    if (!id || flag !== '1') return
    await show()
    if (route.query.pickPrice !== '1') return
    const query = { ...route.query }
    delete query.pickPrice
    await router.replace({ query, hash: route.hash || '#order' })
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="sellerDealId" id="orderPricePicker" class="flex flex-col gap-1.5">
    <span class="px-0.5 text-[11px] leading-none text-neutral-400 dark:text-neutral-500">
      Прайс-лист
    </span>
    <button
      type="button"
      class="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-sm transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary disabled:cursor-not-allowed disabled:opacity-75"
      :class="missingList
        ? 'bg-warning/10 text-warning ring ring-inset ring-warning/40 hover:bg-warning/15'
        : 'bg-default text-highlighted ring ring-inset ring-accented hover:bg-elevated'"
      :disabled="pending"
      aria-label="Выбрать прайс-лист"
      @click="show"
    >
      <span class="min-w-0 flex-1 truncate" :class="missingList ? '' : 'font-medium'">
        {{ pending && !snapshot ? 'Загрузка…' : (snapshot?.name || 'Выберите прайс-лист') }}
      </span>
      <UIcon
        :name="pending ? 'i-lucide-loader-circle' : 'i-lucide-ellipsis'"
        class="size-4 shrink-0"
        :class="pending ? 'animate-spin' : 'opacity-70'"
      />
    </button>
    <p class="px-0.5 text-[11px] leading-snug text-neutral-500">
      {{ missingList
        ? 'Цены в заказе появятся после выбора. На бланке нажмите на цену.'
        : 'Цены в заказе из этого списка. Нажмите, чтобы сменить.' }}
    </p>
    <UModal v-model:open="open" title="Прайс-лист заказа" :dismissible="!pending" :close="!pending">
      <template #body>
        <URadioGroup v-if="lists?.length" v-model="selected"
          :items="lists.map(list => ({ value: list.id, label: list.name }))" :disabled="pending" />
        <p v-else>Сначала создайте прайс-лист в разделе «Прайс-лист» личного кабинета.</p>
      </template>
      <template #footer>
        <UButton :disabled="!selected" :loading="pending" @click="apply">Выбрать</UButton>
        <UButton color="neutral" variant="soft" :disabled="pending" @click="open = false">Отмена</UButton>
      </template>
    </UModal>
  </div>
</template>
