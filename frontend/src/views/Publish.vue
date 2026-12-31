<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Delete, MagicStick, Picture, Plus, Refresh, Star, Upload } from '@element-plus/icons-vue'
import {
  createProduct,
  generateCopy,
  getCategories,
  getProduct,
  updateProduct,
  uploadFile,
} from '@/api'
import {
  CONDITION_LEVELS,
  COPY_STYLES,
  type Category,
  type ConditionLevel,
  type CopyStyle,
  type GeneratedCopy,
  type ProductPayload,
} from '@/types'
import { formatPrice } from '@/utils/format'
import { validateImageFile } from '@/utils/image'

const route = useRoute()
const router = useRouter()

const MAX_IMAGES = 9

const categories = ref<Category[]>([])
const images = ref<string[]>([])
const uploading = ref(0)
const dragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const pageLoading = ref(false)
const submitting = ref(false)

const isEdit = computed(() => Boolean(route.params.id))
const editId = computed(() => (route.params.id ? Number(route.params.id) : 0))

const form = reactive<{
  title: string
  description: string
  categoryId: number | undefined
  price: number | undefined
  conditionLevel: string
  brand: string
}>({
  title: '',
  description: '',
  categoryId: undefined,
  price: undefined,
  conditionLevel: '95新',
  brand: '',
})

const aiStyle = ref<CopyStyle>('种草')
const aiHint = ref('')
const generating = ref(false)
const lastCopy = ref<GeneratedCopy | null>(null)
const aiGeneratedTitle = ref('')
const aiGeneratedDescription = ref('')

const currentCategoryName = computed(
  () => categories.value.find((c) => c.id === form.categoryId)?.name || '',
)

const copyApplied = computed(
  () =>
    Boolean(lastCopy.value) &&
    form.title === lastCopy.value?.title &&
    form.description === lastCopy.value?.description,
)

async function fetchCategories() {
  try {
    categories.value = await getCategories()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '分类加载失败')
  }
}

async function loadForEdit() {
  pageLoading.value = true
  try {
    const p = await getProduct(editId.value)
    if (!p.isOwner) {
      ElMessage.warning('只能编辑自己发布的商品')
      void router.replace({ path: '/profile', query: { tab: 'products' } })
      return
    }
    form.title = p.title
    form.description = p.description || ''
    form.categoryId = p.categoryId
    form.price = Number(p.price)
    form.conditionLevel = p.conditionLevel || '95新'
    form.brand = p.brand || ''
    images.value = p.imageUrls?.length ? [...p.imageUrls] : p.coverImageUrl ? [p.coverImageUrl] : []
    aiGeneratedTitle.value = p.aiGeneratedTitle || ''
    aiGeneratedDescription.value = p.aiGeneratedDescription || ''
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '商品信息加载失败')
    void router.replace({ path: '/profile', query: { tab: 'products' } })
  } finally {
    pageLoading.value = false
  }
}

function openPicker() {
  fileInput.value?.click()
}

async function handleFiles(fileList: FileList | File[] | null | undefined) {
  const files = Array.from(fileList || [])
  if (!files.length) return
  for (const file of files) {
    if (images.value.length + uploading.value >= MAX_IMAGES) {
      ElMessage.warning(`最多上传 ${MAX_IMAGES} 张图片`)
      break
    }
    const invalid = validateImageFile(file)
    if (invalid) {
      ElMessage.warning(`${file.name}：${invalid}`)
      continue
    }
    uploading.value += 1
    try {
      const res = await uploadFile(file)
      images.value.push(res.url)
    } catch (err) {
      ElMessage.error(`${file.name} 上传失败：${err instanceof Error ? err.message : '请稍后重试'}`)
    } finally {
      uploading.value -= 1
    }
  }
}

function onInputChange(event: Event) {
  const target = event.target as HTMLInputElement
  void handleFiles(target.files)
  target.value = ''
}

function onDrop(event: DragEvent) {
  dragging.value = false
  void handleFiles(event.dataTransfer?.files)
}

function removeImage(index: number) {
  images.value.splice(index, 1)
}

function setCover(index: number) {
  if (index <= 0) return
  const [picked] = images.value.splice(index, 1)
  images.value.unshift(picked)
}

