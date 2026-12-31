<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowLeft,
  ChatDotRound,
  Clock,
  EditPen,
  Star,
  StarFilled,
  View,
} from '@element-plus/icons-vue'
import {
  addFavorite,
  getProductMessages,
  getProduct,
  postProductMessage,
  removeFavorite,
} from '@/api'
import type { Product, ProductMessage } from '@/types'
import {
  formatDateTime,
  formatPrice,
  formatRelativeTime,
  getInitial,
  statusMeta,
} from '@/utils/format'
import { track } from '@/utils/tracker'
import { useUserStore } from '@/stores/user'
import RecommendSection from '@/components/RecommendSection.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const productId = computed(() => Number(route.params.id))

const product = ref<Product | null>(null)
const loading = ref(true)
const notFound = ref(false)
const errorText = ref('')

const messages = ref<ProductMessage[]>([])
const messagesLoading = ref(false)
const msgContent = ref('')
const replyingTo = ref<ProductMessage | null>(null)
const posting = ref(false)

const favoritePending = ref(false)
const activeImage = ref(0)

let enteredAt = Date.now()
let viewTracked = false

const images = computed(() => {
  const p = product.value
  if (!p) return []
  const list = (p.imageUrls || []).filter(Boolean)
  if (list.length) return list
  return p.coverImageUrl ? [p.coverImageUrl] : []
})

const status = computed(() => (product.value ? statusMeta(product.value.status) : null))
const sellerName = computed(() => product.value?.seller?.nickname || '同学')
const isOwner = computed(() => Boolean(product.value?.isOwner))
const canSend = computed(() => {
  if (!msgContent.value.trim() || posting.value) return false
  // 卖家回复必须针对某条留言（parentId），不能直接给商品留言
  if (isOwner.value && !replyingTo.value) return false
  return true
})

const msgPlaceholder = computed(() => {
  if (!userStore.isLoggedIn) return '登录后即可给卖家留言咨询'
  if (isOwner.value && !replyingTo.value)
    return '你是卖家：点击买家留言下方的「回复」即可回复买家'
  if (replyingTo.value) return `回复 @${replyingTo.value.senderNickname}：`
  return '想问点什么？例如成色细节、是否可小刀、能否当面交易…'
})

async function loadProduct() {
  if (!Number.isFinite(productId.value) || productId.value <= 0) {
    notFound.value = true
    loading.value = false
    return
  }
  loading.value = true
  notFound.value = false
  errorText.value = ''
  try {
    const data = await getProduct(productId.value)
    product.value = data
    activeImage.value = 0
    enteredAt = Date.now()
    viewTracked = false
    track('VIEW', { sourcePage: 'detail', productId: data.id })
    viewTracked = true
    void loadMessages()
    if (route.hash === '#messages') {
      nextTick(() => {
        window.setTimeout(scrollToMessages, 260)
      })
    }
  } catch (err) {
    product.value = null
    notFound.value = true
    errorText.value = err instanceof Error ? err.message : '商品不存在或已下架'
  } finally {
    loading.value = false
  }
}

async function loadMessages() {
  messagesLoading.value = true
  try {
    messages.value = await getProductMessages(productId.value)
  } catch {
    messages.value = []
  } finally {
    messagesLoading.value = false
  }
}

async function toggleFavorite() {
  const p = product.value
  if (!p) return
  if (!userStore.isLoggedIn) {
    ElMessage.warning('登录后才能收藏商品哦')
    void router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  if (favoritePending.value) return
  favoritePending.value = true
  try {
    const res = p.favorited ? await removeFavorite(p.id) : await addFavorite(p.id)
    p.favorited = res.favorited
    p.favoriteCount = res.favoriteCount
    ElMessage.success(res.favorited ? '已收藏，随时可在个人中心找到它' : '已取消收藏')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '操作失败，请稍后重试')
  } finally {
    favoritePending.value = false
  }
}

