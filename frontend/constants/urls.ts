import type { DocumentTypeResponse } from "~/types/documents";

// API URLs
export const API_URLS = {
	//Purchases
	CREATE_DEAL: "/api/v1/purchases/deals",
	GET_BUYER_DEALS: "/api/v1/purchases/buyer/deals",
	GET_SELLER_DEALS: "/api/v1/purchases/seller/deals",
	GET_DEAL_BY_ID: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}`, //работает с последней версией сделки
	/** Общие реквизиты бланков заказа: один раз на открытие редактора */
	GET_DOCUMENT_CONTEXT: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}/document-context`,
	GET_DEALS_BY_IDS: "/api/v1/purchases/deals/by-ids",
	PUT_DEAL_BY_ID: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}`, //работает с последней версией сделки
	CREATE_BILL: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}/bill`,
	CREATE_TRANSPORT_CONTRACT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/transport-contract`,
	/** §1.2 реестр документов перевозки */
	GET_TRANSPORT_DOCUMENTS: "/api/v1/purchases/transport-documents",
	CREATE_TRANSPORT_DOCUMENT: "/api/v1/purchases/transport-documents",
	GET_TRANSPORT_DOCUMENT: (document_id: number) =>
		`/api/v1/purchases/transport-documents/${document_id}`,
	/** DOC/PDF бланка перевозки из payload_json (python-docx + Gotenberg) */
	DOWNLOAD_TRANSPORT_DOCUMENT_DOCX: (document_id: number) =>
		`/api/v1/purchases/transport-documents/${document_id}/document.docx`,
	DOWNLOAD_TRANSPORT_DOCUMENT_PDF: (document_id: number) =>
		`/api/v1/purchases/transport-documents/${document_id}/document.pdf`,
	BIND_TRANSPORT_DOCUMENT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/transport-documents/bind`,
	GET_DEAL_TRANSPORT_DOCUMENTS: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/transport-documents`,
	/** §5.1 — адреса ЛК стороны сделки (места приёма покупателя и т.п.) */
	GET_DEAL_FILL_ADDRESSES: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/fill-addresses`,
	CREATE_CLOSING_DOCUMENT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/closing-document`,
	GET_MY_CARRIERS: "/api/v1/company/me/carriers",

	/** GET — договоры (ЛК «Договоры»); query counterparty_company_id опционален */
	GET_COMPANY_CONTRACTS: "/api/v1/purchases/company-contracts",
	GET_COMPANY_CONTRACT_NEXT_NUMBER: "/api/v1/purchases/company-contracts/next-number",
	CREATE_COMPANY_CONTRACT: "/api/v1/purchases/company-contracts",
	UPDATE_COMPANY_CONTRACT: (contract_id: number) =>
		`/api/v1/purchases/company-contracts/${contract_id}`,
	DELETE_COMPANY_CONTRACT: (contract_id: number) =>
		`/api/v1/purchases/company-contracts/${contract_id}`,

	CREATE_CONTRACT: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}/contract`,

	/** Legacy: POST — присвоить номер и дату договора поставки на сделке */
	ASSIGN_DEAL_SUPPLY_CONTRACT_NUMBER: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/supply-contract`,

	/** GET — проверить наличие договора поставки между компаниями */
	GET_SUPPLY_CONTRACT_EXISTS: "/api/v1/purchases/supply-contracts/exists",

	/** POST — создать сущность договора поставки */
	CREATE_SUPPLY_CONTRACT_ENTITY: "/api/v1/purchases/supply-contracts",

	/** GET — получить сущность договора поставки по id */
	GET_SUPPLY_CONTRACT_ENTITY: (contract_id: number) =>
		`/api/v1/purchases/supply-contracts/${contract_id}`,

	/** PATCH — обновить сущность договора поставки по id */
	UPDATE_SUPPLY_CONTRACT_ENTITY: (contract_id: number) =>
		`/api/v1/purchases/supply-contracts/${contract_id}`,

	/** POST — создать спецификацию у договора поставки */
	CREATE_SUPPLY_CONTRACT_SPECIFICATION: (contract_id: number) =>
		`/api/v1/purchases/supply-contracts/${contract_id}/specifications`,

	/** GET — получить спецификацию по id */
	GET_SUPPLY_CONTRACT_SPECIFICATION: (spec_id: number) =>
		`/api/v1/purchases/supply-specifications/${spec_id}`,

	/** PATCH — обновить спецификацию по id */
	UPDATE_SUPPLY_CONTRACT_SPECIFICATION: (spec_id: number) =>
		`/api/v1/purchases/supply-specifications/${spec_id}`,

	/** POST — привязать сделку к сущности договора поставки */
	BIND_DEAL_SUPPLY_CONTRACT_ENTITY: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/supply-contract-entity/bind`,

	/** POST — привязать сделку к спецификации */
	BIND_DEAL_SUPPLY_SPECIFICATION: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/supply-specification/bind`,

	/** GET — список шаблонов договора поставки */
	GET_SUPPLY_CONTRACT_TEMPLATES: "/api/v1/purchases/supply-contract-templates",

	/** GET — шаблон по умолчанию */
	GET_SUPPLY_CONTRACT_TEMPLATE_DEFAULT: "/api/v1/purchases/supply-contract-templates/default",

	/** GET/PATCH/DELETE — шаблон по id */
	SUPPLY_CONTRACT_TEMPLATE: (template_id: number) =>
		`/api/v1/purchases/supply-contract-templates/${template_id}`,

	/** GET — список шаблонов условий договора (счёт-договор / оферта) */
	GET_CONTRACT_CONDITION_TEMPLATES: "/api/v1/purchases/contract-condition-templates",

	/** GET — шаблон условий по умолчанию */
	GET_CONTRACT_CONDITION_TEMPLATE_DEFAULT: "/api/v1/purchases/contract-condition-templates/default",

	/** GET/PATCH/DELETE — шаблон условий по id */
	CONTRACT_CONDITION_TEMPLATE: (template_id: number) =>
		`/api/v1/purchases/contract-condition-templates/${template_id}`,

	CREATE_ORDER_FROM_CHECKOUT: "/api/v1/purchases/checkout",
	GET_UNITS_MEASUREMENT: "/api/v1/purchases/units",
	DELETE_DEAL_BY_ID: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}`, //удаляет все версии сделки
	
	//versions
	CREATE_NEW_DEAL_VERSION: (deal_id: number) =>`/api/v1/purchases/deals/${deal_id}/versions`,
	DELETE_LAST_DEAL_VERSION: (deal_id: number) =>`/api/v1/purchases/deals/${deal_id}/versions/last`,
	GET_DEAL_CHANGE_REVIEW: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}/change-review`,
	ACCEPT_DEAL_CHANGES: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}/changes/accept`,
	REJECT_DEAL_CHANGES: (deal_id: number) => `/api/v1/purchases/deals/${deal_id}/changes/reject`,

	// Documents
	GET_DOCUMENTS_BY_DEAL_ID: (deal_id: number) =>`/api/v1/purchases/deals/${deal_id}/documents`,
	UPLOAD_DOCUMENT_BY_DEAL_ID: (deal_id: number) =>`/api/v1/purchases/deals/${deal_id}/documents`,
	DOWNLOAD_DOCUMENT: (deal_id: number, document_id: number) =>`/api/v1/purchases/deals/${deal_id}/documents/${document_id}/download`,
	DELETE_DOCUMENT: (deal_id: number, document_id: number) =>`/api/v1/purchases/deals/${deal_id}/documents/${document_id}`,

	/** Сгенерированные на бэкенде шаблоны docxtpl (см. docs/DOCX_TEMPLATES_BACKEND.md) */
	DOWNLOAD_DEAL_DOCX_ORDER: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/order.docx`,
	DOWNLOAD_DEAL_DOCX_BILL: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/bill.docx`,
	DOWNLOAD_DEAL_DOCX_BILL_CONTRACT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/bill-contract.docx`,
	DOWNLOAD_DEAL_DOCX_BILL_OFFER: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/bill-offer.docx`,
	DOWNLOAD_DEAL_DOCX_SUPPLY_CONTRACT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/supply-contract.docx`,

	/** Те же сделки, конвертация Gotenberg (LibreOffice), см. docs/DOCX_TEMPLATES_BACKEND.md §9 */
	DOWNLOAD_DEAL_PDF_ORDER: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/order.pdf`,
	DOWNLOAD_DEAL_PDF_BILL: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/bill.pdf`,
	DOWNLOAD_DEAL_PDF_BILL_CONTRACT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/bill-contract.pdf`,
	DOWNLOAD_DEAL_PDF_BILL_OFFER: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/bill-offer.pdf`,
	DOWNLOAD_DEAL_PDF_SUPPLY_CONTRACT: (deal_id: number) =>
		`/api/v1/purchases/deals/${deal_id}/documents/supply-contract.pdf`,

	// Companies
	COMPANIES: "/v1/companies/",
	COMPANIES_LATEST: "/v1/companies/latest",

	// Announcements
	ANNOUNCEMENTS: "/v1/announcements",
	ANNOUNCEMENTS_LATEST: "/v1/announcements",
	ANNOUNCEMENTS_CATEGORIES: "/v1/announcements/categories/list",

	// Products
	PRODUCTS: "/api/products",

	// Services
	SERVICES: "/api/services",

	// Auth
	AUTH_LOGIN: "/api/auth/login",
	AUTH_REGISTER: "/api/auth/register",
	AUTH_LOGOUT: "/api/auth/logout",

	// Profile
	PROFILE: "/api/profile",

	// Categories
	CATEGORIES: "/api/categories",

	// Locations
	LOCATIONS_COUNTRIES: "/api/locations/countries",
	LOCATIONS_REGIONS: "/api/locations/regions",
	LOCATIONS_CITIES: "/api/locations/cities",

	// Chats
	CHATS: "/api/chats",

	// News
	NEWS: "/api/news",

	// Reviews
	REVIEWS: "/api/reviews"
} as const

export const AUTH_URLS = {
  // Регистрация
  REGISTER_STEP1: '/v1/auth/register/step1',
  REGISTER_STEP2: '/v1/auth/register/step2',
  VERIFY_TOKEN: '/v1/auth/verify-token',
  VERIFY_REGISTRATION_TOKEN: '/v1/auth/registration/verify-token',
  
  // Авторизация
  LOGIN: '/v1/auth/login',
  
  // Смена пароля
  CHANGE_PASSWORD: '/v1/auth/change-password',
  
  // Смена email
  REQUEST_EMAIL_CHANGE: '/v1/auth/request-email-change',
  CONFIRM_EMAIL_CHANGE: '/v1/auth/confirm-email-change',
  
  // Сброс пароля
  REQUEST_PASSWORD_RESET: '/v1/auth/request-password-reset',
  CONFIRM_PASSWORD_RESET: '/v1/auth/confirm-password-reset',
  
  // Компания
  COMPANY_ME: '/v1/company/me'
} as const 