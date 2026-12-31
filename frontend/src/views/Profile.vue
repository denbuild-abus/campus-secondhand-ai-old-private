<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown,
  ArrowUp,
  ChatDotRound,
  CircleCheck,
  Clock,
  Delete,
  EditPen,
  Goods,
  Lock,
  Plus,
  Star,
} from '@element-plus/icons-vue'
import {
  authApi,
  deleteProduct,
  getInbox,
  getMyFavorites,
  getMyHistory,
  getMyProducts,
  removeFavorite,
  updateProductStatus,
} from '@/api'
import type {
  HistoryProduct,
  InboxMessage,
  PasswordPayload,
  Product,
  ProductStatus,
  ProfilePayload,
  ProfileTab,
} from '@/types'
import {
  formatDateTime,
  formatPrice,
  formatRelativeTime,
  getInitial,
  statusMeta,
} from '@/utils/format'
import { validateImageFile } from '@/utils/image'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const TABS: Array<{ name: ProfileTab; label: string }> = [
  { name: 'products', label: '我的发布' },
  { name: 'favorites', label: '我的收藏' },
  { name: 'history', label: '浏览历史' },
  { name: 'inbox', label: '收到的留言' },
]

function resolveTab(value: unknown): ProfileTab {
  return TABS.some((t) => t.name === value) ? (value as ProfileTab) : 'products'
}

const activeTab = ref<ProfileTab>(resolveTab(route.query.tab))

const products = ref<Product[]>([])
const favorites = ref<Product[]>([])
const history = ref<HistoryProduct[]>([])
const inbox = ref<InboxMessage[]>([])

const productsLoading = ref(false)
const favoritesLoading = ref(false)
const historyLoading = ref(false)
const inboxLoading = ref(false)

const actionPendingId = ref<number | null>(null)
const favoritePendingId = ref<number | null>(null)

const counts = computed(() => ({
  products: products.value.length,
  favorites: favorites.value.length,
  history: history.value.length,
  inbox: inbox.value.length,
}))

const tabLabelSuffix = (name: ProfileTab) => (counts.value[name] > 0 ? `（${counts.value[name]}）` : '')

// ---------- 列表加载 ----------
async function loadProducts() {
  productsLoading.value = true
  try {
    products.value = await getMyProducts()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '我的发布加载失败')
  } finally {
    productsLoading.value = false
  }
}

async function loadFavorites() {
  favoritesLoading.value = true
  try {
    favorites.value = await getMyFavorites()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '我的收藏加载失败')
  } finally {
    favoritesLoading.value = false
  }
}

async function loadHistory() {
  historyLoading.value = true
  try {
    history.value = await getMyHistory()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '浏览历史加载失败')
  } finally {
    historyLoading.value = false
  }
}

async function loadInbox() {
  inboxLoading.value = true
  try {
    inbox.value = await getInbox()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '留言加载失败')
  } finally {
    inboxLoading.value = false
  }
}

function loadTab(tab: ProfileTab) {
  if (tab === 'products') void loadProducts()
  else if (tab === 'favorites') void loadFavorites()
  else if (tab === 'history') void loadHistory()
  else void loadInbox()
}

function onTabChange(name: string | number) {
  const tab = resolveTab(name)
  activeTab.value = tab
  void router.replace({ path: '/profile', query: { ...route.query, tab } })
  loadTab(tab)
}

// ---------- 我的发布操作 ----------
async function changeStatus(product: Product, status: ProductStatus) {
  if (actionPendingId.value !== null) return
  const meta = statusMeta(status)
  try {
    if (status === 'SOLD') {
      await ElMessageBox.confirm(
        `确认将「${product.title}」标记为已售吗？标记后不能重新上架，但会从检索与推荐中下架。`,
        '标记已售',
        { type: 'warning', confirmButtonText: '确认已售', cancelButtonText: '再想想' },
      )
    } else if (status === 'OFF_SHELF') {
      await ElMessageBox.confirm(`确认下架「${product.title}」吗？下架后其他同学将搜不到它。`, '下架商品', {
        type: 'warning',
        confirmButtonText: '确认下架',
        cancelButtonText: '取消',
      })
    }
  } catch {
    return
  }
  actionPendingId.value = product.id
  try {
    await updateProductStatus(product.id, status)
    ElMessage.success(`已${meta.label === '在售' ? '重新上架' : '设为' + meta.label}`)
    await loadProducts()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '状态更新失败')
  } finally {
    actionPendingId.value = null
  }
}

