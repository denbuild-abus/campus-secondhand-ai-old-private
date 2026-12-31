<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Camera, EditPen, MagicStick, Refresh, Search } from '@element-plus/icons-vue'
import { getCategories, getProducts } from '@/api'
import { CONDITION_LEVELS, type Category, type Product, type ProductSort } from '@/types'
import ProductCard from '@/components/ProductCard.vue'
import RecommendSection from '@/components/RecommendSection.vue'

const router = useRouter()

const categories = ref<Category[]>([])
const products = ref<Product[]>([])
const total = ref(0)
const loading = ref(true)
const page = ref(1)
const pageSize = 12

const filters = reactive<{
  categoryId: number | undefined
  minPrice: number | undefined
  maxPrice: number | undefined
  conditionLevel: string
  sort: ProductSort
}>({
  categoryId: undefined,
  minPrice: undefined,
  maxPrice: undefined,
  conditionLevel: '',
  sort: 'latest',
})

const SORT_OPTIONS: Array<{ label: string; value: ProductSort }> = [
  { label: '最新发布', value: 'latest' },
  { label: '热门优先', value: 'hot' },
  { label: '价格从低到高', value: 'price_asc' },
  { label: '价格从高到低', value: 'price_desc' },
]

const currentCategory = computed(() => categories.value.find((c) => c.id === filters.categoryId))

const filterSummary = computed(() => {
  const parts: string[] = []
  if (currentCategory.value) parts.push(currentCategory.value.name)
  if (filters.minPrice !== undefined || filters.maxPrice !== undefined) {
    parts.push(`¥${filters.minPrice ?? 0} - ${filters.maxPrice ?? '不限'}`)
  }
  if (filters.conditionLevel) parts.push(filters.conditionLevel)
  return parts.join(' · ')
})

async function fetchCategories() {
  try {
    categories.value = await getCategories()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '分类加载失败')
  }
}

async function fetchProducts() {
  loading.value = true
  try {
    const res = await getProducts({
      categoryId: filters.categoryId,
      minPrice: filters.minPrice,
      maxPrice: filters.maxPrice,
      conditionLevel: filters.conditionLevel || undefined,
      sort: filters.sort,
      page: page.value,
      size: pageSize,
    })
    products.value = res.items
    total.value = res.total
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '商品加载失败')
    products.value = []
    total.value = 0
  } finally {
    loading.value = false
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
  page.value = 1
  void fetchProducts()
}

function selectCategory(id: number | undefined) {
  if (filters.categoryId === id) return
  filters.categoryId = id
  page.value = 1
  void fetchProducts()
}

function resetFilters() {
  filters.categoryId = undefined
  filters.minPrice = undefined
  filters.maxPrice = undefined
  filters.conditionLevel = ''
  filters.sort = 'latest'
  page.value = 1
  void fetchProducts()
}

