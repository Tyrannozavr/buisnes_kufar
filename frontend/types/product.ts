export interface Product {
  accounting_code?: string | null;
  id: number;
  company_id: number;
  name: string;
  description?: string;
  article: string;
  type: "Товар" | "Услуга";
  price: number;
  images: string[];
  characteristics: Array<{
    name: string;
    value: string;
  }>;
  is_hidden: boolean;
  is_deleted: boolean;
  slug: string;
  unit_of_measurement?: string;
  net_weight?: number | null;
  gross_weight?: number | null;
  created_at: string;
  updated_at: string;
}

export interface ProductResponse {
  accounting_code?: string | null;
  id: number;
  company_id: number;
  name: string;
  description?: string;
  article: string;
  type: "Товар" | "Услуга";
  price: number;
  images: string[];
  characteristics: Array<{
    name: string;
    value: string;
  }>;
  is_hidden: boolean;
  is_deleted: boolean;
  slug: string;
  unit_of_measurement?: string;
  net_weight?: number | null;
  gross_weight?: number | null;
  created_at: string;
  updated_at: string;
}

export interface ProductListResponse {
  products: ProductResponse[];
  total: number;
  page: number;
  per_page: number;
}

export interface ProductItemPublic {
  name: string;
  logo_url: string | null;
  slug: string;
  description: string;
  article: string;
  type: string;
  price: number;
  unit_of_measurement: string;
  company_id: number;
  company_name: string;
  company_slug?: string;
}

export interface ProductPaginatedPublicResponse {
  products: ProductItemPublic[];
  total: number;
  page: number;
  per_page: number;
}

// Новый тип для каталога
export interface ProductListPublicResponse {
  products: ProductItemPublic[];
  total: number;
  page: number;
  per_page: number;
}

//интерфесы для страницы подтверждения
export type CheckoutOrderType = 'Товары' | 'Услуги'

export interface ProductInCheckout {
  slug: string;
  productName: string;
  article: string;
  productType: 'Товар' | 'Услуга';
  quantity: number;
  units: string;
  price: number;
  amount: number;
  description: string;
  logoUrl: string;
}

export interface CheckoutOrderGroup {
  key: string;
  companyId: number;
  companyName: string;
  companySlug?: string;
  orderType: CheckoutOrderType;
  items: ProductInCheckout[];
}

export interface CompaniesAndProducts {
  companyId: number;
  companyName: string;
  goods: ProductInCheckout[];
}

export interface Buyer {
  companyId: number;
  companyName: string;
  companySlug: string;
}