function applyCopy(copy: GeneratedCopy) {
  form.title = copy.title
  form.description = copy.description
  aiGeneratedTitle.value = copy.title
  aiGeneratedDescription.value = copy.description
  if (copy.suggestedCategory) {
    const matched = categories.value.find(
      (c) => c.name === copy.suggestedCategory || c.name.includes(copy.suggestedCategory as string),
    )
    if (matched) form.categoryId = matched.id
  }
  if (copy.suggestedCondition && (CONDITION_LEVELS as string[]).includes(copy.suggestedCondition)) {
    form.conditionLevel = copy.suggestedCondition as ConditionLevel
  }
}

async function runGenerateCopy() {
  if (generating.value) return
  if (!images.value.length) {
    ElMessage.warning('请先上传至少一张商品图片，AI 需要看图才能写文案')
    return
  }
  generating.value = true
  try {
    const res = await generateCopy({
      imageUrl: images.value[0],
      style: aiStyle.value,
      hint: aiHint.value.trim() || undefined,
      categoryHint: currentCategoryName.value || undefined,
      conditionHint: form.conditionLevel || undefined,
    })
    lastCopy.value = res
    applyCopy(res)
    if (res.degraded) {
      ElMessage({
        type: 'warning',
        duration: 4500,
        message: 'AI 文案服务未配置大模型，已生成规则降级文案并回填，可继续手动润色',
      })
    } else {
      ElMessage.success('AI 文案已生成并回填到表单，可自由修改或再次生成')
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : 'AI 文案生成失败，请稍后重试')
  } finally {
    generating.value = false
  }
}

function reapplyCopy() {
  if (!lastCopy.value) return
  applyCopy(lastCopy.value)
  ElMessage.success('已重新回填上次生成的 AI 文案')
}

function validate(): string | null {
  const title = form.title.trim()
  if (title.length < 2) return '请填写标题（至少 2 个字符）'
  if (title.length > 120) return '标题不能超过 120 个字符'
  if (form.description.trim().length < 5) return '请把商品描述写详细一些（至少 5 个字符）'
  if (!form.categoryId) return '请选择商品分类'
  if (form.price === undefined || form.price === null || Number.isNaN(Number(form.price)))
    return '请填写商品价格'
  if (Number(form.price) < 0.01) return '价格必须大于 0'
  if (Number(form.price) > 999999) return '价格超出上限'
  if (!form.conditionLevel) return '请选择商品成色'
  if (!images.value.length) return '请至少上传一张商品图片'
  return null
}

async function submit() {
  const invalid = validate()
  if (invalid) {
    ElMessage.warning(invalid)
    return
  }
  if (submitting.value) return
  submitting.value = true
  const payload: ProductPayload = {
    title: form.title.trim(),
    description: form.description.trim(),
    categoryId: form.categoryId as number,
    price: Number(form.price),
    conditionLevel: form.conditionLevel,
    brand: form.brand.trim() || undefined,
    imageUrls: [...images.value],
    aiGeneratedTitle: aiGeneratedTitle.value || undefined,
    aiGeneratedDescription: aiGeneratedDescription.value || undefined,
  }
  try {
    const saved = isEdit.value
      ? await updateProduct(editId.value, payload)
      : await createProduct(payload)
    ElMessage.success(isEdit.value ? '商品已更新' : '发布成功，你的闲置已经上架啦！')
    void router.push(`/products/${saved.id}`)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '发布失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  await fetchCategories()
  if (isEdit.value) {
    await loadForEdit()
  }
})
</script>