function onPageChange(p: number) {
  page.value = p
  void fetchProducts()
  document.getElementById('all-products')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function scrollTo(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

onMounted(() => {
  void fetchCategories()
  void fetchProducts()
})
</script>

<template>
  <div class="home">
    <div class="container">
      <!-- 首屏横幅 -->
      <section class="hero-band home-hero">
        <div class="home-hero__content">
          <span class="home-hero__badge">
            <el-icon><MagicStick /></el-icon>
            多模态大模型驱动 · 毕业设计演示
          </span>
          <h1>让每一件闲置<br />都被认真看见</h1>
          <p>
            拍照就能找到同款，AI 帮你把卖点写成好文案，推荐算法比你更懂你想淘什么。校园里的好物，
            在这里继续发光。
          </p>
          <div class="home-hero__cta">
            <el-button size="large" round class="home-hero__btn-main" @click="router.push('/publish')">
              <el-icon style="margin-right: 6px"><EditPen /></el-icon>
              发布我的闲置
            </el-button>
            <el-button size="large" round class="home-hero__btn-ghost" @click="scrollTo('recommend')">
              <el-icon style="margin-right: 6px"><MagicStick /></el-icon>
              逛逛猜你喜欢
            </el-button>
          </div>
          <div class="home-hero__stats">
            <div>
              <strong>{{ total }}</strong>
              <span>在售好物</span>
            </div>
            <div>
              <strong>{{ categories.length }}</strong>
              <span>闲置分类</span>
            </div>
            <div>
              <strong>3</strong>
              <span>大智能能力</span>
            </div>
          </div>
        </div>

        <div class="home-hero__cards" aria-hidden="true">
          <div class="float-card float-card--1">
            <el-icon><Camera /></el-icon>
            <div>
              <strong>以图搜同款</strong>
              <span>CLIP 跨模态检索</span>
            </div>
          </div>
          <div class="float-card float-card--2">
            <el-icon><EditPen /></el-icon>
            <div>
              <strong>AI 一键文案</strong>
              <span>多模态大模型生成</span>
            </div>
          </div>
          <div class="float-card float-card--3">
            <el-icon><MagicStick /></el-icon>
            <div>
              <strong>智能推荐</strong>
              <span>多路召回 + 加权排序</span>
            </div>
          </div>
        </div>
      </section>

      <!-- 分类导航 -->
      <section class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">逛逛分类</h2>
            <p class="section-sub">挑一个感兴趣的分类，发现同学们的闲置好物</p>
          </div>
        </div>
        <div class="category-bar">
          <button
            type="button"
            class="category-pill"
            :class="{ 'is-active': filters.categoryId === undefined }"
            @click="selectCategory(undefined)"
          >
            全部
          </button>
          <button
            v-for="cat in categories"
            :key="cat.id"
            type="button"
            class="category-pill"
            :class="{ 'is-active': filters.categoryId === cat.id }"
            @click="selectCategory(cat.id)"
          >
            {{ cat.name }}
          </button>
        </div>
      </section>

      <!-- 猜你喜欢 / 分类推荐 -->
      <div id="recommend">
        <RecommendSection
          v-if="filters.categoryId === undefined"
          scene="home"
          title="猜你喜欢"
          subtitle="结合你的浏览兴趣与全站热度实时计算，每次刷新都可能不一样"
          source-page="home"
        />
        <RecommendSection
          v-else
          :key="`category-${filters.categoryId}`"
          scene="category"
          :category-id="filters.categoryId"
          :title="`${currentCategory?.name || '当前分类'} · 精选推荐`"
          subtitle="同分类下的高相关与热门商品"
          source-page="category"
        />
      </div>

      <!-- 全部商品 -->
      <section id="all-products" class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">全部商品</h2>
            <p class="section-sub">
              共找到 <strong>{{ total }}</strong> 件在售闲置
              <template v-if="filterSummary"> · 当前筛选：{{ filterSummary }}</template>
            </p>
          </div>
        </div>

        <div class="filter-bar surface">
          <div class="filter-bar__group">
            <span class="filter-bar__label">价格区间</span>
            <el-input-number
              v-model="filters.minPrice"
              :min="0"
              :max="999999"
              :controls="false"
              placeholder="最低价"
              size="default"
              class="filter-bar__price"
              @change="applyFilters"
            />
            <span class="filter-bar__sep">—</span>
            <el-input-number
              v-model="filters.maxPrice"
              :min="0"
              :max="999999"
              :controls="false"
              placeholder="最高价"
              size="default"
              class="filter-bar__price"
              @change="applyFilters"
            />
          </div>

          <div class="filter-bar__group">
            <span class="filter-bar__label">成色</span>
            <el-select
              v-model="filters.conditionLevel"
              placeholder="全部成色"
              clearable
              style="width: 138px"
              @change="applyFilters"
            >
              <el-option label="全部成色" value="" />
              <el-option v-for="level in CONDITION_LEVELS" :key="level" :label="level" :value="level" />
            </el-select>
          </div>

          <div class="filter-bar__group">
            <span class="filter-bar__label">排序</span>
            <el-select v-model="filters.sort" style="width: 148px" @change="applyFilters">
              <el-option v-for="opt in SORT_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
            </el-select>
          </div>

          <el-button class="filter-bar__reset" text @click="resetFilters">
            <el-icon style="margin-right: 4px"><Refresh /></el-icon>
            重置筛选
          </el-button>
        </div>

        <div v-if="loading" class="product-grid">
          <div v-for="n in 8" :key="n" class="surface skeleton-card">
            <el-skeleton animated>
              <template #template>
                <el-skeleton-item variant="image" style="width: 100%; aspect-ratio: 4 / 3; border-radius: 0" />
                <div style="padding: 14px; display: flex; flex-direction: column; gap: 10px">
                  <el-skeleton-item variant="p" style="width: 90%" />
                  <el-skeleton-item variant="text" style="width: 45%" />
                  <el-skeleton-item variant="text" style="width: 72%" />
                </div>
              </template>
            </el-skeleton>
          </div>
        </div>

        <div v-else-if="!products.length" class="empty-box">
          <el-icon class="empty-icon"><Search /></el-icon>
          <strong>没有找到符合条件的闲置</strong>
          <span>试试放宽价格区间或更换成色筛选，也可以直接发布一件闲置～</span>
          <el-button type="primary" plain @click="resetFilters">清空筛选条件</el-button>
        </div>

        <template v-else>
          <div class="product-grid">
            <ProductCard
              v-for="product in products"
              :key="product.id"
              :product="product"
              source-page="home"
              :show-status="true"
            />
          </div>
          <el-pagination
            v-if="total > pageSize"
            :current-page="page"
            :page-size="pageSize"
            :total="total"
            layout="prev, pager, next, jumper"
            background
            hide-on-single-page
            @current-change="onPageChange"
          />
        </template>
      </section>
    </div>
  </div>
</template>

<style scoped>
.home-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  margin-top: 18px;
  min-height: 340px;
}

.home-hero__content {
  position: relative;
  z-index: 1;
  max-width: 560px;
}

.home-hero__badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: #a7f3d0;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(167, 243, 208, 0.28);
}

