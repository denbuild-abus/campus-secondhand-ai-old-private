import type { ProductStatus } from '@/types'

export interface StatusMeta {
  label: string
  type: 'success' | 'info' | 'warning' | 'danger'
}

const STATUS_META: Record<ProductStatus, StatusMeta> = {
  ON_SALE: { label: '在售', type: 'success' },
  SOLD: { label: '已售', type: 'info' },
  OFF_SHELF: { label: '已下架', type: 'warning' },
  DELETED: { label: '已删除', type: 'danger' },
}

export function statusMeta(status: string): StatusMeta {
  return STATUS_META[status as ProductStatus] ?? { label: status || '未知状态', type: 'info' }
}

export function formatPrice(value: number | string | null | undefined): string {
  const price = Number(value)
  if (!Number.isFinite(price)) return '0'
  return price.toLocaleString('zh-CN', {
    minimumFractionDigits: Number.isInteger(price) ? 0 : 2,
    maximumFractionDigits: 2,
  })
}

function parseDate(value: string | number | Date | null | undefined): Date | null {
  if (value === null || value === undefined || value === '') return null
  const date = value instanceof Date ? value : new Date(typeof value === 'string' ? value.replace(' ', 'T') : value)
  return Number.isNaN(date.getTime()) ? null : date
}

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

export function formatDateTime(value: string | number | Date | null | undefined): string {
  const date = parseDate(value)
  if (!date) return '--'
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatDate(value: string | number | Date | null | undefined): string {
  const date = parseDate(value)
  if (!date) return '--'
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatRelativeTime(value: string | number | Date | null | undefined): string {
  const date = parseDate(value)
  if (!date) return '--'
  const diff = Date.now() - date.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  if (diff < 172_800_000) return '昨天'
  if (diff < 7 * 86_400_000) return `${Math.floor(diff / 86_400_000)} 天前`
  return formatDate(date)
}

export function getInitial(name?: string | null): string {
  const first = Array.from((name || '').trim())[0]
  return first ? first.toUpperCase() : '闲'
}

export function toPercent(value: number | null | undefined): number {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return 0
  return Math.round(Math.min(1, Math.max(0, Number(value))) * 100)
}

