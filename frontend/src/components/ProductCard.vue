<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ChatDotRound, MagicStick, Star, View } from '@element-plus/icons-vue'
import type { Product } from '@/types'
import { formatPrice, formatRelativeTime, getInitial, statusMeta } from '@/utils/format'
import { track } from '@/utils/tracker'

const props = withDefaults(
  defineProps<{
    product: Product
    reason?: string
    source?: string
    similarity?: number | null
    requestId?: string
    sourcePage?: string
    showStatus?: boolean
  }>(),
  { reason: '', source: '', similarity: null, requestId: '', sourcePage: 'home', showStatus: false },
)

const router = useRouter()

const status = computed(() => statusMeta(props.product.status))
const sellerName = computed(() => props.product.seller?.nickname || '同学')
const similarityText = computed(() => {
  if (props.similarity === null || props.similarity === undefined) return ''
  const value = Number(props.similarity)
  if (!Number.isFinite(value)) return ''
  return `${Math.round(Math.min(1, Math.max(0, value)) * 100)}%`
})

function openDetail() {
  track('CLICK', {
    sourcePage: props.sourcePage,
    productId: props.product.id,
    requestId: props.requestId || undefined,
  })
  void router.push(`/products/${props.product.id}`)
}
</script>

<template>
  <article class="product-card" :class="{ 'is-off': product.status !== 'ON_SALE' }" @click="openDetail">
    <div class="product-card__cover">
      <img
        :src="product.coverImageUrl"
        :alt="product.title"
        loading="lazy"
        draggable="false"
        @error="(e: Event) => ((e.target as HTMLImageElement).style.opacity = '0')"
      />
      <span class="product-card__cond">{{ product.conditionLevel }}</span>
      <span v-if="similarityText" class="product-card__sim">
        <el-icon><MagicStick /></el-icon>
        匹配度 {{ similarityText }}
      </span>
      <span v-if="showStatus || product.status !== 'ON_SALE'" class="product-card__status" :class="`is-${status.type}`">
        {{ status.label }}
      </span>
    </div>

    <div class="product-card__body">
      <h3 class="product-card__title line-clamp-2" :title="product.title">{{ product.title }}</h3>

      <div class="product-card__price-row">
        <span class="price product-card__price">{{ formatPrice(product.price) }}</span>
        <span v-if="product.brand" class="product-card__brand">{{ product.brand }}</span>
      </div>

      <div v-if="reason" class="product-card__reason">
        <span class="chip chip--brand">
          <el-icon><MagicStick /></el-icon>
          {{ reason }}
        </span>
      </div>

      <div class="product-card__seller">
        <el-avatar :size="22" :src="product.seller?.avatarUrl || undefined" class="product-card__avatar">
          {{ getInitial(sellerName) }}
        </el-avatar>
        <span class="product-card__seller-name">{{ sellerName }}</span>
        <span class="product-card__time">{{ formatRelativeTime(product.createdAt) }}</span>
      </div>

      <div class="product-card__stats">
        <span><el-icon><View /></el-icon>{{ product.viewCount }}</span>
        <span><el-icon><Star /></el-icon>{{ product.favoriteCount }}</span>
        <span><el-icon><ChatDotRound /></el-icon>{{ product.messageCount }}</span>
        <span class="product-card__cat">{{ product.categoryName }}</span>
      </div>
    </div>
  </article>
</template>

<style scoped>
.product-card {
  display: flex;
  flex-direction: column;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
  height: 100%;
}

.product-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow);
  border-color: #c9e2d8;
}

.product-card.is-off .product-card__cover img {
  filter: grayscale(0.7);
  opacity: 0.75;
}

.product-card__cover {
  position: relative;
  aspect-ratio: 4 / 3;
  background: linear-gradient(135deg, #eaf2ee, #f7faf8);
  overflow: hidden;
}

.product-card__cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.45s ease;
}

.product-card:hover .product-card__cover img {
  transform: scale(1.05);
}

.product-card__cond {
  position: absolute;
  left: 10px;
  top: 10px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: #fff;
  background: rgba(15, 42, 34, 0.72);
  backdrop-filter: blur(4px);
}

.product-card__sim {
  position: absolute;
  right: 10px;
  bottom: 10px;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--brand-dark);
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.12);
}

.product-card__status {
  position: absolute;
  right: 10px;
  top: 10px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 700;
  color: #fff;
  background: #6b7a74;
}

.product-card__status.is-success {
  background: #0f8a68;
}

.product-card__status.is-warning {
  background: #d97706;
}

.product-card__status.is-danger {
  background: #d9534f;
}

.product-card__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px 13px;
  flex: 1;
}

.product-card__title {
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.45;
  min-height: 42px;
  color: var(--text);
}

.product-card__price-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.product-card__price {
  font-size: 20px;
}

.product-card__brand {
  font-size: 11.5px;
  color: var(--muted);
  padding: 1px 7px;
  border-radius: 6px;
  background: #f2f5f3;
  max-width: 50%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.product-card__reason {
  display: flex;
}

.product-card__reason .chip {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.product-card__seller {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-2);
  margin-top: auto;
}

.product-card__avatar {
  background: linear-gradient(135deg, #22b98c, #0b6b51);
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
}

.product-card__seller-name {
  max-width: 90px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.product-card__time {
  margin-left: auto;
  color: var(--muted);
  font-size: 11.5px;
}

.product-card__stats {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
  font-size: 11.5px;
  color: var(--muted);
}

.product-card__stats span {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.product-card__cat {
  margin-left: auto;
  color: var(--brand-dark);
  background: var(--brand-softer);
  padding: 1px 7px;
  border-radius: 6px;
  max-width: 80px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>