async function removeProduct(product: Product) {
  if (actionPendingId.value !== null) return
  try {
    await ElMessageBox.confirm(`删除后不可恢复，确认删除「${product.title}」吗？`, '删除商品', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
    })
  } catch {
    return
  }
  actionPendingId.value = product.id
  try {
    await deleteProduct(product.id)
    ElMessage.success('商品已删除')
    await loadProducts()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '删除失败')
  } finally {
    actionPendingId.value = null
  }
}

async function unfavorite(product: Product) {
  if (favoritePendingId.value !== null) return
  favoritePendingId.value = product.id
  try {
    await removeFavorite(product.id)
    ElMessage.success('已取消收藏')
    favorites.value = favorites.value.filter((p) => p.id !== product.id)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '取消收藏失败')
  } finally {
    favoritePendingId.value = null
  }
}

function openDetail(id: number) {
  void router.push(`/products/${id}`)
}

function replyToMessage(msg: InboxMessage) {
  void router.push({ path: `/products/${msg.productId}`, hash: '#messages' })
}

// ---------- 资料编辑 ----------
const editVisible = ref(false)
const savingProfile = ref(false)
const avatarUploading = ref(false)
const avatarInput = ref<HTMLInputElement | null>(null)
const editForm = reactive({ nickname: '', phone: '', avatarUrl: '' })

function openEditProfile() {
  editForm.nickname = userStore.user?.nickname || ''
  editForm.phone = userStore.user?.phone || ''
  editForm.avatarUrl = userStore.user?.avatarUrl || ''
  editVisible.value = true
}

function pickAvatar() {
  avatarInput.value?.click()
}

async function onAvatarChange(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  target.value = ''
  if (!file) return
  const invalid = validateImageFile(file)
  if (invalid) {
    ElMessage.warning(invalid)
    return
  }
  avatarUploading.value = true
  try {
    const res = await authApi.uploadAvatar(file)
    editForm.avatarUrl = res.avatarUrl
    if (userStore.user) {
      userStore.setAuth(userStore.token, { ...userStore.user, avatarUrl: res.avatarUrl })
    }
    ElMessage.success('头像已更新')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '头像上传失败')
  } finally {
    avatarUploading.value = false
  }
}

async function saveProfile() {
  const nickname = editForm.nickname.trim()
  if (!nickname) {
    ElMessage.warning('昵称不能为空')
    return
  }
  if (nickname.length > 20) {
    ElMessage.warning('昵称不能超过 20 个字符')
    return
  }
  const phone = editForm.phone.trim()
  if (phone && !/^[\d+\-\s]{5,20}$/.test(phone)) {
    ElMessage.warning('手机号格式看起来不太对')
    return
  }
  savingProfile.value = true
  try {
    const payload: ProfilePayload = { nickname, phone, avatarUrl: editForm.avatarUrl || '' }
    const updated = await authApi.updateProfile(payload)
    userStore.setAuth(userStore.token, updated)
    ElMessage.success('个人资料已保存')
    editVisible.value = false
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '保存失败')
  } finally {
    savingProfile.value = false
  }
}

// ---------- 修改密码 ----------
const pwdVisible = ref(false)
const changingPwd = ref(false)
const pwdRef = ref<{ validate: () => Promise<boolean>; resetFields: () => void } | null>(null)
const pwdForm = reactive({ oldPassword: '', newPassword: '', confirmPassword: '' })

const pwdRules = {
  oldPassword: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 32, message: '新密码长度需为 6-32 位', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule: unknown, value: string, callback: (error?: Error) => void) => {
        if (value !== pwdForm.newPassword) callback(new Error('两次输入的新密码不一致'))
        else callback()
      },
      trigger: 'blur',
    },
  ],
}

function openChangePassword() {
  pwdForm.oldPassword = ''
  pwdForm.newPassword = ''
  pwdForm.confirmPassword = ''
  pwdVisible.value = true
}

async function submitPassword() {
  if (!pwdRef.value) return
  try {
    await pwdRef.value.validate()
  } catch {
    return
  }
  changingPwd.value = true
  try {
    const payload: PasswordPayload = {
      oldPassword: pwdForm.oldPassword,
      newPassword: pwdForm.newPassword,
    }
    await authApi.changePassword(payload)
    ElMessage.success('密码修改成功，下次登录请使用新密码')
    pwdVisible.value = false
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '密码修改失败')
  } finally {
    changingPwd.value = false
  }
}

