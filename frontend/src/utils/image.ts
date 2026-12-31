export const MAX_IMAGE_SIZE = 5 * 1024 * 1024

export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']

export const IMAGE_ACCEPT_ATTR = 'image/jpeg,image/png,image/webp'

/** 校验通过返回 null，否则返回可直接展示给用户的中文错误文案 */
export function validateImageFile(file: File): string | null {
  const typeOk =
    ACCEPTED_IMAGE_TYPES.includes(file.type) ||
    (!file.type && /\.(jpe?g|png|webp)$/i.test(file.name))
  if (!typeOk) return '仅支持 JPG、PNG、WebP 格式的图片'
  if (file.size > MAX_IMAGE_SIZE) return '单张图片大小不能超过 5MB'
  if (file.size === 0) return '图片文件内容为空，请重新选择'
  return null
}