<template>
  <div class="publish page">
    <div class="container">
      <div class="publish__head">
        <div>
          <h1 class="publish__title">{{ isEdit ? '编辑闲置' : '发布闲置' }}</h1>
          <p class="publish__sub">
            {{ isEdit ? '修改后会刷新商品向量，让检索与推荐更准确' : '上传几张实拍图，让 AI 帮你把卖点写成好文案' }}
          </p>
        </div>
        <el-button text @click="router.back()">取消并返回</el-button>
      </div>

      <div v-if="pageLoading" class="surface publish__loading">
        <el-skeleton :rows="8" animated />
      </div>

      <div v-else class="publish__layout">
        <!-- 主表单 -->
        <div class="publish__main">
          <!-- 图片上传 -->
          <section class="surface publish__card">
            <div class="publish__card-head">
              <h2 class="section-title">商品图片</h2>
              <span class="muted publish__counter">{{ images.length }} / {{ MAX_IMAGES }} 张 · 首图为封面</span>
            </div>

            <div
              class="upload-grid"
              @dragover.prevent="dragging = true"
              @dragleave.prevent="dragging = false"
              @drop.prevent="onDrop"
            >
              <div v-for="(img, index) in images" :key="`${img}-${index}`" class="upload-tile">
                <img :src="img" :alt="`商品图 ${index + 1}`" />
                <span v-if="index === 0" class="upload-tile__cover">
                  <el-icon><Star /></el-icon>封面
                </span>
                <div class="upload-tile__mask">
                  <button
                    v-if="index !== 0"
                    type="button"
                    class="upload-tile__btn"
                    title="设为封面"
                    @click="setCover(index)"
                  >
                    <el-icon><Star /></el-icon>
                  </button>
                  <button
                    type="button"
                    class="upload-tile__btn is-danger"
                    title="删除图片"
                    @click="removeImage(index)"
                  >
                    <el-icon><Delete /></el-icon>
                  </button>
                </div>
              </div>

              <button
                v-if="images.length < MAX_IMAGES"
                type="button"
                class="upload-add"
                :class="{ 'is-dragging': dragging }"
                @click="openPicker"
              >
                <el-icon v-if="uploading === 0" class="upload-add__icon"><Plus /></el-icon>
                <el-icon v-else class="upload-add__icon is-loading"><Refresh /></el-icon>
                <span>{{ uploading > 0 ? `正在上传 ${uploading} 张…` : '上传图片' }}</span>
                <small>点击或拖拽，支持多选</small>
              </button>
            </div>

            <p class="publish__hint">
              <el-icon><Picture /></el-icon>
              支持 JPG / PNG / WebP，单张不超过 5MB，最多 {{ MAX_IMAGES }} 张；建议第一张放主体清晰的实拍图，AI 会优先分析封面。
            </p>

            <input
              ref="fileInput"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              class="hidden-input"
              @change="onInputChange"
            />
          </section>

          <!-- 商品信息 -->
          <section class="surface publish__card">
            <div class="publish__card-head">
              <h2 class="section-title">商品信息</h2>
            </div>

            <el-form label-position="top" class="publish__form" @submit.prevent="submit">
              <el-form-item label="标题" required>
                <el-input
                  v-model="form.title"
                  maxlength="120"
                  show-word-limit
                  placeholder="一句话说清是什么、成色如何，例如：索尼 WH-1000XM4 降噪耳机 95新"
                />
              </el-form-item>

              <el-form-item label="描述" required>
                <el-input
                  v-model="form.description"
                  type="textarea"
                  :rows="5"
                  maxlength="3000"
                  show-word-limit
                  placeholder="介绍一下使用时长、外观成色、配件是否齐全、交易方式等，写得越清楚越容易成交～"
                />
              </el-form-item>

              <div class="publish__row">
                <el-form-item label="商品分类" required>
                  <el-select v-model="form.categoryId" placeholder="请选择分类" style="width: 100%">
                    <el-option v-for="cat in categories" :key="cat.id" :label="cat.name" :value="cat.id" />
                  </el-select>
                </el-form-item>

                <el-form-item label="成色" required>
                  <el-select v-model="form.conditionLevel" placeholder="请选择成色" style="width: 100%">
                    <el-option v-for="level in CONDITION_LEVELS" :key="level" :label="level" :value="level" />
                  </el-select>
                </el-form-item>
              </div>

              <div class="publish__row">
                <el-form-item label="售价（元）" required>
                  <el-input-number
                    v-model="form.price"
                    :min="0.01"
                    :max="999999"
                    :precision="2"
                    :step="1"
                    :controls="false"
                    placeholder="0.00"
                    style="width: 100%"
                  />
                </el-form-item>

                <el-form-item label="品牌（选填）">
                  <el-input v-model="form.brand" maxlength="60" placeholder="例如 Apple、Nike，没有可不填" />
                </el-form-item>
              </div>

              <div class="publish__submit">
                <el-button size="large" @click="router.back()">取消</el-button>
                <el-button size="large" type="primary" :loading="submitting" @click="submit">
                  <el-icon v-if="!submitting" style="margin-right: 6px"><Upload /></el-icon>
                  {{ isEdit ? '保存修改' : '立即发布' }}
                </el-button>
              </div>
            </el-form>
          </section>
        </div>

        <!-- AI 文案助手 -->
        <aside class="publish__aside">
          <section class="surface ai-card">
            <div class="ai-card__head">
              <span class="ai-card__icon"><el-icon><MagicStick /></el-icon></span>
              <div>
                <h2>AI 文案助手</h2>
                <p>多模态大模型看图写标题与描述</p>
              </div>
            </div>

            <p class="ai-card__desc">
              上传商品首图后点击生成，AI 会结合图片内容、分类与成色，自动回填标题和描述，你仍可自由修改或再次生成。
            </p>

            <div class="ai-card__field">
              <label>文案风格</label>
              <el-radio-group v-model="aiStyle" size="small">
                <el-radio-button v-for="style in COPY_STYLES" :key="style" :value="style">
                  {{ style }}
                </el-radio-button>
              </el-radio-group>
            </div>

            <div class="ai-card__field">
              <label>补充卖点（选填）</label>
              <el-input
                v-model="aiHint"
                maxlength="60"
                placeholder="例如：附原装充电器、可小刀、寝室自提"
                clearable
              />
            </div>

            <el-button
              type="primary"
              size="large"
              class="ai-card__btn"
              :loading="generating"
              :disabled="!images.length || uploading > 0"
              @click="runGenerateCopy"
            >
              <el-icon v-if="!generating" style="margin-right: 6px"><MagicStick /></el-icon>
              {{ generating ? 'AI 正在看图写文案…' : lastCopy ? '再次生成' : 'AI 一键生成标题与描述' }}
            </el-button>
            <p v-if="!images.length" class="ai-card__warn">请先在左侧上传至少一张商品图片</p>

            <div v-if="lastCopy" class="ai-result">
              <div class="ai-result__head">
                <strong>生成结果</strong>
                <span v-if="lastCopy.degraded" class="chip chip--accent">规则降级文案</span>
                <span v-else class="chip chip--brand">多模态大模型</span>
              </div>
              <div class="ai-result__block">
                <label>标题</label>
                <p>{{ lastCopy.title }}</p>
              </div>
              <div class="ai-result__block">
                <label>描述</label>
                <p>{{ lastCopy.description }}</p>
              </div>
              <div class="ai-result__meta">
                <span v-if="lastCopy.suggestedCategory">建议分类：{{ lastCopy.suggestedCategory }}</span>
                <span v-if="lastCopy.suggestedCondition">建议成色：{{ lastCopy.suggestedCondition }}</span>
              </div>
              <div class="ai-result__actions">
                <el-button size="small" :disabled="copyApplied" @click="reapplyCopy">
                  <el-icon style="margin-right: 4px"><Refresh /></el-icon>
                  {{ copyApplied ? '已回填到表单' : '重新回填' }}
                </el-button>
              </div>
            </div>

            <p class="ai-card__foot">
              提示：未配置 VLM API Key 时会自动降级为规则文案并提示，不影响发布与检索入库。
            </p>
          </section>

          <section class="surface publish__tips">
            <h3>发布小贴士</h3>
            <ul>
              <li><strong>实拍图</strong>：首图清晰、背景干净，以图搜同款的命中率更高。</li>
              <li><strong>标题</strong>：品牌 + 型号 + 成色，15–30 字最容易被搜到。</li>
              <li><strong>价格</strong>：参考同类闲置定价，标注是否可小刀。</li>
              <li><strong>入库</strong>：发布后系统会自动把图文向量写入检索库，约几秒即可被搜到。</li>
            </ul>
            <div class="publish__preview-price">
              当前定价：<span class="price">{{ formatPrice(form.price ?? 0) }}</span>
            </div>
          </section>
        </aside>
      </div>
    </div>
  </div>