watch(
  () => route.query.tab,
  (tab) => {
    const next = resolveTab(tab)
    if (next !== activeTab.value) {
      activeTab.value = next
      loadTab(next)
    }
  },
)

onMounted(() => {
  loadTab(activeTab.value)
  // 头部统计需要发布/收藏数量，静默补齐（不打断当前 tab）
  if (activeTab.value !== 'products') void loadProducts()
  if (activeTab.value !== 'favorites') void loadFavorites()
})
</script>

<template>
  <div class="profile page">
    <div class="container">
      <!-- 用户信息卡 -->
      <section class="profile-hero surface">
        <div class="profile-hero__main">
          <el-avatar :size="72" :src="userStore.avatarUrl || undefined" class="profile-hero__avatar">
            {{ getInitial(userStore.displayName) }}
          </el-avatar>
          <div class="profile-hero__info">
            <h1>
              {{ userStore.displayName }}
              <span class="chip chip--brand">校园用户</span>
            </h1>
            <p class="profile-hero__meta">
              <span>@{{ userStore.user?.username }}</span>
              <span v-if="userStore.user?.createdAt">· {{ formatDateTime(userStore.user.createdAt).slice(0, 10) }} 加入闲物集</span>
              <span v-if="userStore.user?.phone">· {{ userStore.user.phone }}</span>
            </p>
          </div>
        </div>
        <div class="profile-hero__actions">
          <el-button @click="openEditProfile">
            <el-icon style="margin-right: 4px"><EditPen /></el-icon>编辑资料
          </el-button>
          <el-button @click="openChangePassword">
            <el-icon style="margin-right: 4px"><Lock /></el-icon>修改密码
          </el-button>
          <el-button type="primary" @click="router.push('/publish')">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>发布闲置
          </el-button>
        </div>
      </section>

      <!-- Tabs -->
      <section class="surface profile-tabs">
        <el-tabs v-model="activeTab" @tab-change="onTabChange">
          <!-- 我的发布 -->
          <el-tab-pane v-for="tab in TABS" :key="tab.name" :name="tab.name" :label="tab.label + tabLabelSuffix(tab.name)" />

          <!-- 内容区 -->
          <div class="profile-panel">
            <!-- 我的发布 -->
            <template v-if="activeTab === 'products'">
              <div v-if="productsLoading" class="panel-skeleton"><el-skeleton :rows="5" animated /></div>
              <div v-else-if="!products.length" class="empty-box">
                <el-icon class="empty-icon"><Goods /></el-icon>
                <strong>你还没有发布过闲置</strong>
                <span>整理一下宿舍，把用不上的好物发布出来，让它们遇见需要的人。</span>
                <el-button type="primary" @click="router.push('/publish')">发布第一件闲置</el-button>
              </div>
              <ul v-else class="row-list">
                <li v-for="p in products" :key="p.id" class="row-item">
                  <img :src="p.coverImageUrl" :alt="p.title" class="row-item__cover" @click="openDetail(p.id)" />
                  <div class="row-item__body">
                    <div class="row-item__title-line">
                      <router-link :to="`/products/${p.id}`" class="row-item__title line-clamp-1">{{ p.title }}</router-link>
                      <span class="chip" :class="`chip--${statusMeta(p.status).type === 'success' ? 'brand' : statusMeta(p.status).type === 'warning' ? 'accent' : 'plain'}`">
                        {{ statusMeta(p.status).label }}
                      </span>
                    </div>
                    <div class="row-item__tags">
                      <span class="chip chip--plain">{{ p.categoryName }}</span>
                      <span class="chip chip--plain">{{ p.conditionLevel }}</span>
                      <span class="chip chip--plain">发布 {{ formatRelativeTime(p.createdAt) }}</span>
                    </div>
                    <div class="row-item__price-line">
                      <span class="price row-item__price">{{ formatPrice(p.price) }}</span>
                      <span class="muted row-item__stats">
                        浏览 {{ p.viewCount }} · 收藏 {{ p.favoriteCount }} · 留言 {{ p.messageCount }}
                      </span>
                    </div>
                  </div>
                  <div class="row-item__actions">
                    <el-button size="small" @click="router.push(`/publish/${p.id}`)">
                      <el-icon style="margin-right: 3px"><EditPen /></el-icon>编辑
                    </el-button>
                    <el-button
                      v-if="p.status === 'ON_SALE'"
                      size="small"
                      :loading="actionPendingId === p.id"
                      @click="changeStatus(p, 'OFF_SHELF')"
                    >
                      <el-icon style="margin-right: 3px"><ArrowDown /></el-icon>下架
                    </el-button>
                    <el-button
                      v-if="p.status === 'OFF_SHELF'"
                      size="small"
                      type="primary"
                      plain
                      :loading="actionPendingId === p.id"
                      @click="changeStatus(p, 'ON_SALE')"
                    >
                      <el-icon style="margin-right: 3px"><ArrowUp /></el-icon>上架
                    </el-button>
                    <el-button
                      v-if="p.status === 'ON_SALE'"
                      size="small"
                      type="success"
                      plain
                      :loading="actionPendingId === p.id"
                      @click="changeStatus(p, 'SOLD')"
                    >
                      <el-icon style="margin-right: 3px"><CircleCheck /></el-icon>标记已售
                    </el-button>
                    <el-button
                      v-if="p.status !== 'SOLD'"
                      size="small"
                      type="danger"
                      plain
                      :loading="actionPendingId === p.id"
                      @click="removeProduct(p)"
                    >
                      <el-icon style="margin-right: 3px"><Delete /></el-icon>删除
                    </el-button>
                    <span v-if="p.status === 'SOLD'" class="muted row-item__sold-tip">已售出，不可重新上架</span>
                  </div>
                </li>
              </ul>
            </template>

            <!-- 我的收藏 -->
            <template v-else-if="activeTab === 'favorites'">
              <div v-if="favoritesLoading" class="panel-skeleton"><el-skeleton :rows="4" animated /></div>
              <div v-else-if="!favorites.length" class="empty-box">
                <el-icon class="empty-icon"><Star /></el-icon>
                <strong>还没有收藏任何闲置</strong>
                <span>遇到心仪的好物点一下收藏，随时回来看看它还在不在。</span>
                <el-button type="primary" plain @click="router.push('/')">去首页逛逛</el-button>
              </div>
              <div v-else class="fav-grid">
                <div v-for="p in favorites" :key="p.id" class="fav-card">
                  <img :src="p.coverImageUrl" :alt="p.title" class="fav-card__cover" @click="openDetail(p.id)" />
                  <div class="fav-card__body">
                    <router-link :to="`/products/${p.id}`" class="fav-card__title line-clamp-2">{{ p.title }}</router-link>
                    <div class="fav-card__price-row">
                      <span class="price">{{ formatPrice(p.price) }}</span>
                      <span class="chip chip--plain">{{ p.conditionLevel }}</span>
                    </div>
                    <p class="muted fav-card__seller">卖家：{{ p.seller?.nickname || '同学' }}</p>
                    <div class="fav-card__actions">
                      <el-button size="small" type="primary" plain @click="openDetail(p.id)">查看详情</el-button>
                      <el-button
                        size="small"
                        text
                        type="danger"
                        :loading="favoritePendingId === p.id"
                        @click="unfavorite(p)"
                      >
                        取消收藏
                      </el-button>
                    </div>
                  </div>
                </div>
              </div>
            </template>

            <!-- 浏览历史 -->
            <template v-else-if="activeTab === 'history'">
              <div v-if="historyLoading" class="panel-skeleton"><el-skeleton :rows="4" animated /></div>
              <div v-else-if="!history.length" class="empty-box">
                <el-icon class="empty-icon"><Clock /></el-icon>
                <strong>暂无浏览记录</strong>
                <span>看看商品详情后，最近浏览过的闲置会出现在这里，方便你继续对比。</span>
                <el-button type="primary" plain @click="router.push('/')">去发现好物</el-button>
              </div>
              <ul v-else class="row-list">
                <li v-for="p in history" :key="`${p.id}-${p.viewedAt}`" class="row-item">
                  <img :src="p.coverImageUrl" :alt="p.title" class="row-item__cover" @click="openDetail(p.id)" />
                  <div class="row-item__body">
                    <router-link :to="`/products/${p.id}`" class="row-item__title line-clamp-1">{{ p.title }}</router-link>
                    <div class="row-item__tags">
                      <span class="chip chip--plain">{{ p.categoryName }}</span>
                      <span class="chip chip--plain">{{ p.conditionLevel }}</span>
                      <span class="chip chip--brand"><el-icon><Clock /></el-icon>{{ formatDateTime(p.viewedAt) }} 浏览</span>
                    </div>
                    <div class="row-item__price-line">
                      <span class="price row-item__price">{{ formatPrice(p.price) }}</span>
                      <span class="muted row-item__stats">卖家：{{ p.seller?.nickname || '同学' }}</span>
                    </div>
                  </div>
                  <div class="row-item__actions">
                    <el-button size="small" type="primary" plain @click="openDetail(p.id)">查看详情</el-button>
                  </div>
                </li>
              </ul>
            </template>

            <!-- 收到的留言 -->
            <template v-else>
              <div v-if="inboxLoading" class="panel-skeleton"><el-skeleton :rows="4" animated /></div>
              <div v-else-if="!inbox.length" class="empty-box">
                <el-icon class="empty-icon"><ChatDotRound /></el-icon>
                <strong>还没有收到留言</strong>
                <span>有人对你的闲置感兴趣时，留言会出现在这里。</span>
                <el-button type="primary" plain @click="router.push('/profile?tab=products')">看看我的发布</el-button>
              </div>
              <ul v-else class="inbox-list">
                <li v-for="msg in inbox" :key="msg.id" class="inbox-item" :class="{ 'is-unread': !msg.isRead }">
                  <el-avatar :size="40" class="inbox-item__avatar">{{ getInitial(msg.senderNickname) }}</el-avatar>
                  <div class="inbox-item__main">
                    <div class="inbox-item__head">
                      <strong>{{ msg.senderNickname }}</strong>
                      <span class="muted">留言了你的商品</span>
                      <span v-if="!msg.isRead" class="chip chip--accent">未读</span>
                      <span class="inbox-item__time">{{ formatRelativeTime(msg.createdAt) }}</span>
                    </div>
                    <p class="inbox-item__content">{{ msg.content }}</p>
                    <div class="inbox-item__product" @click="openDetail(msg.productId)">
                      <img :src="msg.productCover" :alt="msg.productTitle" />
                      <span class="line-clamp-1">{{ msg.productTitle }}</span>
                    </div>
                  </div>
                  <div class="inbox-item__actions">
                    <el-button size="small" type="primary" plain @click="replyToMessage(msg)">去回复</el-button>
                  </div>
                </li>
              </ul>
            </template>
          </div>
        </el-tabs>
      </section>
    </div>

    <!-- 编辑资料 -->
    <el-dialog v-model="editVisible" title="编辑个人资料" width="440px" align-center>
      <div class="edit-avatar">
        <el-avatar :size="72" :src="editForm.avatarUrl || undefined" class="profile-hero__avatar">
          {{ getInitial(editForm.nickname || userStore.displayName) }}
        </el-avatar>
        <div>
          <el-button size="small" :loading="avatarUploading" @click="pickAvatar">
            {{ avatarUploading ? '上传中…' : '更换头像' }}
          </el-button>
          <p class="muted edit-avatar__tip">支持 JPG / PNG / WebP，不超过 5MB</p>
          <input
            ref="avatarInput"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            class="hidden-input"
            @change="onAvatarChange"
          />
        </div>
      </div>
      <el-form label-position="top">
        <el-form-item label="昵称">
          <el-input v-model="editForm.nickname" maxlength="20" show-word-limit placeholder="给自己起个好听的昵称" />
        </el-form-item>
        <el-form-item label="手机号（选填）">
          <el-input v-model="editForm.phone" maxlength="20" placeholder="方便买家/卖家联系，可不填" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingProfile" @click="saveProfile">保存</el-button>
      </template>
    </el-dialog>

    <!-- 修改密码 -->
    <el-dialog v-model="pwdVisible" title="修改密码" width="420px" align-center destroy-on-close>
      <el-form ref="pwdRef" :model="pwdForm" :rules="pwdRules" label-position="top" @submit.prevent="submitPassword">
        <el-form-item label="原密码" prop="oldPassword">
          <el-input v-model="pwdForm.oldPassword" type="password" show-password placeholder="请输入当前密码" />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="pwdForm.newPassword" type="password" show-password placeholder="6-32 位新密码" />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmPassword">
          <el-input v-model="pwdForm.confirmPassword" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdVisible = false">取消</el-button>
        <el-button type="primary" :loading="changingPwd" @click="submitPassword">确认修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.profile-hero {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 24px 26px;
  background: linear-gradient(135deg, #ffffff 0%, #f1faf6 100%);
  border-color: #d6ede3;
}

.profile-hero__main {
  display: flex;
  align-items: center;
  gap: 18px;
  min-width: 0;
}

.profile-hero__avatar {
  background: linear-gradient(135deg, #22b98c, #0b6b51);
  color: #fff;
  font-size: 26px;
  font-weight: 800;
  flex-shrink: 0;
  border: 3px solid #fff;
  box-shadow: 0 8px 18px rgba(15, 138, 104, 0.22);
}

.profile-hero__info h1 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 23px;
  font-weight: 800;
}

.profile-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
  font-size: 13px;
  color: var(--muted);
}

