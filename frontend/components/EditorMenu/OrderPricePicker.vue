<script setup lang="ts">
const { sellerDealId, snapshot, pending, lists, load, loadLists, select } = useOrderPrices()
const open = ref(false)
const selected = ref<number>()

watch(sellerDealId, id => {
  open.value = false
  selected.value = undefined
  if (id && import.meta.client) load()
}, { immediate: true })

async function show() {
  if (!snapshot.value && !await load()) return
  if (!await loadLists()) return
  selected.value = lists.value?.find(list => list.id === snapshot.value?.price_list_id)?.id
  open.value = true
}

async function apply() {
  if (selected.value && await select(selected.value)) open.value = false
}
</script>

<template>
  <div v-if="sellerDealId" class="mt-3 flex gap-1">
    <UInput readonly class="min-w-0 flex-1" placeholder="Прайс-лист" aria-label="Прайс-лист заказа"
      :model-value="snapshot?.name ?? ''" />
    <UButton variant="soft" aria-label="Выбрать прайс-лист" icon="i-lucide-ellipsis"
      :loading="pending" @click="show" />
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
