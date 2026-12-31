<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Camera, MagicStick, Picture, Refresh, Search } from '@element-plus/icons-vue'
import { getCategories, searchImage, searchText } from '@/api'
import {
  CONDITION_LEVELS,
  type Category,
  type SearchProduct,
} from '@/types'
import { track } from '@/utils/tracker'
import { useSearchStore } from '@/stores/search'
import ProductCard from '@/components/ProductCard.vue'
import RecommendSection from '@/components/RecommendSection.vue'
import ImageSearchModal from '@/components/ImageSearchModal.vue'

const route = useRoute()
const router = useRouter()
const searchStore = useSearchStore()

const categories = ref<Category[]>([])
const keyword = ref(typeof route.query.q === 'string' ? route.query.q : '')
const modalVisible = ref(false)

const loading = ref(false)
const searched = ref(false)
const items = ref<SearchProduct[]>([])
const degraded = ref(false)
const hint = ref('')
const errorText = ref('')

const filters = reactive<{
  categoryId: number | undefined
  minPrice: number | undefined
  maxPrice: number | undefined
  conditionLevel: string
}>({
  categoryId: undefined,
  minPrice: undefined,
  maxPrice: undefined,
  conditionLevel: '',
})

const mode = computed<'image' | 'text'>(() => (route.query.mode === 'image' ? 'image' : 'text'))
const hasImage = computed(() => Boolean(searchStore.file && searchStore.previewUrl))
const excludeIds = computed(() => items.value.map((it) => it.id).join(','))
const recommendKeyword = computed(() =>
  mode.value === 'image' ? searchStore.hint || '' : keyword.value.trim(),
)
const showRecommend = computed(
  () => searched.value && !loading.value && !errorText.value && items.value.length < 4,
)
const filterActive = computed(
  () =>
    filters.categoryId !== undefined ||
    filters.minPrice !== undefined ||
    filters.maxPrice !== undefined ||
    Boolean(filters.conditionLevel),
)

async function fetchCategories() {
  try {
    categories.value = await getCategories()
  } catch {
    categories.value = []
  }
}

async function runSearch() {
  loading.value = true
  errorText.value = ''
  degraded.value = false
  hint.value = ''
  items.value = []

  const common = {
    categoryId: filters.categoryId,
    minPrice: filters.minPrice,
    maxPrice: filters.maxPrice,
    conditionLevel: filters.conditionLevel || undefined,
    topK: 20,
  }

  try {
    if (mode.value === 'image') {
      if (!searchStore.file) {
        searched.value = false
        return
      }
      const res = await searchImage({
        file: searchStore.file,
        hint: searchStore.hint || undefined,
        ...common,
      })
      items.value = res.items
      degraded.value = Boolean(res.degraded)
      hint.value = res.hint || ''
      searched.value = true
      track('SEARCH', { sourcePage: 'search', searchKeyword: searchStore.hint || '以图搜图' })
    } else {
      const q = keyword.value.trim()
      if (!q) {
        searched.value = true
        return
      }
      const res = await searchText({ q, ...common })
      items.value = res.items
      degraded.value = Boolean(res.degraded)
      hint.value = res.hint || ''
      searched.value = true
      track('SEARCH', { sourcePage: 'search', searchKeyword: q })
    }
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '检索失败，请稍后重试'
    searched.value = true
  } finally {
    loading.value = false
  }
}

function submitTextSearch() {
  const q = keyword.value.trim()
  if (!q) {
    ElMessage.info('请输入想搜索的关键词')
    return
  }
  if (route.query.q === q && mode.value === 'text') {
    void runSearch()
  } else {
    void router.push({ path: '/search', query: { q } })
  }
}

function applyFilters() {
  if (
    filters.minPrice !== undefined &&
    filters.maxPrice !== undefined &&
    filters.minPrice > filters.maxPrice
  ) {
    ElMessage.warning('最低价不能高于最高价，已自动交换')
    const tmp = filters.minPrice
    filters.minPrice = filters.maxPrice
    filters.maxPrice = tmp
  }
  void runSearch()
}

function resetFilters() {
  filters.categoryId = undefined
  filters.minPrice = undefined
  filters.maxPrice = undefined
  filters.conditionLevel = ''
  void runSearch()
}

function onImageUpdated() {
  if (mode.value === 'image') void runSearch()
}

watch(
  () => route.query,
  () => {
    if (mode.value === 'text') {
      keyword.value = typeof route.query.q === 'string' ? route.query.q : ''
    }
    void runSearch()
  },
)

watch(mode, (m) => {
  if (m === 'image') keyword.value = ''
})

onMounted(() => {
  void fetchCategories()
  window.addEventListener('sh:image-search-updated', onImageUpdated)
  void runSearch()
})

onBeforeUnmount(() => {
  window.removeEventListener('sh:image-search-updated', onImageUpdated)
})
</script>