.profile-hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.profile-tabs {
  margin-top: 20px;
  padding: 8px 24px 26px;
}

.profile-tabs :deep(.el-tabs__header) {
  margin-bottom: 18px;
}

.profile-tabs :deep(.el-tabs__item) {
  font-weight: 600;
  padding: 0 18px;
}

.profile-panel {
  min-height: 220px;
}

.panel-skeleton {
  padding: 12px 4px;
}

.row-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.row-item {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: #fff;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.row-item:hover {
  border-color: #c9e2d8;
  box-shadow: var(--shadow-sm);
}

.row-item__cover {
  width: 116px;
  height: 88px;
  object-fit: cover;
  border-radius: 10px;
  background: #eef2f0;
  flex-shrink: 0;
  cursor: pointer;
}

.row-item__body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.row-item__title-line {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.row-item__title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text);
  min-width: 0;
}

.row-item__title:hover {
  color: var(--brand-dark);
}

.row-item__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.row-item__price-line {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
}

.row-item__price {
  font-size: 18px;
}

.row-item__stats {
  font-size: 12.5px;
}

.row-item__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: 6px;
  max-width: 330px;
  flex-shrink: 0;
}

.row-item__actions .el-button + .el-button {
  margin-left: 0;
}

.row-item__sold-tip {
  font-size: 12px;
}

