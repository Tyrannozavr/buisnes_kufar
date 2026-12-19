<script setup lang="ts">
import {ref, watch} from 'vue'
import type {
  BusinessType,
  CompanyDataFormProps,
  CompanyDataFormState,
  CompanyOfficial,
  CompanyResponse,
  CompanyUpdate,
  TradeActivity
} from '~/types/company'
import type {LocationItem} from '~/types/location'
import {uploadCompanyLogo} from '~/api/companyOwner'
import { registrationErrors, registrationFields } from '~/utils/companyRegistration'

const props = defineProps<CompanyDataFormProps>()

const emit = defineEmits<{
  (e: 'save', data: CompanyUpdate): void
  (e: 'update:officials', officials: CompanyOfficial[]): void
  (e: 'logo-updated', data: CompanyResponse): void
}>()

const uploadingLogo = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)

// Transform company data from snake_case to camelCase
const transformCompanyData = (companyData: CompanyResponse | undefined): CompanyDataFormState => {
  if (!companyData) {
    return {
      name: '',
      fullName: '',
      inn: '',
      kpp: '',
      ogrn: '',
      registrationDate: '',
      type: 'ООО',
      tradeActivity: 'Продавец' as TradeActivity,
      businessType: 'Производство товаров' as BusinessType,
      activityType: 'Деятельность не указана',
      description: null,
      website: null,
      legalAddress: null,
      phone: null,
      email: null,
      productionAddress: null,
      country: undefined,
      federalDistrict: undefined,
      region: undefined,
      city: undefined,
      officials: [],
      logo: null,
      logo_url: null,
      currentAccountNumber: undefined,
      bic: undefined,
      correspondentBankAccount: undefined,
      bankName: undefined,
      vatRate: undefined,
      index: undefined,
    }
  }

  const { 
    country: countryValue, 
    federal_district: federalDistrictValue, 
    region: regionValue, 
    city: cityValue,
    trade_activity: tradeActivityValue,
    business_type: businessTypeValue,
    activity_type: activityTypeValue,
    description: descriptionValue,
    website: websiteValue,
    legal_address: legalAddressValue,
    phone: phoneValue,
    email: emailValue,
    production_address: productionAddressValue,
    officials: officialsValue,
    logo: logoValue,
    logo_url: logoUrlValue,
    full_name: fullNameValue,
    inn: innValue,
    kpp: kppValue,
    ogrn: ogrnValue,
    registration_date: registrationDateValue,
    type: typeValue,
		current_account_number: currentAccountNumberValue,
		bic: bicValue,
    vat_rate: vatRateValue,
		correspondent_bank_account: correspondentBankAccountValue,
		bank_name: bankNameValue,
		index: indexValue
  } = companyData

  // Для локации создаем объекты LocationItem из строковых значений
  // Поддерживаем как существующие значения из списков, так и произвольные
  const country = countryValue ? { label: countryValue, value: countryValue } : undefined
  const federalDistrict = federalDistrictValue ? { label: federalDistrictValue, value: federalDistrictValue } : undefined
  const region = regionValue ? { label: regionValue, value: regionValue } : undefined
  const city = cityValue ? { label: cityValue, value: cityValue } : undefined

  return {
    name: companyData.name,
    fullName: fullNameValue,
    inn: innValue,
    kpp: kppValue,
    ogrn: ogrnValue,
    registrationDate: registrationDateValue?.slice(0, 10) ?? '',
    type: typeValue,
    tradeActivity: tradeActivityValue,
    businessType: businessTypeValue,
    activityType: activityTypeValue,
    description: descriptionValue,
    website: websiteValue,
    legalAddress: legalAddressValue,
    phone: phoneValue,
    email: emailValue,
    productionAddress: productionAddressValue,
    country,
    federalDistrict,
    region,
    city,
    officials: officialsValue ?? [],
    logo: logoValue,
    logo_url: logoUrlValue,
    currentAccountNumber: currentAccountNumberValue ?? undefined,
    bic: bicValue ?? undefined,
    vatRate: vatRateValue ?? undefined,
    correspondentBankAccount: correspondentBankAccountValue ?? undefined,
    bankName: bankNameValue ?? undefined,
    index: indexValue ?? undefined
  }
}