</template>

<style scoped>
.publish__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.publish__title {
  font-size: 26px;
  font-weight: 800;
  letter-spacing: 0.5px;
}

.publish__sub {
  margin-top: 4px;
  font-size: 13.5px;
  color: var(--muted);
}

.publish__loading {
  padding: 28px;
}

.publish__layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 22px;
  align-items: start;
}

.publish__main {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
}

.publish__card {
  padding: 22px 24px;
}

.publish__card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.publish__card-head .section-title {
  font-size: 17px;
}

.publish__counter {
  font-size: 12.5px;
}

.upload-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.upload-tile {
  position: relative;
  aspect-ratio: 1 / 1;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid var(--border);
  background: #f2f6f4;
}

.upload-tile img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.upload-tile__cover {
  position: absolute;
  left: 6px;
  top: 6px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  color: #fff;
  background: rgba(15, 138, 104, 0.92);
}

.upload-tile__mask {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: rgba(15, 42, 34, 0.45);
  opacity: 0;
  transition: opacity 0.2s;
}

.upload-tile:hover .upload-tile__mask {
  opacity: 1;
}

.upload-tile__btn {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.92);
  color: var(--brand-dark);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: transform 0.15s;
}

.upload-tile__btn:hover {
  transform: scale(1.08);
}

