<script setup lang="ts">
import { computed, h, onMounted, onUnmounted, ref, watch } from 'vue'
import { amount, currencies, dialogLabels, editText, initials, paginate, updDate, type UpdDoc, type UpdItem } from '../../utils/updForm'

const props = defineProps<{ doc: UpdDoc, editable: boolean }>()
const emit = defineEmits<{ change: [doc: UpdDoc] }>()
const root = ref<HTMLElement>()
const pages = ref<number[][]>([[]])
const title = 'Универсальный передаточный документ'
const formattedDate = computed(() => updDate(props.doc.date))
const number = computed(() => props.doc.number.padStart(6, '0'))
const currency = computed(() => currencies.find(c => c.value === props.doc.currency)?.text ?? props.doc.currency)

// Редактируем только текст отдельных полей. В DOM и API никогда не передаём HTML.
function Field({ path, text = '' }: { path?: string, text?: string | number }) {
	const original = String(text)
	const key = path ?? original
	const value = props.doc.overrides[key] ?? original
	return h('span', {
		class: 'upd-text',
		contenteditable: props.editable ? 'plaintext-only' : 'false',
		spellcheck: false,
		'aria-label': original || key,
		onKeydown(event: KeyboardEvent) {
			const element = event.currentTarget as HTMLElement
			if (event.key === 'Escape') element.textContent = value
			if (event.key === 'Escape' || (event.key === 'Enter' && !event.shiftKey)) {
				event.preventDefault()
				element.blur()
			}
		},
		onBlur(event: FocusEvent) {
			const element = event.currentTarget as HTMLElement
			const next = element.innerText.trim()
			element.textContent = value
			if (!props.editable || value === next || (key === 'status' && !/^[12]$/.test(next))) return
			emit('change', editText(props.doc, key, original, next))
		},
	}, value)
}

const columns = [
	['А', 'Код товара/работ, услуг', 'article', 6],
	['1', '№ п/п', 'index', 3],
	['1а', 'Наименование товара (описание выполненных работ, оказанных услуг), имущественного права', 'name', 12],
	['1б', 'Код вида товара', 'kind', 3],
	['2', 'код', 'unit_code', 3],
	['2а', 'условное обозначение (национальное)', 'unit', 4],
	['3', 'Количество (объем)', 'quantity', 6],
	['4', 'Цена (тариф) за единицу измерения', 'price', 6],
	['5', 'Стоимость товаров (работ, услуг), имущественных прав без налога - всего', 'subtotal', 7],
	['6', 'В том числе сумма акциза', 'excise', 5],
	['7', 'Налоговая ставка', 'vat_rate', 4],
	['8', 'Сумма налога, предъявляемая покупателю', 'vat', 6],
	['9', 'Стоимость товаров (работ, услуг), имущественных прав с налогом - всего', 'total', 7],
	['10', 'цифровой код', 'country_code', 3],
	['10а', 'краткое наименование', 'country', 4],
	['11', 'Регистрационный номер декларации на товары или регистрационный номер партии товара, подлежащего прослеживаемости', 'declaration', 7],
	['12', 'код', 'tracking_code', 3],
	['12а', 'условное обозначение', 'tracking_unit', 4],
	['13', 'Количество товара, подлежащего прослеживаемости, в количественной единице измерения товара, используемой в целях осуществления прослеживаемости', 'tracking_quantity', 6],
	['14', 'Стоимость товара, подлежащего прослеживаемости, без налога на добавленную стоимость, в рублях', 'tracking_cost', 5],
] as const
const groups: Record<string, string> = {
	2: 'Единица измерения',
	10: 'Страна происхождения товара',
	12: 'Количественная единица измерения товара, используемая в целях осуществления прослеживаемости',
}
const widths = columns.reduce((sum, col) => sum + col[3], 0)
function cell(item: UpdItem, key: string, index: number) {
	if (key === 'index') return index + 1
	if (key === 'kind') return props.doc.overrides['--'] ?? '--'
	if (key === 'vat_rate') return `${String(item.vat_rate).replace('.', ',')}%`
	const value = item[key as keyof UpdItem]
	return typeof value === 'number' ? amount(value, key === 'quantity') : value ?? ''
}

