<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { MagicStick } from '@element-plus/icons-vue'
import { getRecommendations } from '@/api'
import type { RecommendScene, RecommendationItem } from '@/types'
import { getSessionId, trackExposureBatch } from '@/utils/tracker'
import ProductCard from './ProductCard.vue'

const props = withDefaults(
  defineProps<{
    scene: RecommendScene
    productId?: number
    categoryId?: number
    keyword?: string
    excludeProductIds?: string
    size?: number
    title?: string
    subtitle?: string
    sourcePage?: string
  }>(),
  {
    productId: undefined,
    categoryId: undefined,
    keyword: '',
    excludeProductIds: '',
    size: 8,
    title: '猜你喜欢',
    subtitle: '',
    sourcePage: '',
  },
)

const loading = ref(true)
const failed = ref(false)
const errorText = ref('')
const degraded = ref(false)
const requestId = ref('')
const items = ref<RecommendationItem[]>([])
let fetchSeq = 0

async function load() {
  const seq = ++fetchSeq
  loading.value = true
  failed.value = false
  errorText.value = ''
  try {
    const res = await getRecommendations({
      scene: props.scene,
      productId: props.productId,
      categoryId: props.categoryId,
      keyword: props.keyword || undefined,
      excludeProductIds: props.excludeProductIds || undefined,
      sessionId: getSessionId(),
      size: props.size,
    })
    if (seq !== fetchSeq) return
    items.value = res.items || []
    degraded.value = Boolean(res.degraded)
    requestId.value = res.requestId || ''
    if (items.value.length) {
      trackExposureBatch(
        requestId.value,
        items.value.map((item) => ({ productId: item.product.id })),
        props.sourcePage || props.scene,
      )
    }
  } catch (err) {
    if (seq !== fetchSeq) return
    failed.value = true
    errorText.value = err instanceof Error ? err.message : '推荐加载失败'
    items.value = []
  } finally {
    if (seq === fetchSeq) loading.value = false
  }
}

onMounted(load)
watch(
  () => [props.scene, props.productId, props.categoryId, props.keyword, props.excludeProductIds, props.size],
  () => void load(),
)
</script>

<template>
  <section class="recommend">
    <div class="section-head">
      <div>
        <h2 class="section-title">{{ title }}</h2>
        <p v-if="subtitle" class="section-sub">{{ subtitle }}</p>
      </div>
      <span v-if="!loading && degraded && items.length" class="chip chip--accent">
        AI 服务繁忙，已为你展示热门兜底推荐
      </span>
    </div>

    <div v-if="loading" class="recommend__grid">
      <div v-for="n in Math.min(size, 4)" :key="n" class="recommend__skeleton surface">
        <el-skeleton animated>
          <template #template>
            <el-skeleton-item variant="image" style="width: 100%; aspect-ratio: 4 / 3; border-radius: 0" />
            <div style="padding: 14px; display: flex; flex-direction: column; gap: 10px">
              <el-skeleton-item variant="p" style="width: 92%" />
              <el-skeleton-item variant="text" style="width: 42%" />
              <el-skeleton-item variant="text" style="width: 70%" />
            </div>
          </template>
        </el-skeleton>
      </div>
    </div>

    <div v-else-if="failed" class="empty-box">
      <el-icon class="empty-icon"><MagicStick /></el-icon>
      <strong>推荐暂时走丢了</strong>
      <span>{{ errorText }}</span>
      <el-button size="small" @click="load">重新加载</el-button>
    </div>

    <div v-else-if="!items.length" class="empty-box">
      <el-icon class="empty-icon"><MagicStick /></el-icon>
      <strong>还没有可推荐的商品</strong>
      <span>换个分类逛逛，或者先发布一件闲置试试～</span>
    </div>

    <div v-else class="recommend__grid">
      <ProductCard
        v-for="item in items"
        :key="item.product.id"
        :product="item.product"
        :reason="item.reason"
        :source="item.source"
        :request-id="requestId"
        :source-page="sourcePage || scene"
      />
    </div>
  </section>
</template>

<style scoped>
.recommend__grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.recommend__skeleton {
  overflow: hidden;
}

@media (max-width: 1080px) {
  .recommend__grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 820px) {
  .recommend__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
}
</style>