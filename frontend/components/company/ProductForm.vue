<script setup lang="ts">
import type { Product } from '~/types/product'
import { productDraft } from '~/utils/productDraft'
import OkeiPicker from './OkeiPicker.vue'
import { uploadProductImages, deleteProductImage } from '~/api/me/products'

const props = defineProps({
  saving: Boolean,
  product: {
    type: Object as PropType<Product | null>,
    default: null
  },
  modelValue: {
    type: Boolean,
    default: false
  }
});

const emit = defineEmits(['save', 'update:modelValue', 'images-updated']);
const formId = useId()

const formData = ref(productDraft())

const loading = ref(false);
const busy = computed(() => props.saving || loading.value)

const pickerOpen = ref(false)
function selectUnit(symbol: string) {
  formData.value.unit_of_measurement = symbol
  pickerOpen.value = false
}

// Повторное открытие той же карточки не должно возвращать несохранённый черновик.
watch(() => props.modelValue, (open, _, onCleanup) => {
  if (!open) return
  pickerOpen.value = false
  formData.value = productDraft(props.product)
  if (!props.product) {
    onCleanup(() => formData.value.images.forEach(url => URL.revokeObjectURL(url)))
  }
}, { immediate: true });

// Add a new characteristic field
const addCharacteristic = () => {
  formData.value.characteristics.push({ name: '', value: '' });
};

// Remove a characteristic field
const removeCharacteristic = (index: number) => {
  formData.value.characteristics.splice(index, 1);
};

// Handle image upload for new products
const handleImageUpload = async (event: Event) => {
  const target = event.target as HTMLInputElement;
  const files = Array.from(target.files ?? [])
  target.value = ''
  if (busy.value || !files.length) return

  if (props.product?.id) {
    // Для существующих продуктов - загружаем через API
    loading.value = true;
    try {
      const response = await uploadProductImages(props.product.id, files);
      
      if (response) {
        formData.value.images = response.images;
        emit('images-updated', response)
        useToast().add({
          title: 'Успешно',
          description: 'Изображения загружены',
          color: 'success'
        });
      }
    } catch (error) {
      useToast().add({
        title: 'Ошибка',
        description: 'Не удалось загрузить изображения',
        color: 'error'
      });
    } finally {
      loading.value = false;
    }
  } else {
    // Для новых продуктов - добавляем в локальный массив
    for (const file of files) {
      formData.value.images.push(URL.createObjectURL(file))
      formData.value.selectedFiles.push(file)
    }
  }
};

// Remove an image
const removeImage = async (index: number) => {
  if (busy.value) return
  if (props.product?.id) {
    // Для существующих продуктов - удаляем через API
    loading.value = true;
    try {
      const response = await deleteProductImage(props.product.id, index);
      
      if (response) {
        formData.value.images = response.images;
        emit('images-updated', response)
        useToast().add({
          title: 'Успешно',
          description: 'Изображение удалено',
          color: 'success'
        });
      }
    } catch (error) {
      useToast().add({
        title: 'Ошибка',
        description: 'Не удалось удалить изображение',
        color: 'error'
      });
    } finally {
      loading.value = false;
    }
  } else {
    // Для новых продуктов - удаляем из локальных массивов
    const [preview] = formData.value.images.splice(index, 1)
    if (preview) URL.revokeObjectURL(preview)
    formData.value.selectedFiles.splice(index, 1);
  }
};