const header = computed(() => {
	const { seller, buyer, shipper, consignee } = props.doc
	return [
		[
			['Продавец:', 'seller.name', seller.name, '(2)'],
			['Адрес:', 'seller.address', seller.address, '(2а)'],
			['ИНН/КПП продавца:', 'seller.inn_kpp', seller.inn_kpp, '(2б)'],
			['Грузоотправитель и его адрес:', 'shipper', shipper, '(3)'],
			['Грузополучатель и его адрес:', 'consignee', consignee, '(4)'],
			['К платежно-расчетному документу №', 'payment', '', '(5)'],
			['Документ об отгрузке', 'shipment', '', '(5а)'],
		],
		[
			['Покупатель:', 'buyer.name', buyer.name, '(6)'],
			['Адрес:', 'buyer.address', buyer.address, '(6а)'],
			['ИНН/КПП покупателя:', 'buyer.inn_kpp', buyer.inn_kpp, '(6б)'],
			['Валюта: наименование, код', 'currency', currency.value, '(7)'],
			['Идентификатор государственного контракта, договора (соглашения) (при наличии):', 'government', '', '(8)'],
		],
	] as const
})

function measure() {
	const el = root.value
	if (!el?.offsetWidth) return
	const height = (selector: string) => el.querySelector<HTMLElement>(selector)?.getBoundingClientRect().height ?? 0
	const available = height('.page-height') - height('thead') - 2
	const rows = Array.from(el.querySelectorAll('tr.item'), row => row.getBoundingClientRect().height)
	pages.value = paginate(rows, available - height('header'), available - height('.continuation'), height('footer') + height('tfoot'))
}
let observer: ResizeObserver
watch(() => props.doc.items, items => { pages.value = [items.map((_, i) => i)] }, { immediate: true })
watch(() => props.doc, measure, { flush: 'post' })
onMounted(() => {
	observer = new ResizeObserver(measure)
	observer.observe(root.value!)
	document.fonts.ready.then(measure)
})
onUnmounted(() => observer.disconnect())
</script>

