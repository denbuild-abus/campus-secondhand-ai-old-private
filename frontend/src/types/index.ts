export type ProductStatus = 'ON_SALE' | 'SOLD' | 'OFF_SHELF' | 'DELETED'

export type ConditionLevel = '全新' | '99新' | '95新' | '9成新' | '8成新及以下'

export const CONDITION_LEVELS: ConditionLevel[] = ['全新', '99新', '95新', '9成新', '8成新及以下']

export type CopyStyle = '简洁' | '种草' | '成色详述'

export const COPY_STYLES: CopyStyle[] = ['简洁', '种草', '成色详述']

export type ProductSort = 'latest' | 'price_asc' | 'price_desc' | 'hot'

export type RecommendScene = 'home' | 'detail' | 'search' | 'category'

export type PageContext = 'home' | 'detail' | 'search' | 'category' | 'profile'

export interface User {
  id: number
  username: string
  nickname: string
  avatarUrl?: string | null
  phone?: string | null
  role: string
  createdAt: string
}

export interface Category {
  id: number
  name: string
  sortOrder: number
}

export interface SellerSummary {
  id: number
  username: string
  nickname: string
  avatarUrl?: string | null
}

export interface Product {
  id: number
  sellerId: number
  categoryId: number
  categoryName: string
  title: string
  description: string
  price: number
  conditionLevel: string
  brand?: string | null
  coverImageUrl: string
  imageUrls: string[]
  status: ProductStatus
  viewCount: number
  favoriteCount: number
  messageCount: number
  vectorSynced: boolean
  createdAt: string
  updatedAt: string
  seller?: SellerSummary
  favorited?: boolean
  /** 仅商品详情接口返回：当前登录用户是否为卖家本人 */
  isOwner?: boolean
  /** 编辑页回填时使用；部分详情响应可能不包含这两个字段 */
  aiGeneratedTitle?: string | null
  aiGeneratedDescription?: string | null
}

export interface ProductQuery {
  categoryId?: number
  keyword?: string
  minPrice?: number
  maxPrice?: number
  conditionLevel?: string
  sort?: ProductSort
  page?: number
  size?: number
}

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  size: number
}

export interface ProductPayload {
  title: string
  description: string
  categoryId: number
  price: number
  conditionLevel: string
  brand?: string
  imageUrls: string[]
  aiGeneratedTitle?: string
  aiGeneratedDescription?: string
}

export interface LoginPayload {
  username: string
  password: string
}

export interface RegisterPayload extends LoginPayload {
  nickname: string
}

export interface AuthResult {
  token: string
  user: User
}

export interface UploadResult {
  url: string
  path: string
}

export interface FavoriteResult {
  favorited: boolean
  favoriteCount: number
}

export interface ProductMessage {
  id: number
  productId: number
  senderId: number
  senderNickname: string
  receiverId: number
  receiverNickname: string
  parentId: number | null
  content: string
  isRead: boolean
  createdAt: string
  replyToNickname?: string | null
}

export interface PostMessagePayload {
  content: string
  parentId?: number
}

export interface InboxMessage {
  id: number
  productId: number
  productTitle: string
  productCover: string
  senderId: number
  senderNickname: string
  receiverId: number
  receiverNickname: string
  parentId: number | null
  content: string
  isRead: boolean
  createdAt: string
}

export interface HistoryProduct extends Product {
  viewedAt: string
}

export interface SearchProduct extends Product {
  similarity: number | null
}

export interface TextSearchResult {
  items: SearchProduct[]
  degraded: boolean
  hint?: string
}

export interface TextSearchPayload {
  q: string
  categoryId?: number
  minPrice?: number
  maxPrice?: number
  conditionLevel?: string
  topK?: number
}

export interface ImageSearchPayload {
  file: File
  hint?: string
  categoryId?: number
  minPrice?: number
  maxPrice?: number
  conditionLevel?: string
  topK?: number
}

export interface GenerateCopyPayload {
  imageUrl?: string
  file?: File
  style?: CopyStyle
  hint?: string
  categoryHint?: string
  conditionHint?: string
}

export interface GeneratedCopy {
  title: string
  description: string
  suggestedCategory?: string | null
  suggestedCondition?: string | null
  degraded: boolean
  rawModel?: string | null
}

export interface RecommendationItem {
  product: Product
  score: number
  reason: string
  source: string
}

export interface RecommendationResponse {
  requestId: string
  degraded: boolean
  items: RecommendationItem[]
}

export interface RecommendationsQuery {
  scene: RecommendScene
  productId?: number
  categoryId?: number
  keyword?: string
  sessionId: string
  page?: number
  size?: number
  excludeProductIds?: string
}

export type BehaviorEventType = 'EXPOSE' | 'CLICK' | 'VIEW' | 'SEARCH' | 'FAVORITE' | 'MESSAGE'

export interface BehaviorPayload {
  sourcePage?: PageContext | string
  productId?: number
  searchKeyword?: string
  requestId?: string
  durationMs?: number
  eventTime?: string
}

export type ProfileTab = 'products' | 'favorites' | 'history' | 'inbox'

export interface ProfilePayload {
  nickname?: string
  avatarUrl?: string
  phone?: string
}

export interface PasswordPayload {
  oldPassword: string
  newPassword: string
}

