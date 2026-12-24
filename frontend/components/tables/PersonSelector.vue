<script setup lang="ts">
import type { SelectMenuItem } from '@nuxt/ui';
import { getMyCompanyQuery } from '~/queries/companyOwner';
import type { OfficialsResponse } from '~/types/dealResponse';
import type { Official } from '~/types/dealState';
import { useDocumentContextStore } from '~/stores/documentContext'
import { useDeals } from '~/composables/useDeals'
import { isDealSeller, jwtCompanyId } from '~/permissions'

const OWNER_POSITION = 'owner'
const OWNER_POSITION_LABEL = 'Владелец'

const { isDisabled, isBase } = defineProps<{
	isDisabled: boolean
	isBase?: boolean //если это пропс есть, то предлагаются только люди, у которых isBase = true
}>() 

const route = useRoute()

const emit = defineEmits<{
	(e: 'addPerson', value: Official): void
}>()

const documentContext = useDocumentContextStore()
const { findDeal } = useDeals()
const isSeller = computed(() => isDealSeller(findDeal(Number(route.query.dealId))))
const contextParty = computed(() => {
	const companyId = jwtCompanyId()
	return companyId ? documentContext.partyByCompanyId(companyId) : null
})

const { data: myCompany } = useQuery(() => ({
	...getMyCompanyQuery(),
	enabled: contextParty.value == null,
}))

const isOwnerOfficial = (person: OfficialsResponse) => person.position === OWNER_POSITION

const formatOfficialPosition = (position: string) =>
	position === OWNER_POSITION ? OWNER_POSITION_LABEL : position

const mapOfficialToOption = (person: OfficialsResponse): SelectMenuItem => {
	const position = formatOfficialPosition(person.position)

	return {
		label: `${position} - ${person.full_name}`,
		value: {
			id: person.id,
			companyId: person.company_id,
			name: person.full_name,
			position,
			isBase: person.is_base,
			baseDocument: person.base_document ?? '',
			baseDocumentName: person.base_document_name ?? '',
		} satisfies Official,
	}
}

const personsOptions = computed<SelectMenuItem[]>(() => {
	const officials = (contextParty.value?.officials ?? myCompany.value?.officials ?? []) as OfficialsResponse[]
	const filteredOfficials = isBase
		? officials.filter((person) => person.is_base || isOwnerOfficial(person))
		: officials

	return filteredOfficials.map(mapOfficialToOption)
})
</script>

<template>
	<USelect 
	v-if="isSeller"
	:disabled="isDisabled" 
	:items="personsOptions" 
	class="w-full" 
	default-value="Выберите сотрудника для подписи" 
	variant="soft" 
	icon="i-heroicons-user-plus"
	@update:modelValue="emit('addPerson', $event)"
/>
</template>