.upload-tile__btn.is-danger {
  color: #c0392b;
}

.upload-add {
  aspect-ratio: 1 / 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border-radius: 12px;
  border: 1.5px dashed #b9d6cc;
  background: var(--brand-softer);
  color: var(--brand-dark);
  cursor: pointer;
  transition: all 0.2s;
}

.upload-add:hover,
.upload-add.is-dragging {
  border-color: var(--brand);
  background: var(--brand-soft);
}

.upload-add__icon {
  font-size: 26px;
}

.upload-add__icon.is-loading {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.upload-add span {
  font-size: 13px;
  font-weight: 600;
}

.upload-add small {
  font-size: 11px;
  color: var(--muted);
}

.publish__hint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 14px;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.7;
}

.publish__hint .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
  color: var(--brand);
}

.hidden-input {
  display: none;
}

.publish__form :deep(.el-form-item__label) {
  font-weight: 600;
  color: var(--text-2);
  font-size: 13.5px;
}

.publish__row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.publish__submit {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 14px;
  padding-top: 18px;
  border-top: 1px dashed var(--border);
}

.publish__submit .el-button {
  min-width: 132px;
  border-radius: 999px;
}

.publish__aside {
  position: sticky;
  top: 88px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ai-card {
  padding: 20px;
  background: linear-gradient(180deg, #ffffff 0%, #f6fbf9 100%);
  border-color: #d3eae1;
}

.ai-card__head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ai-card__icon {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: linear-gradient(135deg, #17a37e, #0b6b51);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
  box-shadow: 0 6px 14px rgba(15, 138, 104, 0.28);
}

.ai-card__head h2 {
  font-size: 16.5px;
  font-weight: 800;
}

.ai-card__head p {
  font-size: 12px;
  color: var(--muted);
}

.ai-card__desc {
  margin-top: 12px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-2);
}

.ai-card__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 14px;
}

.ai-card__field label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-2);
}

.ai-card__field :deep(.el-radio-group) {
  display: flex;
}

.ai-card__field :deep(.el-radio-button) {
  flex: 1;
}

.ai-card__field :deep(.el-radio-button__inner) {
  width: 100%;
  padding-left: 0;
  padding-right: 0;
}

.ai-card__btn {
  width: 100%;
  margin-top: 16px;
  border-radius: 999px;
  height: 44px;
}

.ai-card__warn {
  margin-top: 8px;
  font-size: 12px;
  color: #b45309;
  text-align: center;
}

.ai-result {
  margin-top: 16px;
  padding: 14px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-result__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
}

.ai-result__block label {
  display: block;
  font-size: 11.5px;
  color: var(--muted);
  margin-bottom: 2px;
}

.ai-result__block p {
  font-size: 13px;
  line-height: 1.65;
  color: var(--text);
  word-break: break-word;
}

.ai-result__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--brand-dark);
}

.ai-result__actions {
  display: flex;
  justify-content: flex-end;
}

.ai-card__foot {
  margin-top: 14px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.6;
}

.publish__tips {
  padding: 18px 20px;
}

.publish__tips h3 {
  font-size: 14px;
  font-weight: 800;
  margin-bottom: 10px;
}

.publish__tips ul {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-2);
  line-height: 1.65;
}

.publish__tips li::before {
  content: '·';
  color: var(--brand);
  font-weight: 800;
  margin-right: 4px;
}

.publish__preview-price {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--border);
  font-size: 13px;
  color: var(--muted);
}

.publish__preview-price .price {
  font-size: 20px;
  margin-left: 4px;
}

@media (max-width: 1024px) {
  .publish__layout {
    grid-template-columns: 1fr;
  }

  .publish__aside {
    position: static;
  }
}

@media (max-width: 640px) {
  .publish__card {
    padding: 16px;
  }

  .upload-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .publish__row {
    grid-template-columns: 1fr;
    gap: 0;
  }

  .publish__head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>