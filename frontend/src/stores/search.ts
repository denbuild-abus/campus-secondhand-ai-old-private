import { defineStore } from 'pinia'

interface ImageSearchState {
  mode: 'image' | null
  file: File | null
  previewUrl: string
  hint: string
}

/**
 * 以图搜图的查询态只保存在内存中（File 无法持久化）。
 * 直接刷新 /search?mode=image 时 store 为空，由结果页引导用户重新选图。
 */
export const useSearchStore = defineStore('search', {
  state: (): ImageSearchState => ({
    mode: null,
    file: null,
    previewUrl: '',
    hint: '',
  }),
  actions: {
    setImageSearch(file: File, previewUrl: string, hint = '') {
      if (this.previewUrl && this.previewUrl !== previewUrl) {
        URL.revokeObjectURL(this.previewUrl)
      }
      this.mode = 'image'
      this.file = file
      this.previewUrl = previewUrl
      this.hint = hint
    },
    clearImageSearch() {
      if (this.previewUrl) URL.revokeObjectURL(this.previewUrl)
      this.mode = null
      this.file = null
      this.previewUrl = ''
      this.hint = ''
    },
  },
})

