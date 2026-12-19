<script setup lang="ts">
import type { CompanyOfficial } from '~/types/company'
import { splitCompanyOfficials, upsertOfficial } from '~/utils/companyOfficials'
import OfficialRow from './OfficialRow.vue'
import OfficialsRegistry from './OfficialsRegistry.vue'

const props = defineProps<{ officials: CompanyOfficial[] }>()
const emit = defineEmits<{ 'update:officials': [people: CompanyOfficial[]] }>()
const registry = computed(() => splitCompanyOfficials(props.officials))
const adding = ref(false)
const roles = [
  { key: 'director', title: 'Руководитель организации', object: 'руководителя' },
  { key: 'accountant', title: 'Главный бухгалтер / Бухгалтер', object: 'бухгалтера' },
] as const

function save(person: CompanyOfficial) {
  emit('update:officials', upsertOfficial(props.officials, person))
}

function remove(id: number) {
  emit('update:officials', props.officials.filter(person => person.id !== id))
}
</script>

<template>
  <div class="space-y-6">
    <section v-for="role in roles" :key="role.key" :aria-label="role.title">
      <h4 class="mb-4 border-b pb-2 text-lg font-medium text-gray-700">{{ role.title }}</h4>
      <OfficialRow :person="registry[role.key]" :assignment="role.key" :object-name="role.object"
        @saved="save" @removed="remove" />
    </section>
    <section aria-label="Должностные лица">
      <h4 class="mb-4 border-b pb-2 text-lg font-medium text-gray-700">Должностные лица</h4>
      <div class="space-y-4">
        <OfficialRow v-for="person in registry.employees" :key="person.id" :person="person"
          class="border-b border-gray-200 pb-4" object-name="должностное лицо" @saved="save" @removed="remove" />
        <OfficialRow v-if="adding" object-name="должностное лицо" @cancel="adding = false"
          @saved="save($event); adding = false" />
        <UButton v-else type="button" variant="soft" icon="i-heroicons-plus" @click="adding = true">
          Добавить должностное лицо
        </UButton>
      </div>
    </section>
    <OfficialsRegistry :officials="officials" />
  </div>
</template>
