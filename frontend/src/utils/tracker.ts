import axios from 'axios'
import type { BehaviorEventType, BehaviorPayload, PageContext } from '@/types'

const SESSION_KEY = 'sh_session_id'
const TOKEN_KEY = 'sh_token'

export function getSessionId(): string {
  let sessionId = localStorage.getItem(SESSION_KEY)
  if (!sessionId) {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      sessionId = crypto.randomUUID()
    } else {
      const random = () => Math.random().toString(36).slice(2, 10)
      sessionId = `${Date.now().toString(36)}-${random()}-${random()}`
    }
    localStorage.setItem(SESSION_KEY, sessionId)
  }
  return sessionId
}

/**
 * 行为埋点：始终 fire-and-forget，任何异常都在内部吞掉，绝不阻塞页面交互。
 */
export function track(eventType: BehaviorEventType, payload: BehaviorPayload = {}): void {
  try {
    const token = localStorage.getItem(TOKEN_KEY)
    const raw: Record<string, unknown> = {
      sessionId: getSessionId(),
      eventType,
      sourcePage: payload.sourcePage || 'home',
      productId: payload.productId,
      searchKeyword: payload.searchKeyword,
      requestId: payload.requestId,
      durationMs: payload.durationMs,
      eventTime: payload.eventTime || new Date().toISOString(),
    }
    const body: Record<string, unknown> = {}
    for (const [key, value] of Object.entries(raw)) {
      if (value !== undefined && value !== null) body[key] = value
    }
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    if (token) headers.Authorization = `Bearer ${token}`
    void axios
      .post('/api/behaviors', body, { headers, timeout: 8000 })
      .catch(() => undefined)
  } catch {
    // 埋点失败静默忽略（例如 localStorage 不可用）
  }
}

/**
 * 批量曝光辅助函数（保留单条接口语义，便于未来后端支持批量数组时替换实现）。
 */
export function trackExposureBatch(
  requestId: string,
  items: Array<{ productId: number }>,
  sourcePage: PageContext | string,
): void {
  for (const item of items) {
    track('EXPOSE', { sourcePage, productId: item.productId, requestId })
  }
}
