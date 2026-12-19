const rubles = new Intl.NumberFormat('ru-RU', {
  style: 'currency',
  currency: 'RUB',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  trailingZeroDisplay: 'stripIfInteger',
})

export function catalogPrice(price: number): string {
  return `От ${rubles.format(price)}`
}

export const priceDisclaimer = '* - Стоимость товаров может меняться в зависимости от особенностей поставки. Итоговая стоимость установлена в Счете на оплату.'