const parseOptionalWeight = (value: number | string | null | undefined): number | null => {
  if (value === null || value === undefined || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

// Submit form
const handleSubmit = () => {
  if (busy.value) return
  // Новые позиции — товары, при редактировании сохраняем исходный тип.
  const { images, selectedFiles, ...rest } = formData.value;
  const submitData = {
    ...rest,
    accounting_code: rest.accounting_code.trim() || null,
    net_weight: parseOptionalWeight(formData.value.net_weight as number | string | null),
    gross_weight: parseOptionalWeight(formData.value.gross_weight as number | string | null),
  };
  
  if (props.product?.id) {
    emit('save', submitData);
  } else {
    emit('save', { ...submitData, files: selectedFiles });
  }
};

// Reference to the file input element
const fileInputRef = ref<HTMLInputElement | null>(null);

// Trigger file input click
const triggerFileInput = () => {
  if (!busy.value && fileInputRef.value) {
    fileInputRef.value.click();
  }
};

// Update the close handler
const handleClose = () => {
  if (!busy.value) emit('update:modelValue', false);
};
</script>


<template>
  <UModal :open="modelValue" :dismissible="!busy" @update:open="!$event && handleClose()">
    <template #header>
      <div class="flex justify-between items-center">
        <h3 class="text-xl font-semibold">
          {{ product ? 'Редактировать продукт' : 'Добавить продукт' }}
        </h3>
        <UButton
          color="neutral"
          variant="ghost"
          icon="i-heroicons-x-mark"
          :disabled="busy"
          @click="handleClose"
        />
      </div>
    </template>
    <template #body>
      <div class="p-4">
        <form :id="formId" class="space-y-6" :inert="saving" @submit.prevent="handleSubmit">
          <!-- Изображения (для всех продуктов) -->
          <UFormField label="Изображения">
            <div class="space-y-4">
              <!-- Hidden file input -->
              <input
                  ref="fileInputRef"
                  type="file"
                  multiple
                  accept="image/*"
                  @change="handleImageUpload"
                  class="hidden"
              />

              <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                <!-- Existing images -->
                <div
                    v-for="(image, index) in formData.images"
                    :key="index"
                    class="relative aspect-square rounded-lg border overflow-hidden group"
                >
                  <img :src="image" :alt="'Preview ' + (index + 1)" class="w-full h-full object-cover">
                  <div class="absolute inset-0 bg-transparent group-hover:bg-black/30 transition-all flex items-center justify-center">
                    <UButton
                        type="button"
                        color="error"
                        variant="solid"
                        size="xs"
                        icon="i-heroicons-trash"
                        class="opacity-0 group-hover:opacity-100 transform transition-all"
                        :loading="loading"
                        @click="removeImage(index)"
                    />
                  </div>
                </div>

                <!-- Add image button styled like an image -->
                <div
                    class="aspect-square rounded-lg border-2 border-dashed border-gray-300 flex items-center justify-center
                  cursor-pointer hover:bg-gray-50 transition-colors"
                    @click="triggerFileInput"
                >
                  <div class="text-center">
                    <UIcon name="i-heroicons-plus" class="h-8 w-8 text-gray-400 mx-auto" />
                    <p class="mt-1 text-sm text-gray-500">Добавить</p>
                  </div>
                </div>
              </div>
            </div>
          </UFormField>

          <UFormField label="Код товара (система учета)">
            <UInput
              v-model="formData.accounting_code"
              placeholder="Необязательно"
              maxlength="100"
              class="w-full"
            />
          </UFormField>

          <UFormField label="Артикул" required>
            <UInput
              v-model="formData.article"
              required
              placeholder="Введите артикул продукта"
              class="min-w-full"

            />
          </UFormField>

          <UFormField label="Наименование" required>
            <UInput
              v-model="formData.name"
              required
              placeholder="Введите наименование продукта"
              class="min-w-full"

            />
          </UFormField>

          <UFormField label="Описание">
            <UTextarea
              v-model="formData.description"
              placeholder="Введите описание продукта"
              class="min-w-full"
              :rows="4"
            />
          </UFormField>

          <div class="grid grid-cols-2 items-end gap-4">
            <UFormField label="Цена" class="min-w-0" required>
              <UInput
                v-model="formData.price"
                type="number"
                required
                min="0.01"
                step="0.01"
                placeholder="Введите цену"
                class="flex w-full"
              />
            </UFormField>
            <UFormField label="Единица измерения" class="min-w-0">
              <UFieldGroup class="flex w-full items-stretch">
                <UInput :model-value="formData.unit_of_measurement" readonly class="min-w-0 flex-1" />
                <UModal v-model:open="pickerOpen" title="Единицы измерения ОКЕИ" :transition="false"
                  description="Выберите единицу измерения для товара" :ui="{ content: 'max-w-xl' }">
                  <UButton type="button" color="neutral" variant="outline" icon="i-heroicons-ellipsis-horizontal"
                    :ui="{ leadingIcon: 'size-5' }" aria-label="Выбрать единицу измерения по ОКЕИ" />
                  <template #body>
                    <OkeiPicker :selected="formData.unit_of_measurement" @select="selectUnit" />
                  </template>
                </UModal>
              </UFieldGroup>
            </UFormField>
          </div>

          <div v-if="formData.type === 'Товар'" class="grid grid-cols-2 gap-4">
            <UFormField label="Вес нетто, кг" required>
              <UInput
                v-model="formData.net_weight"
                type="number"
                min="0"
                step="0.001"
                required
                placeholder="0,000"
                class="min-w-full"
              />
            </UFormField>
            <UFormField label="Вес брутто, кг" required>
              <UInput
                v-model="formData.gross_weight"
                type="number"
                min="0"
                step="0.001"
                required
                placeholder="0,000"
                class="min-w-full"
              />
            </UFormField>
          </div>

          <div class="space-y-4">
            <div class="flex justify-between items-center">
              <h4 class="font-medium text-lg">Характеристики</h4>
              <UButton
                type="button"
                color="primary"
                variant="soft"
                size="sm"
                icon="i-heroicons-plus"
                @click="addCharacteristic"
              >
                Добавить характеристику
              </UButton>
            </div>

            <div v-for="(char, index) in formData.characteristics" :key="index"
              class="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] items-center gap-3">
              <UInput
                v-model="char.name"
                placeholder="Название характеристики"
                class="w-full min-w-0"
              />
              <UInput
                v-model="char.value"
                placeholder="Значение характеристики"
                class="w-full min-w-0"
              />
              <UButton
                type="button"
                color="error"
                variant="soft"
                icon="i-heroicons-trash"
                class="size-8 justify-center"
                :aria-label="`Удалить характеристику ${index + 1}`"
                @click="removeCharacteristic(index)"
              />
            </div>
          </div>

        </form>
      </div>
    </template>
    <template #footer>
      <div class="flex w-full items-center justify-between gap-3">
        <UButton
          color="primary"
          :form="formId"
          type="submit"
          :loading="saving"
          :disabled="busy"
        >
          {{ product ? 'Сохранить изменения' : 'Добавить продукт' }}
        </UButton>
        <UButton
          color="neutral"
          variant="outline"
          :disabled="busy"
          @click="handleClose"
        >
          Отмена
        </UButton>
      </div>
    </template>
  </UModal>
</template>


<style scoped>
/* We can remove most of these styles as they're now handled by Nuxt UI components */
.product-form-modal {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 8px;
  width: 90%;
  max-width: 600px;
  max-height: 90vh;
  overflow-y: auto;
}
</style>