// Transform form data back to snake_case for API
const transformFormData = (formData: CompanyDataFormState): CompanyUpdate => {
  const { 
    country: countryItem, 
    federalDistrict: federalDistrictItem, 
    region: regionItem, 
    city: cityItem,
    name: nameValue,
    fullName: fullNameValue,
    inn: innValue,
    kpp: kppValue,
    ogrn: ogrnValue,
    registrationDate: registrationDateValue,
    type: typeValue,
    tradeActivity: tradeActivityValue,
    businessType: businessTypeValue,
    activityType: activityTypeValue,
    description: descriptionValue,
    website: websiteValue,
    legalAddress: legalAddressValue,
    phone: phoneValue,
    email: emailValue,
    productionAddress: productionAddressValue,
    currentAccountNumber: currentAccountNumberValue,
    bic: bicValue,
    vatRate: vatRateValue,
    correspondentBankAccount: correspondentBankAccountValue,
    bankName: bankNameValue,
    index: indexValue
  } = formData

  return {
    name: nameValue,
    full_name: fullNameValue,
    inn: innValue ? String(innValue).trim() : innValue,
    ...(registrationFields(typeValue).requiresKpp ? { kpp: String(kppValue ?? '').trim() } : {}),
    ogrn: ogrnValue ? String(ogrnValue).trim() : ogrnValue,
    registration_date: registrationDateValue,
    type: typeValue,
    trade_activity: tradeActivityValue,
    business_type: businessTypeValue || 'Производство товаров',
    activity_type: activityTypeValue || 'Деятельность не указана',
    description: descriptionValue,
    website: websiteValue,
    legal_address: legalAddressValue,
    phone: phoneValue,
    email: emailValue,
    production_address: productionAddressValue,
    country: (countryItem as LocationItem)?.value,
    federal_district: (federalDistrictItem as LocationItem)?.value,
    region: (regionItem as LocationItem)?.value,
    city: (cityItem as LocationItem)?.value,
    current_account_number: currentAccountNumberValue,
    bic: bicValue,
    vat_rate: vatRateValue,
    correspondent_bank_account: correspondentBankAccountValue,
    bank_name: bankNameValue,
    index: indexValue
  }
}

// Инициализация состояния формы
const formState = ref<CompanyDataFormState>(transformCompanyData(props.company))

// Обновление формы при изменении props.company
watch(() => props.company, (newCompany) => {
  formState.value = transformCompanyData(newCompany)
})

const positions = [
  {label: 'Генеральный директор', value: 'Генеральный директор'},
  {label: 'Финансовый директор', value: 'Финансовый директор'},
  {label: 'Главный бухгалтер', value: 'Главный бухгалтер'},
  {label: 'Коммерческий директор', value: 'Коммерческий директор'},
  {label: 'Технический директор', value: 'Технический директор'},
  {label: 'Руководитель отдела продаж', value: 'Руководитель отдела продаж'},
  {label: 'Руководитель отдела закупок', value: 'Руководитель отдела закупок'},
  {label: 'Руководитель производства', value: 'Руководитель производства'}
]

const handleLogoUpload = async (event: Event) => {
  const input = event.target as HTMLInputElement
  if (!input.files?.length) return
  
  const file = input.files[0]
  if (file && !uploadingLogo.value && !props.loading) {
    uploadingLogo.value = true
    try {
      const response = await uploadCompanyLogo(file)
      if (response) {
        formState.value.logo = response.logo
        formState.value.logo_url = response.logo_url
        // Emit event with updated company data
        emit('logo-updated', response)
        useToast().add({
          title: 'Успешно',
          description: 'Логотип компании обновлен',
          color: 'success'
        })
      }
    } catch (error) {
      let message = "Не удалось загрузить логотип"
      if ((error as any).statusCode === 404) {
        message = "Сначала заполните и сохраните данные компании"
      }
      useToast().add({
        title: 'Ошибка',
        description: message,
        color: 'error'
      })
    } finally {
      input.value = ''
      uploadingLogo.value = false
    }
  }
}

