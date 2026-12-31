import { http } from './http'
import type {
  AuthResult,
  Category,
  FavoriteResult,
  GeneratedCopy,
  GenerateCopyPayload,
  HistoryProduct,
  ImageSearchPayload,
  InboxMessage,
  LoginPayload,
  PageResult,
  PasswordPayload,
  PostMessagePayload,
  Product,
  ProductMessage,
  ProductPayload,
  ProductQuery,
  ProductStatus,
  ProfilePayload,
  RecommendationResponse,
  RecommendationsQuery,
  RegisterPayload,
  SearchProduct,
  TextSearchPayload,
  TextSearchResult,
  UploadResult,
  User,
} from '@/types'

type ParamValue = string | number | boolean | undefined | null

function compactParams(input: Record<string, ParamValue>): Record<string, string | number | boolean> {
  const result: Record<string, string | number | boolean> = {}
  for (const [key, value] of Object.entries(input)) {
    if (value !== undefined && value !== null && value !== '') {
      result[key] = value
    }
  }
  return result
}

function appendFormValue(form: FormData, key: string, value: ParamValue): void {
  if (value !== undefined && value !== null && value !== '') {
    form.append(key, String(value))
  }
}

// ---------- 认证 ----------
export const authApi = {
  register(payload: RegisterPayload) {
    return http.post<AuthResult>('/auth/register', payload)
  },
  login(payload: LoginPayload) {
    return http.post<AuthResult>('/auth/login', payload)
  },
  me() {
    return http.get<User>('/auth/me')
  },
  updateProfile(payload: ProfilePayload) {
    return http.put<User>('/auth/profile', payload)
  },
  changePassword(payload: PasswordPayload) {
    return http.put<{ updated: boolean }>('/auth/password', payload)
  },
  uploadAvatar(file: File) {
    const form = new FormData()
    form.append('file', file)
    return http.post<{ avatarUrl: string }>('/auth/avatar', form, { timeout: 60000 })
  },
}

// ---------- 分类 ----------
export function getCategories(): Promise<Category[]> {
  return http.get<Category[]>('/categories')
}

// ---------- 文件 ----------
export function uploadFile(file: File): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', file)
  return http.post<UploadResult>('/files/upload', form, { timeout: 60000 })
}

// ---------- 商品 ----------
export function getProducts(query: ProductQuery = {}): Promise<PageResult<Product>> {
  return http.get<PageResult<Product>>('/products', {
    params: compactParams({ ...query }),
  })
}

export function getProduct(id: number): Promise<Product> {
  return http.get<Product>(`/products/${id}`)
}

export function createProduct(payload: ProductPayload): Promise<Product> {
  return http.post<Product>('/products', payload, { timeout: 60000 })
}

export function updateProduct(id: number, payload: ProductPayload): Promise<Product> {
  return http.put<Product>(`/products/${id}`, payload, { timeout: 60000 })
}

export function updateProductStatus(
  id: number,
  status: ProductStatus,
): Promise<{ id: number; status: ProductStatus }> {
  return http.patch<{ id: number; status: ProductStatus }>(`/products/${id}/status`, { status })
}

export function deleteProduct(id: number): Promise<{ id: number; deleted: boolean }> {
  return http.delete<{ id: number; deleted: boolean }>(`/products/${id}`)
}

export function getMyProducts(): Promise<Product[]> {
  return http.get<Product[]>('/users/me/products')
}

export function getMyFavorites(): Promise<Product[]> {
  return http.get<Product[]>('/users/me/favorites')
}

export function getMyHistory(): Promise<HistoryProduct[]> {
  return http.get<HistoryProduct[]>('/users/me/history')
}

// ---------- 收藏 ----------
export function addFavorite(productId: number): Promise<FavoriteResult> {
  return http.post<FavoriteResult>(`/favorites/${productId}`)
}

export function removeFavorite(productId: number): Promise<FavoriteResult> {
  return http.delete<FavoriteResult>(`/favorites/${productId}`)
}

// ---------- 留言 ----------
export function getProductMessages(productId: number): Promise<ProductMessage[]> {
  return http.get<ProductMessage[]>(`/products/${productId}/messages`)
}

export function postProductMessage(
  productId: number,
  payload: PostMessagePayload,
): Promise<ProductMessage> {
  return http.post<ProductMessage>(`/products/${productId}/messages`, payload)
}

export function getInbox(): Promise<InboxMessage[]> {
  return http.get<InboxMessage[]>('/messages/inbox')
}

// ---------- 检索 ----------
export function searchText(payload: TextSearchPayload): Promise<TextSearchResult> {
  const { q, categoryId, minPrice, maxPrice, conditionLevel, topK = 20 } = payload
  return http.get<TextSearchResult>('/search/text', {
    params: compactParams({ q, categoryId, minPrice, maxPrice, conditionLevel, topK }),
    timeout: 45000,
  })
}

export function searchImage(payload: ImageSearchPayload): Promise<TextSearchResult> {
  const form = new FormData()
  form.append('file', payload.file)
  appendFormValue(form, 'categoryId', payload.categoryId)
  appendFormValue(form, 'minPrice', payload.minPrice)
  appendFormValue(form, 'maxPrice', payload.maxPrice)
  appendFormValue(form, 'conditionLevel', payload.conditionLevel)
  appendFormValue(form, 'topK', payload.topK ?? 20)
  appendFormValue(form, 'hint', payload.hint)
  return http.post<TextSearchResult>('/search/image', form, { timeout: 60000 })
}

// ---------- AI 文案 ----------
export function generateCopy(payload: GenerateCopyPayload): Promise<GeneratedCopy> {
  const form = new FormData()
  if (payload.file) {
    form.append('file', payload.file)
  }
  appendFormValue(form, 'imageUrl', payload.imageUrl)
  appendFormValue(form, 'style', payload.style)
  appendFormValue(form, 'hint', payload.hint)
  appendFormValue(form, 'categoryHint', payload.categoryHint)
  appendFormValue(form, 'conditionHint', payload.conditionHint)
  return http.post<GeneratedCopy>('/ai/generate-copy', form, { timeout: 90000 })
}

// ---------- 智能推荐 ----------
export function getRecommendations(query: RecommendationsQuery): Promise<RecommendationResponse> {
  const { scene, productId, categoryId, keyword, sessionId, page = 1, size = 8, excludeProductIds } = query
  return http.get<RecommendationResponse>('/recommendations', {
    params: compactParams({
      scene,
      productId,
      categoryId,
      keyword,
      sessionId,
      page,
      size,
      excludeProductIds,
    }),
  })
}

export type { SearchProduct }

