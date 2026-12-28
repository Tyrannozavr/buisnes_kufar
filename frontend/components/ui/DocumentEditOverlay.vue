<script setup lang="ts">
import { Editor } from '~/constants/keys'
import { useDeals } from '~/composables/useDeals'
import { isDealBuyer } from '~/permissions'
import { QueryKeys } from '~/constants/queryKeys'
import { usePurchasesApi } from '~/api/purchases'
import { useQuery } from '@pinia/colada'
import DocumentFullscreenButton from '~/components/ui/DocumentFullscreenButton.vue'

const props = withDefaults(defineProps<{ enabled?: boolean }>(), { enabled: true })

const route = useRoute()
const isDisabled = useTypedState(Editor.IS_DISABLED)
const activeTab = useTypedState(Editor.ACTIVE_TAB, () => '0' as const)
const documentEditRequest = useTypedState(Editor.DOCUMENT_EDIT_REQUEST, () => ref(0))
const { canExpand } = useDocumentFullscreen()
const { findDeal } = useDeals()

const dealId = computed(() => Number(route.query.dealId) || 0)
const currentDeal = computed(() => findDeal(dealId.value))
const isBuyerRole = computed(() => isDealBuyer(currentDeal.value))

const { data: changeReview } = useQuery({
	key: () => [QueryKeys.DEAL_CHANGE_REVIEW, dealId.value],
	query: () => usePurchasesApi().getDealChangeReview(dealId.value),
	enabled: () => dealId.value > 0,
})

const canShow = computed(() => {
	if (!props.enabled) return false
	if (['4', '6', '7'].includes(String(activeTab.value))) return false
	if (!isBuyerRole.value) return true
	if (changeReview.value?.can_respond) return false
	return activeTab.value === '0'
})

const hint = ref(false)

watch([isDisabled, activeTab], () => {
	hint.value = false
})

const reveal = () => {
	if (!canShow.value || !isDisabled.value) return
	hint.value = true
}

const enter = () => {
	hint.value = false
	documentEditRequest.value++
}
</script>

<template>
	<button
		v-if="canShow && isDisabled && !hint"
		type="button"
		class="absolute inset-0 z-10 cursor-pointer bg-transparent print:hidden"
		data-no-print
		aria-label="Редактировать"
		@click="reveal"
	/>
	<div
		v-if="canShow && isDisabled && hint"
		class="absolute inset-0 z-10 flex items-center justify-center bg-black/50 print:hidden"
		data-no-print
		@click.stop="hint = false"
	>
		<UButton
			label="Редактировать"
			icon="i-lucide-file-pen"
			color="primary"
			size="lg"
			class="shadow-lg"
			@click.stop="enter"
		/>
	</div>
	<div
		v-if="canExpand"
		class="absolute left-2 top-2 z-20 print:hidden"
		data-no-print
	>
		<DocumentFullscreenButton variant="solid" />
	</div>
</template>
