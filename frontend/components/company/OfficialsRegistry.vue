<script setup lang="ts">
import type { CompanyOfficial } from '~/types/company'
import { registryRows } from '~/utils/companyOfficials'

const props = defineProps<{ officials: CompanyOfficial[] }>()
const rows = computed(() => registryRows(props.officials))
const columns = [
  { key: 'name', label: 'ФИО' },
  { key: 'position', label: 'Должность' },
  { key: 'basis', label: 'Основание' },
  { key: 'number', label: '№ основания' },
  { key: 'date', label: 'Дата' },
] as const
</script>

<template>
  <section class="registry" aria-label="Реестр должностных лиц">
    <h4 class="mb-4 border-b pb-2 text-lg font-medium text-gray-700">Реестр должностных лиц</h4>
    <p v-if="!rows.length" class="text-sm text-gray-600">Здесь появятся сохранённые сотрудники компании.</p>
    <div v-else class="overflow-hidden rounded-lg border border-gray-200">
      <table class="w-full table-fixed text-left text-sm" aria-label="Должностные лица компании">
        <thead class="bg-gray-50 text-gray-600">
          <tr>
            <th v-for="column in columns" :key="column.key" scope="col" class="font-medium">{{ column.label }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id" class="border-t border-gray-200">
            <td v-for="column in columns" :key="column.key" :data-label="column.label" class="align-top">
              {{ row[column.key] || '—' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.registry { container-type: inline-size; }
th, td { padding: .75rem .625rem; overflow-wrap: anywhere; }
th:first-child { width: 25%; }
th:nth-child(2) { width: 23%; }
th:last-child { width: 6.5rem; }
td:first-child { font-weight: 500; }
@container (max-width: 39rem) {
  thead { display: none; }
  tbody, tr, td { display: block; }
  tr { padding: .625rem .75rem; }
  tr:first-child { border-top: none; }
  td { display: grid; grid-template-columns: 42% 1fr; gap: .5rem; padding: .2rem 0; }
  td::before { content: attr(data-label); color: #475569; font-weight: 400; }
}
</style>
