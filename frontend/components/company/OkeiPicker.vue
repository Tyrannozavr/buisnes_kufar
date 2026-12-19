<script setup lang="ts">
import { unitsOfMeasurementQuery } from '~/queries/purchases'
import { okeiGroups } from '~/utils/okeiRegistry'

defineProps<{ selected: string }>()
const emit = defineEmits<{ select: [symbol: string] }>()
const search = ref('')
const { data, status, refetch, isLoading } = useQuery(() => unitsOfMeasurementQuery())
const groups = computed(() => okeiGroups(data.value ?? [], search.value))
</script>

<template>
  <div class="space-y-3">
    <UInput v-model="search" type="search" autofocus class="w-full" icon="i-heroicons-magnifying-glass"
      aria-label="Поиск по ОКЕИ" placeholder="Код, название или обозначение" @keydown.enter.prevent />
    <p v-if="status === 'pending'" role="status" class="py-6 text-center text-sm">Загрузка единиц измерения…</p>
    <div v-else-if="status === 'error'" class="space-y-3 py-4 text-center">
      <p role="alert">Не удалось загрузить реестр ОКЕИ</p>
      <UButton type="button" variant="soft" :loading="isLoading" @click="refetch()">Повторить</UButton>
    </div>
    <p v-else-if="!groups.length" role="status" class="py-6 text-center text-sm">
      {{ data?.length ? 'Ничего не найдено. Измените запрос.' : 'В реестре пока нет единиц измерения.' }}
    </p>
    <div v-else class="overflow-hidden rounded-lg border border-gray-200 text-sm">
      <div class="unit-grid bg-gray-50 py-2 text-xs font-medium text-gray-600">
        <span>Код ОКЕИ</span><span>Наименование</span><span>Обозначение</span>
      </div>
      <div class="max-h-[min(48dvh,25rem)] overflow-y-auto overscroll-contain">
        <section v-for="group in groups" :key="group.title" :aria-label="group.title">
          <h4 class="border-y border-gray-200 bg-gray-50 px-3 py-1.5 text-xs font-semibold text-gray-700">{{ group.title }}</h4>
          <button v-for="unit in group.items" :key="unit.id" type="button"
            class="unit-grid min-h-11 w-full cursor-pointer text-left hover:bg-gray-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
            :class="{ 'bg-primary/10 text-primary-800': selected === unit.symbol }"
            :aria-pressed="selected === unit.symbol" @click="emit('select', unit.symbol)">
            <span class="tabular-nums text-gray-600">{{ unit.code }}</span>
            <span class="break-words">{{ unit.name }}</span>
            <span class="flex items-center justify-between font-medium">
              {{ unit.symbol }}
              <UIcon v-if="selected === unit.symbol" name="i-heroicons-check" class="size-4" />
            </span>
          </button>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.unit-grid {
  display: grid;
  grid-template-columns: 4rem minmax(0, 1fr) 5.5rem;
  align-items: center;
  gap: .5rem;
  padding-inline: .75rem;
}
@media (max-width: 420px) {
  .unit-grid { grid-template-columns: 2.5rem minmax(0, 1fr) 5rem; padding-inline: .5rem; }
}
</style>