<template>
	<div ref="root" class="upd-paper">
		<div class="page-height" />
		<article v-for="(rows, page) in pages" :key="page">
			<div v-if="page" class="continuation">
				<Field :text="title" /> № <Field path="number" :text="number" /> <Field text="от" /> <Field path="date" :text="formattedDate" /> · Лист {{ page + 1 }}
			</div>
			<header v-else>
				<aside>
					<b><Field :text="title" /></b>
					<div class="status"><Field text="Статус:" /> <strong><Field path="status" :text="doc.status" /></strong></div>
					<Field text="1 – счет-фактура и передаточный документ (акт)" /><br>
					<Field text="2 – передаточный документ (акт)" />
				</aside>
				<div>
					<div class="columns">
						<b>
							<Field text="Счет-фактура №" /> <Field path="number" :text="number" /> <Field text="от" /> <Field path="date" :text="formattedDate" /> <Field text="(1)" /><br>
							<Field text="Исправление №" /> <Field text="--" /> <Field text="от" /> <Field text="--" /> <Field text="(1а)" />
						</b>
						<small>
							<Field text="Приложение № 1 к постановлению Правительства Российской Федерации от 26 декабря 2011 г. № 1137" /><br>
							<Field text="(в редакции постановления Правительства Российской Федерации от 23 января 2026 г. № 26)" />
						</small>
					</div>
					<div class="columns">
						<div v-for="(block, i) in header" :key="i">
							<div v-for="[label, path, value, mark] in block" :key="path" class="line">
								<Field :text="label" />
								<u v-if="path === 'payment'"><Field text="--" /> <Field text="от" /> <Field text="--" /></u>
								<u v-else-if="path === 'shipment'"><Field :text="title" />, № <Field path="number" :text="number" /> <Field text="от" /> <Field path="date" :text="formattedDate" /></u>
								<u v-else><Field :path="path" :text="value" /></u>
								<Field :text="mark" />
							</div>
						</div>
					</div>
					<div class="mt-1">
						<Field text="К счету-фактуре (счетам-фактурам), выставленному (выставленным) при получении оплаты, частичной оплаты или иных платежей в счет предстоящих поставок товаров (выполнения работ, оказания услуг), передачи имущественных прав №" />
						<Field text="--" /> <Field text="от" /> <Field text="--" />, <Field text="исправление №" /> <Field text="--" /> <Field text="от" /> <Field text="--" /> <Field text="(5б)" />
					</div>
				</div>
			</header>
			<table v-if="rows.length || page === pages.length - 1">
				<colgroup><col v-for="col in columns" :key="col[0]" :style="{ width: `${100 * col[3] / widths}%` }"></colgroup>
				<thead>
					<tr>
						<template v-for="[code, label] in columns" :key="code">
							<th v-if="groups[code]" colspan="2"><Field :text="groups[code]" /></th>
							<th v-else-if="!groups[code.slice(0, -1)] || !code.endsWith('а')" rowspan="2"><Field :text="label" /></th>
						</template>
					</tr>
					<tr>
						<template v-for="[code, label] in columns" :key="code">
							<th v-if="groups[code] || (code.endsWith('а') && groups[code.slice(0, -1)])"><Field :text="label" /></th>
						</template>
					</tr>
					<tr><th v-for="[code] in columns" :key="code"><Field :text="code" /></th></tr>
				</thead>
				<tbody>
					<tr v-for="i in rows" :key="i" class="item">
						<td v-for="[code, , key] in columns" :key="code">
							<Field :path="`items.${i}.${key}`" :text="cell(doc.items[i], key, i)" />
						</td>
					</tr>
				</tbody>
				<tfoot v-if="page === pages.length - 1">
					<tr>
						<td /><td colspan="7"><Field text="Всего к оплате (9)" /></td>
						<td><Field path="subtotal" :text="amount(doc.subtotal)" /></td>
						<td colspan="2"><Field text="Х" /></td>
						<td><Field path="vat" :text="amount(doc.vat)" /></td>
						<td><Field path="total" :text="amount(doc.total)" /></td>
						<td colspan="7" />
					</tr>
				</tfoot>
			</table>
			<footer v-if="page === pages.length - 1">
				<div class="signatures">
					<aside><Field text="Документ составлен на" /> {{ pages.length }} {{ pages.length === 1 ? 'листе' : 'листах' }}</aside>
					<div class="columns">
						<div v-for="role in ['director', 'accountant'] as const" :key="role" class="line">
							<Field :text="role === 'director' ? 'Руководитель организации или иное уполномоченное лицо' : 'Главный бухгалтер или иное уполномоченное лицо'" />
							<div><u><Field :path="`${role}_signature`" /></u><small><Field text="(подпись)" /></small></div>
							<div><u><Field :path="doc.is_ip ? `empty_${role}` : role" :text="doc.is_ip ? '' : initials(doc[role]) || (doc.overrides.director ?? initials(doc.director))" /></u><small><Field text="(ф.и.о.)" /></small></div>
						</div>
						<div class="line">
							<Field text="Индивидуальный предприниматель или иное уполномоченное лицо" />
							<div><u><Field path="ip_signature" /></u><small><Field text="(подпись)" /></small></div>
							<div><u><Field :path="doc.is_ip ? 'director' : 'empty_ip'" :text="doc.is_ip ? initials(doc.director) : ''" /></u><small><Field text="(ф.и.о.)" /></small></div>
						</div>
						<div><u><Field path="ogrnip" :text="doc.is_ip ? doc.ogrnip : ''" /></u><small><Field text="Основной государственный регистрационный номер индивидуального предпринимателя и дата присвоения такого номера" /></small></div>
					</div>
				</div>
				<div class="line"><Field text="Основание передачи (сдачи)/получения (приемки)" /><u><Field path="contract" :text="doc.contract" /></u><Field text="[10]" /></div>
				<small><Field text="(договор; доверенность и др.)" /></small>
				<div class="line"><Field text="Данные о транспортировке и грузе" /><u><Field path="transport" :text="doc.transport" /></u><Field text="[11]" /></div>
				<small><Field text="(транспортная накладная, поручение экспедитору, экспедиторская / складская расписка и др. / масса нетто/ брутто груза, если не приведены ссылки на транспортные документы, содержащие эти сведения)" /></small>
				<div class="columns">
					<section v-for="(side, n) in ['seller', 'buyer'] as const" :key="side">
						<template v-for="(key, k) in ['transferred_by', 'responsible'] as const" :key="key">
							<Field :text="k ? dialogLabels.responsible : n ? 'Товар (груз) получил/услуги, результаты работ, права принял' : dialogLabels.transferred_by" />
							<div class="line">
								<div v-for="(label, j) in ['(должность)', '(подпись)', '(ф.и.о.)']" :key="label">
									<u><Field :path="!n && j === 2 ? key : `${side}.${key}.${j}`" :text="!n && j === 2 ? doc[key] : ''" /></u>
									<small><Field :text="label" /></small>
								</div>
								<Field :text="`[${12 + n * 5 + k * 3}]`" />
							</div>
							<template v-if="!k">
								<div class="line">
									<Field :text="n ? 'Дата получения (приемки)' : 'Дата отгрузки, передачи (сдачи)'" />
									<u><Field :path="n ? 'received_date' : 'date'" :text="n ? '' : formattedDate" /></u><Field :text="n ? '[18]' : '[13]'" />
								</div>
								<Field :text="n ? 'Иные сведения о получении, приемке' : 'Иные сведения об отгрузке, передаче'" />
								<div class="line"><u><Field :path="`${side}.notes`" /></u><Field :text="n ? '[19]' : '[14]'" /></div>
								<small><Field :text="n ? '(информация о наличии/отсутствии претензии; ссылки на неотъемлемые приложения и другие документы и т.п.)' : '(ссылки на неотъемлемые приложения, сопутствующие документы, иные документы и т.п.)'" /></small>
							</template>
						</template>
						<Field :text="`Наименование экономического субъекта – составителя документа${n ? '' : ' (в т.ч. комиссионера/агента)'}`" />
						<div class="line">
							<u><Field :path="`${side}.name`" :text="doc[side].name" />, <Field text="ИНН/КПП" /> <Field :path="`${side}.inn_kpp`" :text="doc[side].inn_kpp" /></u>
							<Field :text="n ? '[21]' : '[16]'" />
						</div>
						<small><Field text="(может не заполняться при проставлении печати в М.П., может быть указан ИНН / КПП)" /></small>
						<Field text="М.П." />
					</section>
				</div>
			</footer>
		</article>
	</div>
