<script setup lang="ts">
import type { CompanyOfficial, CompanyOfficialBase } from '~/types/company'
import type { OfficialRole } from '~/types/dealResponse'
import { useOfficialsApi } from '~/api/me/officials'
import { officialPayload } from '~/utils/companyOfficials'

const props = defineProps<{
  person?: CompanyOfficial
  assignment?: OfficialRole
  objectName: string
}>()
const emit = defineEmits<{ saved: [person: CompanyOfficial], removed: [id: number], cancel: [] }>()
const api = useOfficialsApi()
const toast = useToast()
const bases = ['устава', 'приказа', 'протокола', 'решения', 'доверенности', 'трудового договора', 'выписки из ЕГРЮЛ']
const basisOptions = computed(() => {
  const current = props.person?.base_document
  return current && !bases.includes(current) ? [current, ...bases] : bases
})
const editing = ref(!props.assignment && !props.person)
const draft = ref<CompanyOfficialBase>({ position: '', full_name: '' })
const row = computed(() => editing.value ? draft.value : props.person)
const confirming = ref(false)
const busy = ref(false)

function edit() {
  draft.value = { position: '', full_name: '', ...props.person }
  editing.value = true
}

function cancel() {
  editing.value = false
  confirming.value = false
  emit('cancel')
}

async function submit() {
  if (busy.value) return
  const person = props.person
  const payload = officialPayload(draft.value, props.assignment, !person)
  if (!confirming.value && !payload) {
    toast.add({ title: 'Укажите должность и ФИО', color: 'error' })
    return
  }
  busy.value = true
  try {
    if (confirming.value && person) {
      await api.deleteOfficial(person.id)
      emit('removed', person.id)
    } else if (payload) {
      const saved = person ? await api.updateOfficial(person.id, payload) : await api.createOfficial(payload)
      emit('saved', saved)
    }
    toast.add({ title: confirming.value ? 'Запись удалена' : 'Данные сохранены', color: 'success' })
    editing.value = confirming.value = false
  } catch (error) {
    toast.add({ title: 'Не удалось изменить запись', description: error instanceof Error ? error.message : undefined, color: 'error' })
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="official-row">
    <div class="identity">
      <UFormField label="Должность" :required="editing" class="min-w-0">
        <UInput class="w-full" :model-value="row?.position" :disabled="!editing || busy" maxlength="100"
          @update:model-value="draft.position = String($event)" @keydown.enter.prevent="submit" />
      </UFormField>
      <UFormField label="ФИО" :required="editing" class="min-w-0">
        <UInput class="w-full" :model-value="row?.full_name" :disabled="!editing || busy" maxlength="255"
          @update:model-value="draft.full_name = String($event)" @keydown.enter.prevent="submit" />
      </UFormField>
      <div class="flex justify-end items-center gap-2">
        <template v-if="editing || confirming">
          <UButton type="button" :color="confirming ? 'error' : 'primary'" :loading="busy" @click="submit">
            {{ confirming ? 'Удалить' : 'Сохранить' }}
          </UButton>
          <UButton type="button" color="neutral" variant="soft" :disabled="busy" @click="cancel">Отмена</UButton>
        </template>
        <template v-else>
          <UButton type="button" variant="soft" :icon="person ? 'i-heroicons-pencil' : 'i-heroicons-plus'" @click="edit">
            {{ person ? 'Изменить' : 'Добавить' }}
          </UButton>
          <UButton v-if="person" type="button" color="error" variant="soft" icon="i-heroicons-trash"
            :aria-label="`Удалить ${objectName}`" @click="confirming = true" />
        </template>
      </div>
    </div>
    <p v-if="confirming" class="mt-2 text-sm text-right text-error">Удалить {{ objectName }}?</p>
    <div v-if="editing || !assignment" class="basis mt-3">
      <UCheckbox class="whitespace-nowrap" label="На основании" :model-value="!!row?.is_base"
        :disabled="!editing || busy" @update:model-value="draft.is_base = $event === true" />
      <USelect class="w-full min-w-0" :items="basisOptions" placeholder="Основание" aria-label="Основание"
        :disabled="!editing || busy || !row?.is_base" :model-value="row?.base_document || undefined"
        @update:model-value="draft.base_document = $event" />
      <UInput class="w-full min-w-0" maxlength="255" placeholder="Название документа" aria-label="Название документа"
        :disabled="!editing || busy || !row?.is_base" :model-value="row?.base_document_name ?? ''"
        @update:model-value="draft.base_document_name = String($event)" />
    </div>
    <div v-if="editing && draft.is_base" class="identity mt-3">
      <UFormField label="№ основания" class="min-w-0">
        <UInput v-model="draft.base_document_number" class="w-full" maxlength="100" placeholder="Например, 002/Б"
          :disabled="busy" @keydown.enter.prevent="submit" />
      </UFormField>
      <UFormField label="Дата основания" class="min-w-0">
        <UInput v-model="draft.base_document_date" type="date" class="w-full" :disabled="busy" max="9999-12-31" />
      </UFormField>
    </div>
  </div>
</template>

<style scoped>
.official-row { container-type: inline-size; }
.identity, .basis { display: grid; gap: 0.75rem; align-items: end; }
.basis { align-items: center; }
@container (min-width: 32rem) {
  .identity { grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr) 10.5rem; }
  .basis { grid-template-columns: max-content minmax(0, 1fr) minmax(0, 1.5fr); }
}
</style>
