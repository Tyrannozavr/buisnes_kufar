<script setup lang="ts">
import type { Product } from '~/types/product'
import OkeiPicker from './OkeiPicker.vue'
import { uploadProductImages, deleteProductImage } from '~/api/me/products'

const props = defineProps({
  product: {
    type: Object as PropType<Product | null>,
    default: null
  },
  modelValue: {
    type: Boolean,
    default: false
  }
});

const emit = defineEmits(['save', 'update:modelValue']);

// Form data with default values
const formData = ref({
  type: 'Товар' as 'Товар' | 'Услуга',
  accounting_code: '',
  article: '',
  name: '',
  description: '',
  price: 0 as number,
  unit_of_measurement: 'шт',
  net_weight: null as number | null,
  gross_weight: null as number | null,
  characteristics: [] as Array<{ name: string; value: string }>,
  images: [] as string[],
  selectedFiles: [] as File[]
});

const loading = ref(false);

const pickerOpen = ref(false)
function selectUnit(symbol: string) {
  formData.value.unit_of_measurement = symbol
  pickerOpen.value = false
}

// Повторное открытие той же карточки не должно возвращать несохранённый черновик.
watch(() => props.modelValue, (open) => {
  if (!open) return
  const newProduct = props.product
  if (newProduct) {
    formData.value = {
      type: newProduct.type,
      accounting_code: newProduct.accounting_code ?? '',
      article: newProduct.article || '',
      name: newProduct.name || '',
      description: newProduct.description || '',
      price: newProduct.price || 0,
      unit_of_measurement: newProduct.unit_of_measurement || 'шт',
      net_weight: newProduct.net_weight ?? null,
      gross_weight: newProduct.gross_weight ?? null,
      characteristics: [...(newProduct.characteristics || [])],
      images: [...(newProduct.images || [])],
      selectedFiles: []
    };
  } else {
    // Reset form for new product
    formData.value = {
      type: 'Товар',
      accounting_code: '',
      article: '',
      name: '',
      description: '',
      price: 0,
      unit_of_measurement: 'шт',
      net_weight: null,
      gross_weight: null,
      characteristics: [],
      images: [],
      selectedFiles: []
    };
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
  const files = target.files;
  if (!files || files.length === 0) return;

  if (props.product?.id) {
    // Для существующих продуктов - загружаем через API
    loading.value = true;
    try {
      const fileArray = Array.from(files) as File[];
      const response = await uploadProductImages(props.product.id, fileArray);
      
      if (response) {
        formData.value.images = response.images;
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
    const fileArray = Array.from(files) as File[];
    formData.value.selectedFiles.push(...fileArray);
    
    // Создаем превью для отображения
    for (const file of fileArray) {
      const reader = new FileReader();
      reader.onload = (e) => {
        formData.value.images.push(e.target?.result as string);
      };
      reader.readAsDataURL(file);
    }
  }
};

// Remove an image
const removeImage = async (index: number) => {
  if (props.product?.id) {
    // Для существующих продуктов - удаляем через API
    loading.value = true;
    try {
      const response = await deleteProductImage(props.product.id, index);
      
      if (response) {
        formData.value.images = response.images;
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
    formData.value.images.splice(index, 1);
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
  if (fileInputRef.value) {
    fileInputRef.value.click();
  }
};

// Update the close handler
const handleClose = () => {
  emit('update:modelValue', false);
};
</script>


<template>
  <UModal :open="modelValue" @update:open="emit('update:modelValue', $event)">
    <template #header>
      <div class="flex justify-between items-center">
        <h3 class="text-xl font-semibold">
          {{ product ? 'Редактировать продукт' : 'Добавить продукт' }}
        </h3>
        <UButton
          color="neutral"
          variant="ghost"
          icon="i-heroicons-x-mark"
          @click="handleClose"
        />
      </div>
    </template>
    <template #body>
      <div class="p-4">
        <form class="space-y-6" @submit.prevent="handleSubmit">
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
              placeholder="Введите артикул продукта"
              class="min-w-full"

            />
          </UFormField>

          <UFormField label="Наименование" required>
            <UInput
              v-model="formData.name"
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
            <UFormField label="Цена" class="min-w-0">
              <UInput
                v-model="formData.price"
                type="number"
                min="0"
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

          <div class="grid grid-cols-2 gap-4">
            <UFormField label="Вес нетто">
              <UInput
                v-model="formData.net_weight"
                type="number"
                min="0"
                step="0.001"
                placeholder="Необязательно"
                class="min-w-full"
              />
            </UFormField>
            <UFormField label="Вес брутто">
              <UInput
                v-model="formData.gross_weight"
                type="number"
                min="0"
                step="0.001"
                placeholder="Необязательно"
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

            <div v-for="(char, index) in formData.characteristics" :key="index" class="grid grid-cols-5 gap-4 items-center">
              <UInput
                v-model="char.name"
                placeholder="Название характеристики"
                class="col-span-2"
              />
              <UInput
                v-model="char.value"
                placeholder="Значение характеристики"
                class="col-span-2"
              />
              <UButton
                type="button"
                color="error"
                variant="soft"
                icon="i-heroicons-trash"
                @click="removeCharacteristic(index)"
              />
            </div>
          </div>

        </form>
      </div>
    </template>
    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <UButton
          color="neutral"
          variant="outline"
          @click="handleClose"
        >
          Отмена
        </UButton>
        
        <UButton
          color="primary"
          @click="handleSubmit"
        >
          {{ product ? 'Сохранить изменения' : 'Добавить продукт' }}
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