import axios, { AxiosError, type AxiosRequestConfig } from 'axios'
import type { ApiResponse } from './types'

export const TOKEN_KEY = 'sh_token'
export const USER_KEY = 'sh_user'
export const AUTH_EXPIRED_EVENT = 'sh:auth-expired'

export class ApiError extends Error {
  readonly code: number

  constructor(message: string, code: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
  }
}

const service = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

function notifyAuthExpired(): void {
  const hadToken = Boolean(localStorage.getItem(TOKEN_KEY))
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  if (hadToken) {
    window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT))
  }
}

service.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.set('Authorization', `Bearer ${token}`)
  }
  return config
})

service.interceptors.response.use(
  (response) => {
    const envelope = response.data as ApiResponse<unknown> | undefined
    if (envelope && typeof envelope === 'object' && typeof envelope.code === 'number') {
      if (envelope.code === 0) {
        // 业务层直接拿到 data，外层通过 http 泛型方法还原类型
        return envelope.data as unknown as typeof response
      }
      if (envelope.code === 40101) {
        notifyAuthExpired()
      }
      return Promise.reject(
        new ApiError(envelope.message || '请求失败，请稍后重试', envelope.code),
      )
    }
    return response.data as unknown as typeof response
  },
  (error: AxiosError<ApiResponse<unknown>>) => {
    const envelope = error.response?.data
    if (envelope && envelope.code === 40101) {
      notifyAuthExpired()
    }
    let message = '网络异常，请稍后重试'
    if (error.code === 'ECONNABORTED') {
      message = '请求超时，请稍后重试'
    } else if (envelope && envelope.message) {
      message = envelope.message
    } else if (error.response?.status === 401) {
      message = '登录状态已失效，请重新登录'
    } else if (error.response?.status === 404) {
      message = '请求的资源不存在'
    } else if (error.response?.status && error.response.status >= 500) {
      message = '服务暂时不可用，请稍后重试'
    } else if (error.message === 'Network Error') {
      message = '无法连接服务器，请确认后端服务已启动'
    } else if (error.message) {
      message = error.message
    }
    return Promise.reject(new ApiError(message, envelope?.code ?? error.response?.status ?? -1))
  },
)

export const http = {
  get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    return service.get(url, config) as unknown as Promise<T>
  },
  post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return service.post(url, data, config) as unknown as Promise<T>
  },
  put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return service.put(url, data, config) as unknown as Promise<T>
  },
  patch<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return service.patch(url, data, config) as unknown as Promise<T>
  },
  delete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    return service.delete(url, config) as unknown as Promise<T>
  },
}

export default service