.fav-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.fav-card {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border);
  border-radius: 14px;
  overflow: hidden;
  background: #fff;
  transition: transform 0.2s, box-shadow 0.2s;
}

.fav-card:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow);
}

.fav-card__cover {
  width: 100%;
  aspect-ratio: 16 / 10;
  object-fit: cover;
  background: #eef2f0;
  cursor: pointer;
}

.fav-card__body {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 12px 14px 14px;
  flex: 1;
}

.fav-card__title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.45;
  min-height: 40px;
}

.fav-card__title:hover {
  color: var(--brand-dark);
}

.fav-card__price-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.fav-card__price-row .price {
  font-size: 19px;
}

.fav-card__seller {
  font-size: 12px;
}

.fav-card__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.inbox-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.inbox-item {
  display: flex;
  gap: 14px;
  padding: 15px 16px;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: #fff;
}

.inbox-item.is-unread {
  border-color: #f3d79a;
  background: #fffdf6;
}

.inbox-item__avatar {
  flex-shrink: 0;
  background: #dfeee8;
  color: var(--brand-dark);
  font-weight: 700;
}

.inbox-item__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.inbox-item__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  font-size: 13px;
}

.inbox-item__time {
  margin-left: auto;
  font-size: 12px;
  color: var(--muted);
}