<template>
  <div class="search-page page">
    <div class="container">
      <!-- 检索栏 -->
      <section class="surface search-panel">
        <template v-if="mode === 'text'">
          <div class="search-panel__bar">
            <el-input
              v-model="keyword"
              size="large"
              placeholder="输入关键词，例如：降噪耳机、考研英语、山地车…"
              clearable
              @keyup.enter="submitTextSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <el-button type="primary" size="large" @click="submitTextSearch">
              <el-icon style="margin-right: 4px"><Search /></el-icon>
              文字搜索
            </el-button>
            <el-button size="large" plain @click="modalVisible = true">
              <el-icon style="margin-right: 4px"><Camera /></el-icon>
              改成以图搜物
            </el-button>
          </div>
          <p class="search-panel__tip">
            <el-icon><MagicStick /></el-icon>
            文字搜索采用 CLIP 向量语义检索，能理解“通勤听歌的头戴耳机”这类描述；AI 服务不可用时自动降级为关键词匹配。
          </p>
        </template>

        <template v-else>
          <div class="image-query">
            <div v-if="hasImage" class="image-query__preview">
              <img :src="searchStore.previewUrl" alt="检索图片" />
            </div>
            <div v-else class="image-query__placeholder">
              <el-icon><Picture /></el-icon>
            </div>
            <div class="image-query__info">
              <div class="image-query__title">
                <span class="chip chip--brand"><el-icon><Camera /></el-icon>以图搜物</span>
                <strong v-if="hasImage">{{ searchStore.file?.name }}</strong>
                <strong v-else>还没有选择检索图片</strong>
              </div>
              <p v-if="hasImage" class="image-query__hint">
                {{ searchStore.hint ? `补充描述：${searchStore.hint}` : '未填写补充描述（可选）' }}
              </p>
              <p v-else class="image-query__hint">
                上传一张商品照片，系统会用跨模态向量检索找出外观或品类相近的闲置好物。
              </p>
              <div class="image-query__actions">
                <el-button type="primary" @click="modalVisible = true">
                  <el-icon style="margin-right: 4px"><Camera /></el-icon>
                  {{ hasImage ? '换一张图片' : '选择图片' }}
                </el-button>
                <el-button plain @click="router.push('/search')">改用文字搜索</el-button>
              </div>
            </div>
          </div>
        </template>
      </section>

      <!-- 二次筛选 -->
      <section class="surface filter-card">
        <div class="filter-card__group">
          <span class="filter-card__label">分类</span>
          <el-select v-model="filters.categoryId" placeholder="全部分类" clearable style="width: 140px" @change="applyFilters">
            <el-option v-for="cat in categories" :key="cat.id" :label="cat.name" :value="cat.id" />
          </el-select>
        </div>
        <div class="filter-card__group">
          <span class="filter-card__label">价格</span>
          <el-input-number
            v-model="filters.minPrice"
            :min="0"
            :max="999999"
            :controls="false"
            placeholder="最低价"
            class="filter-card__price"
            @change="applyFilters"
          />
          <span class="muted">—</span>
          <el-input-number
            v-model="filters.maxPrice"
            :min="0"
            :max="999999"
            :controls="false"
            placeholder="最高价"
            class="filter-card__price"
            @change="applyFilters"
          />
        </div>
        <div class="filter-card__group">
          <span class="filter-card__label">成色</span>
          <el-select v-model="filters.conditionLevel" placeholder="全部成色" clearable style="width: 130px" @change="applyFilters">
            <el-option label="全部成色" value="" />
            <el-option v-for="level in CONDITION_LEVELS" :key="level" :label="level" :value="level" />
          </el-select>
        </div>
        <el-button text class="filter-card__reset" :disabled="!filterActive" @click="resetFilters">
          <el-icon style="margin-right: 4px"><Refresh /></el-icon>清空筛选
        </el-button>
      </section>

      <!-- 结果区 -->
      <section class="section result-section">
        <div class="section-head">
          <div>
            <h2 class="section-title">
              {{ mode === 'image' ? '以图搜物结果' : '搜索结果' }}
            </h2>
            <p v-if="searched && !loading && !errorText" class="section-sub">
              <template v-if="mode === 'image'">
                共找到 <strong>{{ items.length }}</strong> 件相似闲置
              </template>
              <template v-else>
                关键词「{{ keyword.trim() || '（空）' }}」共找到 <strong>{{ items.length }}</strong> 件相关闲置
              </template>
            </p>
          </div>
          <span v-if="degraded && !loading" class="chip chip--accent">已降级为关键词匹配</span>
        </div>

        <el-alert
          v-if="hint && !loading"
          :title="hint"
          type="warning"
          show-icon
          :closable="false"
          class="result-hint"
        />

        <div v-if="loading" class="result-grid">
          <div v-for="n in 4" :key="n" class="surface skeleton-card">
            <el-skeleton animated>
              <template #template>
                <el-skeleton-item variant="image" style="width: 100%; aspect-ratio: 4 / 3; border-radius: 0" />
                <div style="padding: 14px; display: flex; flex-direction: column; gap: 10px">
                  <el-skeleton-item variant="p" style="width: 90%" />
                  <el-skeleton-item variant="text" style="width: 45%" />
                  <el-skeleton-item variant="text" style="width: 70%" />
                </div>
              </template>
            </el-skeleton>
          </div>
        </div>

        <div v-else-if="errorText" class="empty-box">
          <el-icon class="empty-icon"><Search /></el-icon>
          <strong>检索出了点小问题</strong>
          <span>{{ errorText }}</span>
          <el-button size="small" @click="runSearch">重试</el-button>
        </div>

        <div v-else-if="mode === 'image' && !hasImage" class="empty-box">
          <el-icon class="empty-icon"><Camera /></el-icon>
          <strong>上传一张图片，帮你找同款</strong>
          <span>支持 JPG / PNG / WebP，单张不超过 5MB，也可以补充一句描述提升准确度。</span>
          <el-button type="primary" @click="modalVisible = true">选择图片</el-button>
        </div>

        <div v-else-if="mode === 'text' && !keyword.trim()" class="empty-box">
          <el-icon class="empty-icon"><Search /></el-icon>
          <strong>输入关键词开始搜索</strong>
          <span>例如「黑色头戴耳机」「考研英语真题」「宿舍台灯」…</span>
        </div>

        <div v-else-if="!items.length" class="empty-box">
          <el-icon class="empty-icon"><Search /></el-icon>
          <strong>没有找到完全匹配的闲置</strong>
          <span v-if="filterActive">可以试试清空筛选条件，或者看看下方的相关推荐。</span>
          <span v-else>换个描述方式，或者看看下方的相关推荐。</span>
          <el-button v-if="filterActive" size="small" @click="resetFilters">清空筛选条件</el-button>
        </div>

        <div v-else class="result-grid">
          <ProductCard
            v-for="item in items"
            :key="item.id"
            :product="item"
            :similarity="item.similarity"
            source-page="search"
            :show-status="true"
          />
        </div>
      </section>

      <!-- 相关推荐（结果不足 4 条时自动展示） -->
      <div v-if="showRecommend" class="section">
        <RecommendSection
          :key="`search-${mode}-${recommendKeyword}`"
          scene="search"
          :keyword="recommendKeyword || undefined"
          :exclude-product-ids="excludeIds || undefined"
          title="相关推荐"
          subtitle="搜索结果较少，为你补充一些可能感兴趣的闲置"
          source-page="search"
        />
      </div>

      <!-- 空搜索时的首页推荐 -->
      <div v-if="searched && !loading && !items.length && mode === 'text' && !keyword.trim()" class="section">
        <RecommendSection scene="home" title="猜你喜欢" subtitle="还没想好搜什么？先看看大家最近在淘什么" source-page="search" />
      </div>
    </div>

    <ImageSearchModal v-model="modalVisible" />
  </div>
