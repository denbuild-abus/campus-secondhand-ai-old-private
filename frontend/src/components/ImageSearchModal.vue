<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, UploadFilled } from '@element-plus/icons-vue'
import { validateImageFile } from '@/utils/image'
import { useSearchStore } from '@/stores/search'
import { useRouter, useRoute } from 'vue-router'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
}>()

const router = useRouter()
const route = useRoute()
const searchStore = useSearchStore()

const fileInput = ref<HTMLInputElement | null>(null)
const localFile = ref<File | null>(null)
const localPreview = ref('')
const hint = ref(searchStore.hint || '')
const dragging = ref(false)
const errorText = ref('')

function close() {
  emit('update:modelValue', false)
}

function reset() {
  if (localPreview.value) URL.revokeObjectURL(localPreview.value)
  localFile.value = null
  localPreview.value = ''
  errorText.value = ''
  if (fileInput.value) fileInput.value.value = ''
}

function pickFile(file: File | undefined | null) {
  if (!file) return
  const invalid = validateImageFile(file)
  if (invalid) {
    errorText.value = invalid
    ElMessage.warning(invalid)
    return
  }
  errorText.value = ''
  if (localPreview.value) URL.revokeObjectURL(localPreview.value)
  localFile.value = file
  localPreview.value = URL.createObjectURL(file)
}

function onInputChange(event: Event) {
  const target = event.target as HTMLInputElement
  pickFile(target.files?.[0])
}

function onDrop(event: DragEvent) {
  dragging.value = false
  pickFile(event.dataTransfer?.files?.[0])
}

function onFilePaste(event: ClipboardEvent) {
  const item = Array.from(event.clipboardData?.items || []).find((it) => it.type.startsWith('image/'))
  if (item) pickFile(item.getAsFile())
}

function openPicker() {
  fileInput.value?.click()
}

function confirm() {
  if (!localFile.value) {
    errorText.value = '请先选择一张商品图片'
    return
  }
  searchStore.setImageSearch(localFile.value, localPreview.value, hint.value.trim())
  // 所有权已转交给 searchStore，置空避免重复释放
  localPreview.value = ''
  localFile.value = null
  emit('update:modelValue', false)
  if (route.path === '/search' && route.query.mode === 'image') {
    window.dispatchEvent(new Event('sh:image-search-updated'))
  } else {
    void router.push({ path: '/search', query: { mode: 'image' } })
  }
}

function onKeydown(event: KeyboardEvent) {
  if (!props.modelValue) return
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
    event.preventDefault()
    confirm()
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('paste', onFilePaste)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('paste', onFilePaste)
  if (localPreview.value) URL.revokeObjectURL(localPreview.value)
})
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="以图搜同款"
    width="520px"
    align-center
    append-to-body
    destroy-on-close
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
    @closed="reset"
  >
    <div class="image-modal">
      <p class="image-modal__tip">
        上传一张商品照片，系统会用跨模态向量检索帮你找出平台上外观或品类相近的闲置好物。
      </p>

      <div
        v-if="!localPreview"
        class="dropzone"
        :class="{ 'is-dragging': dragging }"
        role="button"
        tabindex="0"
        @click="openPicker"
        @keydown.enter.prevent="openPicker"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <el-icon class="dropzone__icon"><UploadFilled /></el-icon>
        <strong>点击选择图片，或把图片拖到这里</strong>
        <span>支持 JPG / PNG / WebP，单张不超过 5MB，也支持直接粘贴截图</span>
      </div>

      <div v-else class="preview">
        <img :src="localPreview" alt="待检索图片预览" class="preview__img" />
        <div class="preview__side">
          <span class="chip chip--brand">已选择图片</span>
          <p class="preview__name">{{ localFile?.name }}</p>
          <p class="muted preview__size">{{ ((localFile?.size || 0) / 1024).toFixed(0) }} KB</p>
          <div class="preview__actions">
            <el-button size="small" @click="openPicker">重新选择</el-button>
            <el-button size="small" text type="danger" @click="reset">移除</el-button>
          </div>
        </div>
      </div>

      <p v-if="errorText" class="image-modal__error">{{ errorText }}</p>

      <label class="hint-field">
        <span>补充描述（可选）</span>
        <el-input
          v-model="hint"
          maxlength="40"
          show-word-limit
          placeholder="例如：黑色头戴式耳机 / 白色板鞋"
          clearable
        />
      </label>

      <input
        ref="fileInput"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        class="hidden-input"
        @change="onInputChange"
      />
    </div>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :disabled="!localFile" @click="confirm">
        <el-icon style="margin-right: 4px"><Search /></el-icon>
        开始以图搜物
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.image-modal {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.image-modal__tip {
  font-size: 13px;
  color: var(--muted);
  line-height: 1.7;
}

.dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 34px 18px;
  border: 1.5px dashed #b9d6cc;
  border-radius: 14px;
  background: var(--brand-softer);
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s, transform 0.2s;
  text-align: center;
}

.dropzone:hover,
.dropzone.is-dragging {
  border-color: var(--brand);
  background: var(--brand-soft);
  transform: translateY(-1px);
}

.dropzone__icon {
  font-size: 38px;
  color: var(--brand);
}

.dropzone strong {
  font-size: 14px;
  color: var(--text);
}

.dropzone span {
  font-size: 12px;
  color: var(--muted);
}

.preview {
  display: flex;
  gap: 16px;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: #fafcfb;
}

.preview__img {
  width: 150px;
  height: 112px;
  object-fit: cover;
  border-radius: 10px;
  background: #eef2f0;
  flex-shrink: 0;
}

.preview__side {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
}

.preview__name {
  font-size: 13px;
  font-weight: 600;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview__size {
  font-size: 12px;
}

.preview__actions {
  margin-top: auto;
  display: flex;
  gap: 6px;
}

.image-modal__error {
  font-size: 12.5px;
  color: var(--danger);
}

.hint-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--text-2);
}

.hidden-input {
  display: none;
}
</style>