function startReply(msg: ProductMessage) {
  if (!userStore.isLoggedIn) {
    ElMessage.warning('登录后才能回复留言哦')
    void router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  replyingTo.value = msg
  nextTick(() => {
    document.getElementById('message-input')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}

async function submitMessage() {
  const p = product.value
  if (!p) return
  if (!userStore.isLoggedIn) {
    ElMessage.warning('登录后才能留言哦')
    void router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  const content = msgContent.value.trim()
  if (!content) {
    ElMessage.info('留言内容不能为空')
    return
  }
  if (isOwner.value && !replyingTo.value) {
    ElMessage.warning('卖家请针对买家的留言进行回复')
    return
  }
  posting.value = true
  try {
    await postProductMessage(p.id, {
      content,
      parentId: replyingTo.value ? replyingTo.value.id : undefined,
    })
    msgContent.value = ''
    replyingTo.value = null
    p.messageCount = (p.messageCount || 0) + 1
    ElMessage.success('留言已发送')
    await loadMessages()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '留言发送失败，请稍后重试')
  } finally {
    posting.value = false
  }
}

function scrollToMessages() {
  document.getElementById('messages')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function goEdit() {
  if (!product.value) return
  void router.push(`/publish/${product.value.id}`)
}

watch(
  () => route.params.id,
  () => {
    void loadProduct()
  },
)

onMounted(() => {
  void loadProduct()
})

onBeforeUnmount(() => {
  if (viewTracked && product.value) {
    const durationMs = Date.now() - enteredAt
    if (durationMs > 1200) {
      track('VIEW', { sourcePage: 'detail', productId: product.value.id, durationMs })
    }
  }
})
</script>

<template>
  <div class="detail page">
    <div class="container">
      <div class="detail__topbar">
        <el-button text @click="router.back()">
          <el-icon style="margin-right: 4px"><ArrowLeft /></el-icon>返回
        </el-button>
        <span class="muted">商品详情</span>
      </div>

      <div v-if="loading" class="detail__grid">
        <div class="surface detail__gallery">
          <el-skeleton animated>
            <template #template>
              <el-skeleton-item variant="image" style="width: 100%; height: 440px; border-radius: 16px" />
            </template>
          </el-skeleton>
        </div>
        <div class="surface detail__info">
          <el-skeleton :rows="7" animated />
        </div>
      </div>

      <div v-else-if="notFound || !product" class="empty-box detail__missing">
        <el-icon class="empty-icon"><ChatDotRound /></el-icon>
        <strong>这件闲置可能已经被领走了</strong>
        <span>{{ errorText || '商品不存在、已删除或链接有误' }}</span>
        <el-button type="primary" @click="router.push('/')">回首页逛逛</el-button>
      </div>

      <template v-else>
        <div v-if="product.status !== 'ON_SALE'" class="detail__banner surface" :class="`is-${status?.type}`">
          <strong>该商品当前状态：{{ status?.label }}</strong>
          <span v-if="product.status === 'SOLD'">已被其他同学带走啦，看看下方相似商品吧。</span>
          <span v-else-if="product.status === 'OFF_SHELF'">卖家暂时下架了这件商品，可以先收藏关注。</span>
          <span v-else>该商品已不在售。</span>
        </div>

        <div class="detail__grid">
          <!-- 左侧图集 -->
          <section class="surface detail__gallery">
            <el-carousel
              v-if="images.length > 1"
              v-model="activeImage"
              height="440px"
              indicator-position="outside"
              arrow="always"
              :autoplay="false"
            >
              <el-carousel-item v-for="(img, idx) in images" :key="idx">
                <img :src="img" :alt="`${product.title} 图 ${idx + 1}`" class="detail__img" />
              </el-carousel-item>
            </el-carousel>
            <img v-else :src="images[0]" :alt="product.title" class="detail__img detail__img--single" />

            <div v-if="images.length > 1" class="detail__thumbs">
              <button
                v-for="(img, idx) in images"
                :key="idx"
                type="button"
                class="detail__thumb"
                :class="{ 'is-active': idx === activeImage }"
                @click="activeImage = idx"
              >
                <img :src="img" :alt="`缩略图 ${idx + 1}`" />
              </button>
            </div>
          </section>

          <!-- 右侧信息 -->
          <section class="surface detail__info">
            <div class="detail__tags">
              <span class="chip chip--brand">{{ product.categoryName }}</span>
              <span class="chip chip--accent">{{ product.conditionLevel }}</span>
              <span v-if="product.brand" class="chip chip--plain">{{ product.brand }}</span>
              <span v-if="product.status !== 'ON_SALE'" class="chip chip--danger">{{ status?.label }}</span>
              <span class="chip chip--plain detail__id">No.{{ product.id }}</span>
            </div>

            <h1 class="detail__title">{{ product.title }}</h1>

            <div class="detail__price-row">
              <span class="price detail__price">{{ formatPrice(product.price) }}</span>
              <span class="detail__time">
                <el-icon><Clock /></el-icon>
                {{ formatRelativeTime(product.createdAt) }}发布
              </span>
            </div>

            <p class="detail__desc">{{ product.description }}</p>

            <div class="detail__meta">
              <div>
                <el-icon><View /></el-icon>
                <strong>{{ product.viewCount }}</strong>
                <span>浏览</span>
              </div>
              <div>
                <el-icon><Star /></el-icon>
                <strong>{{ product.favoriteCount }}</strong>
                <span>收藏</span>
              </div>
              <div>
                <el-icon><ChatDotRound /></el-icon>
                <strong>{{ product.messageCount }}</strong>
                <span>留言</span>
              </div>
              <div>
                <el-icon><Clock /></el-icon>
                <strong>{{ formatDateTime(product.createdAt).slice(0, 10) }}</strong>
                <span>发布日期</span>
              </div>
            </div>

            <div class="detail__seller">
              <el-avatar :size="44" :src="product.seller?.avatarUrl || undefined" class="detail__seller-avatar">
                {{ getInitial(sellerName) }}
              </el-avatar>
              <div class="detail__seller-info">
                <strong>{{ sellerName }}</strong>
                <span>@{{ product.seller?.username || 'unknown' }} · 校园卖家</span>
              </div>
              <span class="chip chip--brand">已实名发帖</span>
            </div>

            <div class="detail__actions">
              <el-button
                size="large"
                :type="product.favorited ? 'warning' : 'primary'"
                :plain="!product.favorited"
                :loading="favoritePending"
                class="detail__fav-btn"
                @click="toggleFavorite"
              >
                <el-icon style="margin-right: 6px">
                  <StarFilled v-if="product.favorited" />
                  <Star v-else />
                </el-icon>
                {{ product.favorited ? '已收藏' : '收藏' }}
              </el-button>
              <el-button size="large" @click="scrollToMessages">
                <el-icon style="margin-right: 6px"><ChatDotRound /></el-icon>
                联系卖家 / 留言
              </el-button>
              <el-button v-if="isOwner" size="large" type="primary" @click="goEdit">
                <el-icon style="margin-right: 6px"><EditPen /></el-icon>
                编辑商品
              </el-button>
            </div>

            <p v-if="isOwner" class="detail__owner-tip">
              这是你发布的商品，可在「个人中心 → 我的发布」中上架 / 下架 / 标记已售。
            </p>
          </section>
        </div>

        <!-- 留言区 -->
        <section id="messages" class="surface detail__messages">
          <div class="section-head">
            <div>
              <h2 class="section-title">站内留言</h2>
              <p class="section-sub">
                共 {{ messages.length }} 条留言 · 卖家回复会以「回复 @某人」形式展示
              </p>
            </div>
          </div>

          <div v-if="messagesLoading" class="detail__msg-loading">
            <el-skeleton :rows="3" animated />
          </div>

          <div v-else-if="!messages.length" class="empty-box detail__msg-empty">
            <el-icon class="empty-icon"><ChatDotRound /></el-icon>
            <strong>还没有人留言</strong>
            <span>对成色、价格有疑问？来问第一个问题吧。</span>
          </div>

          <ul v-else class="msg-list">
            <li v-for="msg in messages" :key="msg.id" class="msg-item" :class="{ 'is-reply': msg.parentId !== null }">
              <el-avatar :size="34" class="msg-item__avatar">
                {{ getInitial(msg.senderNickname) }}
              </el-avatar>
              <div class="msg-item__main">
                <div class="msg-item__head">
                  <strong>{{ msg.senderNickname }}</strong>
                  <span v-if="msg.senderId === product.sellerId" class="chip chip--brand">卖家</span>
                  <span v-if="msg.parentId !== null && msg.replyToNickname" class="msg-item__reply-to">
                    回复 @{{ msg.replyToNickname }}
                  </span>
                  <span class="msg-item__time">{{ formatRelativeTime(msg.createdAt) }}</span>
                </div>
                <p class="msg-item__content">{{ msg.content }}</p>
                <div class="msg-item__foot">
                  <el-button
                    v-if="userStore.isLoggedIn && msg.senderId !== userStore.user?.id"
                    text
                    size="small"
                    type="primary"
                    @click="startReply(msg)"
                  >
                    回复
                  </el-button>
                  <span v-else-if="!userStore.isLoggedIn" class="muted msg-item__login-tip">
                    登录后可回复
                  </span>
                </div>
              </div>
            </li>
          </ul>

          <div class="msg-editor">
            <div v-if="replyingTo" class="msg-editor__reply">
              <span>
                正在回复 <strong>@{{ replyingTo.senderNickname }}</strong>：{{ replyingTo.content.slice(0, 36)
                }}<template v-if="replyingTo.content.length > 36">…</template>
              </span>
              <el-button text size="small" @click="replyingTo = null">取消回复</el-button>
            </div>
            <el-input
              id="message-input"
              v-model="msgContent"
              type="textarea"
              :rows="3"
              maxlength="500"
              show-word-limit
              :placeholder="msgPlaceholder"
              :disabled="!userStore.isLoggedIn"
            />
            <div class="msg-editor__actions">
              <span class="muted msg-editor__hint">
                <template v-if="!userStore.isLoggedIn">
                  你还没有登录，
                  <el-button text type="primary" size="small" @click="router.push({ path: '/login', query: { redirect: route.fullPath } })">
                    去登录
                  </el-button>
                </template>
                <template v-else>留言会同步通知对方，请文明沟通</template>
              </span>
              <el-button type="primary" :disabled="!canSend" :loading="posting" @click="submitMessage">
                <el-icon style="margin-right: 4px"><ChatDotRound /></el-icon>
                发送留言
              </el-button>
            </div>
          </div>
        </section>

        <!-- 相似商品推荐 -->
        <div class="section">
          <RecommendSection
            :key="`detail-${product.id}`"
            scene="detail"
            :product-id="product.id"
            title="相似商品推荐"
            subtitle="以当前商品的图文向量相似召回为主，同分类热门补足"
            source-page="detail"
          />
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.detail__topbar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.detail__banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 12px 18px;
  margin-bottom: 16px;
  background: #fff8e6;
  border-color: #f7dfa5;
  color: #8a5a00;
}

.detail__banner.is-danger {
  background: #fdecea;
  border-color: #f5c2bd;
  color: #a52a20;
}

.detail__banner.is-info {
  background: #eef2f0;
  border-color: var(--border-strong);
  color: var(--text-2);
}

.detail__banner span {
  font-size: 13px;
}

.detail__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.detail__gallery {
  padding: 14px;
}

.detail__img {
  width: 100%;
  height: 440px;
  object-fit: contain;
  background: #f2f6f4;
  border-radius: 12px;
}

.detail__img--single {
  height: 440px;
}

.detail__thumbs {
  display: flex;
  gap: 10px;
  margin-top: 12px;
  overflow-x: auto;
  padding-bottom: 2px;
}

.detail__thumb {
  width: 68px;
  height: 54px;
  padding: 0;
  border-radius: 10px;
  overflow: hidden;
  border: 2px solid transparent;
  background: #eef2f0;
  cursor: pointer;
  flex-shrink: 0;
  opacity: 0.72;
  transition: all 0.2s;
}

.detail__thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.detail__thumb.is-active,
.detail__thumb:hover {
  border-color: var(--brand);
  opacity: 1;
}

.detail__info {
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.detail__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.detail__id {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.detail__title {
  font-size: 24px;
  line-height: 1.4;
  font-weight: 800;
  letter-spacing: 0.2px;
}

.detail__price-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 14px;
  background: linear-gradient(135deg, #f1faf6 0%, #e6f5ef 100%);
  border: 1px solid #d6ede3;
}

.detail__price {
  font-size: 32px;
}

.detail__time {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: var(--muted);
}

.detail__desc {
  font-size: 14.5px;
  line-height: 1.85;
  color: var(--text-2);
  white-space: pre-wrap;
  padding: 14px 16px;
  background: #fafcfb;
  border: 1px solid var(--border);
  border-radius: 12px;
}

.detail__meta {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
}

.detail__meta div {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 10px 6px;
  border-radius: 12px;
  background: #f7faf8;
  border: 1px solid var(--border);
}

.detail__meta .el-icon {
  color: var(--brand);
  font-size: 16px;
}

.detail__meta strong {
  font-size: 15px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.detail__meta span {
  font-size: 11.5px;
  color: var(--muted);
}

.detail__seller {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 14px;
  border: 1px solid var(--border);
  background: #fff;
}

.detail__seller-avatar {
  background: linear-gradient(135deg, #22b98c, #0b6b51);
  color: #fff;
  font-weight: 700;
  flex-shrink: 0;
}

.detail__seller-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.detail__seller-info strong {
  font-size: 15px;
}

.detail__seller-info span {
  font-size: 12px;
  color: var(--muted);
}

.detail__seller .chip {
  margin-left: auto;
}

.detail__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 2px;
}

.detail__fav-btn {
  min-width: 128px;
}

.detail__owner-tip {
  font-size: 12px;
  color: var(--muted);
}

.detail__missing {
  margin-top: 40px;
  padding: 70px 20px;
}

.detail__messages {
  margin-top: 26px;
  padding: 24px 26px;
}

.detail__msg-loading {
  padding: 6px 0 12px;
}

.detail__msg-empty {
  padding: 30px 16px;
}

.msg-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.msg-item {
  display: flex;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fafcfb;
  border: 1px solid var(--border);
}

.msg-item.is-reply {
  background: #f5fbf8;
  border-left: 3px solid #9fd8c4;
  margin-left: 22px;
}

.msg-item__avatar {
  flex-shrink: 0;
  background: #dfeee8;
  color: var(--brand-dark);
  font-weight: 700;
}

.msg-item__main {
  flex: 1;
  min-width: 0;
}

.msg-item__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  font-size: 13px;
}

.msg-item__head strong {
  font-weight: 700;
}

.msg-item__reply-to {
  font-size: 12px;
  color: var(--brand-dark);
  background: var(--brand-soft);
  padding: 1px 8px;
  border-radius: 999px;
}

.msg-item__time {
  margin-left: auto;
  font-size: 12px;
  color: var(--muted);
}

.msg-item__content {
  margin-top: 5px;
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.msg-item__foot {
  display: flex;
  justify-content: flex-end;
  min-height: 22px;
}

.msg-item__login-tip {
  font-size: 12px;
}

.msg-editor {
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px dashed var(--border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.msg-editor__reply {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 10px;
  background: var(--brand-soft);
  color: var(--brand-dark);
  font-size: 12.5px;
}

.msg-editor__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.msg-editor__hint {
  font-size: 12.5px;
}

@media (max-width: 960px) {
  .detail__grid {
    grid-template-columns: 1fr;
  }

  .detail__img {
    height: 320px;
  }

  .detail__meta {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 640px) {
  .detail__info,
  .detail__messages {
    padding: 18px 16px;
  }

  .detail__title {
    font-size: 19px;
  }

  .detail__price {
    font-size: 26px;
  }

  .detail__actions .el-button {
    flex: 1;
  }

  .msg-item.is-reply {
    margin-left: 8px;
  }

  .msg-editor__actions {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>