.home-hero h1 {
  margin-top: 16px;
  font-size: 38px;
  line-height: 1.25;
  font-weight: 800;
  letter-spacing: 1px;
}

.home-hero p {
  margin-top: 14px;
  font-size: 14.5px;
  line-height: 1.8;
  color: rgba(255, 255, 255, 0.78);
}

.home-hero__cta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 24px;
}

.home-hero__btn-main {
  background: #fff;
  color: var(--brand-dark);
  border: none;
  font-weight: 700;
}

.home-hero__btn-main:hover {
  background: #eafff6;
  color: var(--brand-dark);
}

.home-hero__btn-ghost {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(255, 255, 255, 0.35);
  color: #fff;
}

.home-hero__btn-ghost:hover {
  background: rgba(255, 255, 255, 0.22);
  border-color: rgba(255, 255, 255, 0.6);
  color: #fff;
}

.home-hero__stats {
  display: flex;
  gap: 34px;
  margin-top: 28px;
}

.home-hero__stats div {
  display: flex;
  flex-direction: column;
}

.home-hero__stats strong {
  font-size: 26px;
  font-weight: 800;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.home-hero__stats span {
  margin-top: 4px;
  font-size: 12.5px;
  color: rgba(255, 255, 255, 0.62);
}

.home-hero__cards {
  position: relative;
  z-index: 1;
  width: 280px;
  height: 228px;
  flex-shrink: 0;
}

.float-card {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 208px;
  padding: 13px 14px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.94);
  color: var(--brand-deep);
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.22);
  animation: floaty 5.5s ease-in-out infinite;
}

.float-card .el-icon {
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: var(--brand-soft);
  color: var(--brand);
  font-size: 20px;
  flex-shrink: 0;
}

.float-card strong {
  display: block;
  font-size: 13.5px;
}

.float-card span {
  display: block;
  font-size: 11.5px;
  color: var(--muted);
}

.float-card--1 {
  top: 4px;
  right: 26px;
}

.float-card--2 {
  top: 84px;
  left: 0;
  animation-delay: 0.8s;
}

.float-card--3 {
  bottom: 2px;
  right: 4px;
  animation-delay: 1.6s;
}

@keyframes floaty {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-8px);
  }
}

.category-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.category-pill {
  padding: 8px 20px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--card);
  color: var(--text-2);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.category-pill:hover {
  border-color: var(--brand);
  color: var(--brand-dark);
  transform: translateY(-1px);
}

.category-pill.is-active {
  background: linear-gradient(135deg, #17a37e, #0b6b51);
  border-color: transparent;
  color: #fff;
  font-weight: 700;
  box-shadow: 0 6px 16px rgba(15, 138, 104, 0.28);
}

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px 22px;
  padding: 14px 18px;
  margin-bottom: 20px;
}

.filter-bar__group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.filter-bar__label {
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
}

.filter-bar__price {
  width: 96px;
}

.filter-bar__price :deep(.el-input__inner) {
  text-align: left;
}

.filter-bar__sep {
  color: var(--muted);
}

.filter-bar__reset {
  margin-left: auto;
  color: var(--muted);
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.skeleton-card {
  overflow: hidden;
}

@media (max-width: 1080px) {
  .product-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .home-hero__cards {
    display: none;
  }
}

@media (max-width: 820px) {
  .product-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }

  .home-hero h1 {
    font-size: 28px;
  }

  .home-hero__stats {
    gap: 22px;
  }

  .filter-bar__reset {
    margin-left: 0;
  }
}
</style>