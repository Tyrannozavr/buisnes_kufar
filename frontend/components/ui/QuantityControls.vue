<script setup lang="ts">
const props = defineProps<{
  quantity: number
  disabled?: boolean
}>()

const emit = defineEmits<{
  'update:quantity': [value: number]
  'remove': []
}>()

const inputValue = ref(String(props.quantity))
const inputRef = ref<HTMLInputElement | null>(null)

watch(() => props.quantity, (value) => {
  inputValue.value = String(value)
})

const commitQuantity = () => {
  const newQuantity = parseInt(inputValue.value, 10) || 0
  if (newQuantity > 0) {
    if (newQuantity !== props.quantity) {
      emit('update:quantity', newQuantity)
    }
    inputValue.value = String(newQuantity)
    return
  }
  inputValue.value = String(props.quantity)
}

const handleQuantityInput = (event: Event) => {
  const target = event.target as HTMLInputElement
  inputValue.value = target.value.replace(/[^\d]/g, '')
}

const handleQuantityBlur = (event: Event) => {
  const target = event.target as HTMLInputElement
  inputValue.value = target.value.replace(/[^\d]/g, '')
  commitQuantity()
}

const handleQuantityKeydown = (event: KeyboardEvent) => {
  if (event.key === 'Enter') {
    event.preventDefault()
    commitQuantity()
    inputRef.value?.blur()
  }
}

const handleDecrease = () => {
  if (props.quantity > 1) {
    emit('update:quantity', props.quantity - 1)
  } else {
    emit('remove')
  }
}

const handleIncrease = () => {
  emit('update:quantity', props.quantity + 1)
}
</script>

<template>
  <div class="quantity-controls">
    <button
      type="button"
      class="quantity-btn"
      aria-label="Уменьшить количество"
      :disabled="disabled"
      @click="handleDecrease"
    >
      <UIcon name="i-lucide-minus" class="quantity-btn-icon" />
    </button>

    <input
      ref="inputRef"
      :value="inputValue"
      type="text"
      inputmode="numeric"
      size="1"
      class="quantity-input"
      aria-label="Количество"
      :disabled="disabled"
      @input="handleQuantityInput"
      @blur="handleQuantityBlur"
      @keydown="handleQuantityKeydown"
      @focus="($event.target as HTMLInputElement).select()"
    >

    <button
      type="button"
      class="quantity-btn"
      aria-label="Увеличить количество"
      :disabled="disabled"
      @click="handleIncrease"
    >
      <UIcon name="i-lucide-plus" class="quantity-btn-icon" />
    </button>
  </div>
</template>

<style scoped>
.quantity-controls {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr) 36px;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-width: 0;
  max-width: 100%;
}

.quantity-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  flex-shrink: 0;
  border: 1px solid #dce3ee;
  border-radius: 8px;
  background: #ffffff;
  color: #334155;
  cursor: pointer;
  transition:
    background-color 150ms ease,
    border-color 150ms ease,
    color 150ms ease;
}

.quantity-btn:hover:not(:disabled) {
  background: #f8fafc;
  border-color: #b8c5d6;
}

.quantity-btn:focus-visible {
  outline: 2px solid #00be83;
  outline-offset: 2px;
}

.quantity-btn:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.quantity-btn-icon {
  width: 16px;
  height: 16px;
  pointer-events: none;
}

.quantity-input {
  width: 100%;
  min-width: 0;
  max-width: 100%;
  height: 36px;
  padding: 0 8px;
  border: 1px solid #dce3ee;
  border-radius: 8px;
  background: #ffffff;
  color: #0f172a;
  font-size: 14px;
  font-weight: 500;
  text-align: center;
  cursor: text;
}

.quantity-input:hover:not(:disabled) {
  border-color: #b8c5d6;
}

.quantity-input:focus {
  outline: none;
  border-color: #00be83;
  box-shadow: 0 0 0 3px rgba(0, 190, 131, 0.10);
}

.quantity-input:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}
</style>