</template>

<style scoped>
.search-panel {
  padding: 20px 22px;
}

.search-panel__bar {
  display: flex;
  gap: 10px;
  align-items: center;
}

.search-panel__bar :deep(.el-input) {
  flex: 1;
}

.search-panel__tip {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.7;
}

.search-panel__tip .el-icon {
  margin-top: 2px;
  color: var(--brand);
  flex-shrink: 0;
}

.image-query {
  display: flex;
  gap: 18px;
  align-items: center;
}

.image-query__preview,
.image-query__placeholder {
  width: 138px;
  height: 106px;
  border-radius: 14px;
  overflow: hidden;
  flex-shrink: 0;
  background: var(--brand-softer);
  border: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
}

.image-query__preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.image-query__placeholder .el-icon {
  font-size: 38px;
  color: #a9c9bd;
}

.image-query__info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.image-query__title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 15px;
}

.image-query__title strong {
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.image-query__hint {
  font-size: 13px;
  color: var(--muted);
}

.image-query__actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.filter-card {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px 22px;
  padding: 13px 18px;
  margin-top: 16px;
}

.filter-card__group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.filter-card__label {
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
}

.filter-card__price {
  width: 94px;
}

.filter-card__price :deep(.el-input__inner) {
  text-align: left;
}

.filter-card__reset {
  margin-left: auto;
  color: var(--muted);
}

.result-section {
  margin-top: 26px;
}

.result-hint {
  margin-bottom: 16px;
  border-radius: 12px;
}

.result-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.skeleton-card {
  overflow: hidden;
}

@media (max-width: 1080px) {
  .result-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 820px) {
  .result-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }

  .search-panel__bar {
    flex-wrap: wrap;
  }

  .image-query {
    flex-direction: column;
    align-items: flex-start;
  }

  .filter-card__reset {
    margin-left: 0;
  }
}
</style>