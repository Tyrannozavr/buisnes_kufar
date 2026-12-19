import type { Product } from '../types/product'

export function productDraft(product?: Product | null) {
  return {
    type: product?.type ?? 'Товар',
    accounting_code: product?.accounting_code ?? '',
    article: product?.article ?? '',
    name: product?.name ?? '',
    description: product?.description ?? '',
    price: product?.price ?? 0,
    unit_of_measurement: product?.unit_of_measurement || 'шт',
    net_weight: product?.net_weight ?? null,
    gross_weight: product?.gross_weight ?? null,
    characteristics: (product?.characteristics ?? []).map(item => ({ ...item })),
    images: [...(product?.images ?? [])],
    selectedFiles: [] as File[],
  }
}