</template>

<style scoped>
.upd-paper { width: 297mm; color: black; font: 7.5pt/1.12 "Times New Roman", "Liberation Serif", serif; overflow-wrap: anywhere; }
.page-height { height: 185mm; position: absolute; visibility: hidden; }
article { min-height: 210mm; padding: 15mm 15mm 10mm; background: white; box-shadow: 0 1px 5px #0002; }
article + article { margin-top: 12px; }
.columns, header, .signatures { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 4px 12px; }
header, .signatures { grid-template-columns: 26mm minmax(0, 1fr); padding-bottom: 4px; }
aside { border-right: 1px solid; padding-right: 5px; }
.status { margin: 10px 0; }
strong { display: inline-block; padding: 4px 7px; border: 1px solid; }
b, .continuation { font-size: 9pt; }
.continuation { height: 7mm; text-align: right; }
.line { display: flex; align-items: end; gap: 4px; margin-top: 2px; }
.line > :deep(.upd-text:first-child) { max-width: 52%; }
.line > div, u { flex: 1; min-width: 0; }
u { display: block; border-bottom: 1px solid; min-height: 1.15em; text-decoration: none; font-weight: bold; }
small { display: block; text-align: center; font-size: 6pt; }
table { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 7pt; }
th, td { padding: 2px 1px; border: 1px solid; text-align: center; }
th { font-size: 6.4pt; font-weight: normal; hyphens: auto; }
tbody td:is(:first-child, :nth-child(3)), tfoot td:nth-child(2) { text-align: left; }
tbody td:nth-child(n+7):nth-child(-n+13) { text-align: right; }
tfoot { font-weight: bold; }
footer { padding-top: 4px; }
.signatures { border-bottom: 1px solid; }
section { padding-top: 5px; }
section + section { border-left: 1px solid; padding-left: 8px; }
:deep(.upd-text) { white-space: pre-wrap; }
:deep(.upd-text:empty) { display: inline-block; width: 100%; min-height: 1em; vertical-align: bottom; }
:deep([contenteditable="plaintext-only"]:is(:hover, :focus)) { background: #e0f2fe; outline: 1px solid #0284c7; }
</style>