.inbox-item__content {
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}

.inbox-item__product {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  align-self: flex-start;
  max-width: 100%;
  padding: 4px 10px 4px 4px;
  border-radius: 10px;
  background: #f5f8f6;
  border: 1px solid var(--border);
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  transition: border-color 0.2s;
}

.inbox-item__product:hover {
  border-color: var(--brand);
}

.inbox-item__product img {
  width: 34px;
  height: 34px;
  border-radius: 7px;
  object-fit: cover;
  flex-shrink: 0;
}

.inbox-item__actions {
  flex-shrink: 0;
  display: flex;
  align-items: flex-start;
}

.edit-avatar {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}

.edit-avatar__tip {
  margin-top: 6px;
  font-size: 12px;
}

.hidden-input {
  display: none;
}

@media (max-width: 960px) {
  .fav-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .row-item {
    flex-wrap: wrap;
  }

  .row-item__actions {
    max-width: none;
    width: 100%;
    justify-content: flex-start;
    padding-left: 132px;
  }
}

@media (max-width: 640px) {
  .fav-grid {
    grid-template-columns: 1fr;
  }

  .profile-tabs {
    padding: 6px 14px 18px;
  }

  .profile-hero {
    padding: 18px;
  }

  .row-item__cover {
    width: 88px;
    height: 68px;
  }

  .row-item__actions {
    padding-left: 0;
  }

  .inbox-item {
    flex-wrap: wrap;
  }
}
</style>