const handleSubmit = async () => {
  if (props.loading || uploadingLogo.value) return

  const data: CompanyUpdate = transformFormData(formState.value)

  const errors = validateForm()
  if (errors.length > 0) {
    useToast().add({
      title: 'Ошибка валидации',
      description: errors.join('\n'),
      color: 'error'
    })
    return
  }

  emit('save', data)
}

// Добавляем определение positionOptions
const positionOptions = positions.map(pos => ({
  label: pos.label,
  value: pos.value
}))

const validateForm = () => {
  const errors: string[] = []
  
  if (!formState.value.name) {
    errors.push('Введите название организации')
  }
  if (!formState.value.type) {
    errors.push('Выберите тип организации')
  }
  if (!formState.value.fullName) {
    errors.push('Введите полное юридическое название организации')
  }
  errors.push(...registrationErrors(formState.value))
  if (!formState.value.tradeActivity) {
    errors.push('Выберите тип торговой деятельности')
  }
  if (!formState.value.legalAddress) {
    errors.push('Введите юридический адрес')
  }
  if (!formState.value.productionAddress) {
    errors.push('Введите адрес производства')
  }
  if (!formState.value.phone) {
    errors.push('Введите телефон')
  }
  if (!formState.value.email) {
    errors.push('Введите email')
  }
  
  return errors
}

// Обработчик обновления должностных лиц
const handleOfficialsUpdate = (officials: CompanyOfficial[]) => {
  formState.value.officials = officials
  emit('update:officials', officials)
}

</script>

<template>
  <UCard>
    <UForm
        :state="formState"
        :disabled="loading"
        @submit="handleSubmit"
    >
      <div class="space-y-8">
        <!-- 1. Логотип компании -->
        <div>
          <h4 class="text-lg font-medium mb-4 text-gray-700 border-b pb-2">Логотип компании</h4>
          <div class="flex items-center gap-4">
            <UAvatar
                :src="formState.logo_url || undefined"
                size="xl"
                :alt="formState.name"
            />
            <input
                ref="fileInputRef"
                type="file"
                accept="image/*"
                class="hidden"
                @change="handleLogoUpload"
            />
            <UButton
                type="button"
                :loading="uploadingLogo"
                color="secondary"
                variant="soft"
                icon="i-heroicons-photo"
                @click="fileInputRef?.click()"
            >
              Загрузить логотип
            </UButton>
            <UTooltip
                text="Выберите изображение для Вашей компании. Логотип компании будет отображаться на основных страницах сайта, улучшать наглядность и повышать узнаваемость компании">
              <UIcon name="i-heroicons-question-mark-circle" class="text-gray-400"/>
            </UTooltip>
          </div>
        </div>

        <!-- 2. Информация о компании -->
        <CompanyInfoSection
            v-model:formState="formState"
        />

        <!-- 3. Реквизиты компании -->
        <CompanyDetailsSection
            v-model:formState="formState"
        />

				<!-- Платежные реквизиты компании -->
				<CompanyPaymentsSection 
						v-model:formState="formState"
				/>

<!--         4. Должностные лица -->
        <CompanyOfficialsSection
            :officials="formState.officials"
            @update:officials="handleOfficialsUpdate"
        />

        <!-- 5. Контактные данные -->
        <CompanyContactSection
            v-model:formState="formState"
        />
      </div>
      <div class="flex">
        <UButton
            type="submit"
            color="primary"
            :loading="loading"
            :disabled="uploadingLogo"
            class="w-full mt-3 cursor-pointer"
        >
          <span class="mx-auto">Сохранить</span>
        </UButton>
      </div>
    </UForm>
  </UCard>
</template>