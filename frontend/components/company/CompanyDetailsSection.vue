<script setup lang="ts">
import type { CompanyDataFormState } from '~/types/company'
import { registrationFields } from '~/utils/companyRegistration'

const props = defineProps<{
  formState: CompanyDataFormState
}>()

const emit = defineEmits(['update:formState'])
const fields = computed(() => registrationFields(props.formState.type))

const updateField = (field: keyof CompanyDataFormState, value: string | number) => {
  emit('update:formState', {
    ...props.formState,
    [field]: value
  })
}
</script>

<template>
  <div>
    <h4 class="text-lg font-medium mb-4 text-gray-700 border-b pb-2">Реквизиты компании</h4>
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <UFormField label="Полное название организации" required>
        <UInput
            :model-value="formState.fullName"
            class="min-w-4/5"
            @update:model-value="value => updateField('fullName', value)"
        />
      </UFormField>

      <UFormField label="ИНН" required>
        <UInput
            :model-value="formState.inn"
            type="text"
            inputmode="numeric"
            :placeholder="`${fields.innLength} цифр`"
            :maxlength="fields.innLength"
            @update:model-value="value => updateField('inn', value)"
        />
      </UFormField>

      <UFormField :label="fields.name" required>
        <UInput
            :model-value="formState.ogrn"
            type="text"
            inputmode="numeric"
            :placeholder="`${fields.ogrnLength} цифр`"
            :maxlength="fields.ogrnLength"
            @update:model-value="value => updateField('ogrn', value)"
        />
      </UFormField>
      <UFormField v-if="fields.requiresKpp" label="КПП" required>
        <UInput
            :model-value="formState.kpp"
            type="text"
            placeholder="9 цифр"
            maxlength="9"
            @update:model-value="value => updateField('kpp', value)"
        />
      </UFormField>
      <UFormField :label="`Дата присвоения ${fields.name}`" required>
        <UInput
            :model-value="formState.registrationDate"
            type="date"
            @update:model-value="value => updateField('registrationDate', value)"
        />
      </UFormField>
    </div>
  </div>
</template> 